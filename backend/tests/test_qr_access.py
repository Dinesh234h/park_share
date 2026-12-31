"""Entry/exit QR signatures share the real transaction-safe gate transition."""
from concurrent.futures import ThreadPoolExecutor
import base64
from datetime import timedelta
from sqlalchemy import select

from app.database import utc_now
from app.models import AuditLog, Booking, GuardAssignment
from app.services.access_codes import qr_token
from test_market import demo, reservation, post


def current(client, demo):
    response=client.get("/api/bookings",headers=demo["driver"])
    assert response.headers["Cache-Control"]=="no-store"
    return next(x for x in response.json() if x["status"]=="CONFIRMED")


def signed(client, booking_id, purpose):
    with client.app.state.session_factory() as db:
        b=db.get(Booking,booking_id)
        return qr_token(b,client.app.state.settings.jwt_secret,purpose)


def body(client, booking, purpose):
    return {"qr_token":signed(client,booking["id"],purpose),"vehicle":booking["vehicle"],"purpose":purpose}


def test_signed_qr_access_rotates_and_is_replay_safe(client,demo):
    b=current(client,demo);path=f"/bookings/{b['id']}/access"
    token=body(client,b,"entry")
    assert b["qr"].startswith("data:image/svg+xml;base64,")
    svg=base64.b64decode(b["qr"].split(",",1)[1]).decode()
    assert 'shape-rendering="crispEdges"' in svg and token["qr_token"] not in svg
    assert "qr_token" not in b
    # Staff roster never includes the driver's OTP or QR credential.
    staff=client.get("/api/bookings",headers=demo["guard"]).json()
    assert all("otp" not in x and "qr" not in x for x in staff)
    entered=post(client,path,demo["guard"],token)
    assert entered.status_code==200,entered.text
    assert entered.json()["status"]=="ACTIVE"
    assert "otp" not in entered.json() and "qr" not in entered.json()
    # A captured image of the old entry pass no longer works.
    assert post(client,path,demo["guard"],token).status_code==403
    active=next(x for x in client.get("/api/bookings",headers=demo["driver"]).json() if x["id"]==b["id"])
    assert active["qr"]!=b["qr"] and active["status"]=="ACTIVE"
    exit_body=body(client,b,"exit")
    assert exit_body["qr_token"]!=token["qr_token"]
    result=post(client,path,demo["guard"],exit_body)
    assert result.status_code==200 and result.json()["status"]=="COMPLETED"
    assert post(client,path,demo["guard"],exit_body).status_code==403
    with client.app.state.session_factory() as db:
        actions=list(db.scalars(select(AuditLog.action).where(AuditLog.target==b["id"])))
        assert actions.count("access.qr.entry")==1
        assert actions.count("access.qr.exit")==1
        assert actions.count("access.entry")==1 and actions.count("access.exit")==1


def test_qr_rejects_tamper_purpose_vehicle_and_unauthorized_roles(client,demo):
    b=current(client,demo);path=f"/bookings/{b['id']}/access"
    proof=body(client,b,"entry");t=proof["qr_token"]
    tampered=t[:-2]+("A" if t[-2]!="A" else "B")+t[-1]
    for wrong in (proof|{"qr_token":tampered},proof|{"purpose":"exit"},proof|{"vehicle":"WRONG-CAR"}):
        assert post(client,path,demo["guard"],wrong).status_code==403
    assert post(client,path,demo["driver"],proof).status_code==403
    assert post(client,path,demo["admin"],proof).status_code==403
    # Removing assigned-building permission invalidates even a valid QR.
    with client.app.state.session_factory() as db:
        for assignment in db.scalars(select(GuardAssignment)):
            db.delete(assignment)
        db.commit()
    assert post(client,path,demo["guard"],proof).status_code==404
    assert current(client,demo)["id"]==b["id"]


def test_exactly_one_credential_and_no_link_parsing(client,demo):
    b=current(client,demo);path=f"/bookings/{b['id']}/access"
    proof=body(client,b,"entry")
    invalid=[{"purpose":"entry","vehicle":b["vehicle"]},proof|{"otp":b["otp"]},
             proof|{"qr_token":"https://example.com"},proof|{"qr_token":"123456"},
             {"otp":"١٢٣٤٥٦","purpose":"entry","vehicle":b["vehicle"]}]
    for data in invalid:
        assert post(client,path,demo["guard"],data).status_code==422
    assert current(client,demo)["id"]==b["id"]


def test_qr_bound_to_booking_and_future_entry_denied(client,demo,reservation):
    present=current(client,demo)
    held=post(client,"/bookings",demo["driver"],reservation).json()[0]
    response=post(client,f"/bookings/{held['id']}/pay",demo["driver"],{"success":True})
    assert response.status_code==200,response.text
    future=response.json()[0];path=f"/bookings/{future['id']}/access"
    assert post(client,path,demo["guard"],body(client,present,"entry")).status_code==403
    assert post(client,path,demo["guard"],body(client,future,"entry")).status_code==409


def test_concurrent_qr_entry_single_transition(client,demo):
    booking=current(client,demo);path=f"/bookings/{booking['id']}/access"
    proof=body(client,booking,"entry")
    with ThreadPoolExecutor(2) as pool:
        statuses=list(pool.map(lambda _:post(client,path,demo["guard"],proof).status_code,range(2)))
    assert sorted(statuses)==[200,403]
    with client.app.state.session_factory() as db:
        assert db.get(Booking,booking["id"]).status=="ACTIVE"
        events=list(db.scalars(select(AuditLog).where(AuditLog.action=="access.qr.entry",AuditLog.target==booking["id"])))
        assert len(events)==1


def test_expired_entry_window_rejected_and_manual_otp_fallback(client,demo):
    b=current(client,demo);path=f"/bookings/{b['id']}/access"
    with client.app.state.session_factory() as db:
        row=db.get(Booking,b["id"])
        row.start=utc_now()-timedelta(minutes=30);db.commit()
    assert post(client,path,demo["guard"],body(client,b,"entry")).status_code==409
    with client.app.state.session_factory() as db:
        row=db.get(Booking,b["id"])
        row.start=utc_now()-timedelta(minutes=1);db.commit()
    # Existing OTP API and operator fallback remain functional.
    manual={"otp":b["otp"],"vehicle":b["vehicle"],"purpose":"entry"}
    assert post(client,path,demo["guard"],manual).json()["status"]=="ACTIVE"


def test_bad_qr_attempts_rate_limited(client,demo):
    b=current(client,demo);path=f"/bookings/{b['id']}/access"
    proof=body(client,b,"entry")|{"vehicle":"WRONG"}
    for _ in range(5):
        assert post(client,path,demo["guard"],proof).status_code==403
    assert post(client,path,demo["guard"],body(client,b,"entry")).status_code==429
