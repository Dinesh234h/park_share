"""Provider calls are deterministic fakes; never contact a real payment account."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
import hashlib
import hmac
import json

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from alembic import command

from app.database import utc_now
from app.models import Booking, GatewayOrder, Ledger
from app.routers import payments
from app.services.migrations import migration_config
from test_market import demo, reservation, post

KEY = "rzp_test_mock"
SECRET = "unit-test-checkout-secret"
WEBHOOK = "unit-test-webhook-secret"


def sign(secret, data):
    return hmac.new(secret.encode(), data, hashlib.sha256).hexdigest()


class FakeProvider:
    def __init__(self):
        self.orders = {}
        self.payments = {}
        self.creates = 0
        self.fail_create = False

    def create_order(self, group, amount):
        self.creates += 1
        if self.fail_create:
            raise HTTPException(502, "Simulated timeout")
        oid = f"order_Fake{self.creates}"
        order = {"id": oid, "amount": amount, "receipt": group, "currency": "INR",
                 "status": "created", "amount_paid": 0}
        self.orders[oid] = order
        return dict(order)

    def get_payment(self, payment_id):
        return dict(self.payments[payment_id])

    def get_order(self, order_id):
        return dict(self.orders[order_id])

    def order_payments(self, order_id):
        return [dict(p) for p in self.payments.values() if p["order_id"] == order_id]

    def capture(self, order_id, status="captured", amount=None, currency="INR"):
        order = self.orders[order_id]
        pid = f"pay_Fake{len(self.payments)+1}"
        actual = order["amount"] if amount is None else amount
        self.payments[pid] = {"id": pid, "order_id": order_id, "amount": actual,
                              "currency": currency, "status": status,
                              "captured": status == "captured", "amount_refunded": 0}
        if status == "captured":
            order.update(status="paid", amount_paid=actual)
        return {"razorpay_order_id": order_id, "razorpay_payment_id": pid,
                "razorpay_signature": sign(SECRET, f"{order_id}|{pid}".encode())}


@pytest.fixture
def gateway(client, monkeypatch):
    client.app.state.settings = replace(client.app.state.settings, payment_mode="razorpay_test",
        razorpay_key_id=KEY, razorpay_key_secret=SECRET, razorpay_webhook_secret=WEBHOOK)
    fake = FakeProvider()
    monkeypatch.setattr(payments, "RazorpayClient", lambda settings: fake)
    return fake


@pytest.fixture
def held(client, demo, reservation, gateway):
    result = post(client, "/bookings", demo["driver"], reservation)
    assert result.status_code == 201, result.text
    return result.json()[0]


def order_path(held, verb="order"):
    return f"/bookings/{held['id']}/payment/{verb}"


def order(client, demo, held):
    result = post(client, order_path(held), demo["driver"])
    assert result.status_code == 200, result.text
    return result.json()


def assert_unfulfilled(client, held):
    with client.app.state.session_factory() as db:
        b = db.get(Booking, held["id"])
        assert b.status not in ("CONFIRMED", "ACTIVE", "COMPLETED")
        assert db.scalar(select(Ledger).where(Ledger.booking_id == b.id)) is None


def webhook(client, proof, valid=True):
    raw = json.dumps({"event":"payment.captured", "payload":{"payment":{"entity":{
        "id":proof["razorpay_payment_id"], "order_id":proof["razorpay_order_id"]}}}}, indent=2).encode()
    sig = sign(WEBHOOK, raw) if valid else "0"*64
    return client.post("/api/payments/webhook", content=raw, headers={
        "X-Razorpay-Signature":sig, "Content-Type":"application/json"})


def test_mode_config_no_secrets_or_live_keys(client, gateway):
    assert client.get("/api/payments/config").json() == {"mode":"razorpay_test"}
    settings = client.app.state.settings
    assert SECRET not in repr(settings) and WEBHOOK not in repr(settings)
    with pytest.raises(ValueError):
        replace(settings, razorpay_key_id="rzp_live_fake")
    with pytest.raises(ValueError):
        replace(settings, razorpay_webhook_secret=SECRET)


def test_order_reuses_durable_intent_server_amount_and_blocks_demo(client,demo,held,gateway):
    assert post(client, order_path(held), demo["owner"]).status_code == 403
    assert post(client, f"/bookings/{held['id']}/pay", demo["driver"], {"success":True}).status_code == 503
    first = order(client,demo,held)
    assert first == order(client,demo,held)
    assert first["amount"] == held["gross"] and first["currency"] == "INR"
    assert first["key_id"] == KEY and SECRET not in json.dumps(first)
    assert gateway.creates == 1
    client.app.state.settings = replace(client.app.state.settings,payment_mode="local_demo")
    assert post(client, f"/bookings/{held['id']}/pay", demo["driver"], {"success":True}).status_code == 409
    assert_unfulfilled(client,held)


def test_order_create_timeout_never_retries_same_hold(client,demo,held,gateway):
    gateway.fail_create=True
    assert post(client,order_path(held),demo["driver"]).status_code==502
    assert post(client,order_path(held),demo["driver"]).status_code==409
    assert gateway.creates==1
    row=client.get("/api/admin/payments",headers=demo["admin"]).json()[0]
    assert row["status"]=="CREATE_UNCERTAIN"


def test_concurrent_order_creation_single_provider_post(client,demo,held,gateway):
    with ThreadPoolExecutor(2) as pool:
        results=list(pool.map(lambda _:post(client,order_path(held),demo["driver"]).status_code,range(2)))
    assert 200 in results and set(results)<={200,409}
    assert gateway.creates==1


def test_forged_and_mismatched_checkout_rejected(client,demo,held,gateway):
    oid=order(client,demo,held)["order_id"]
    proof=gateway.capture(oid,amount=held["gross"]+1)
    assert post(client,order_path(held,"verify"),demo["driver"],proof|{"razorpay_signature":"0"*64}).status_code==400
    assert post(client,order_path(held,"verify"),demo["driver"],proof|{"razorpay_order_id":"order_Other"}).status_code==400
    assert post(client,order_path(held,"verify"),demo["driver"],proof).status_code==409
    assert webhook(client,proof,False).status_code==400
    assert_unfulfilled(client,held)


def test_authorized_payment_not_confirmed(client,demo,held,gateway):
    oid=order(client,demo,held)["order_id"]
    proof=gateway.capture(oid,status="authorized")
    assert post(client,order_path(held,"verify"),demo["driver"],proof).status_code==409
    assert post(client,order_path(held,"reconcile"),demo["driver"]).json()["status"]=="PENDING"
    assert_unfulfilled(client,held)


def test_verified_capture_and_duplicate_callbacks_single_ledger(client,demo,held,gateway):
    proof=gateway.capture(order(client,demo,held)["order_id"])
    result=post(client,order_path(held,"verify"),demo["driver"],proof)
    assert result.status_code==200,result.text
    assert result.json()["status"]=="CAPTURED"
    assert result.json()["bookings"][0]["status"]=="CONFIRMED"
    assert "otp" in result.json()["bookings"][0]
    assert webhook(client,proof).json()["status"]=="CAPTURED"
    assert post(client,order_path(held,"verify"),demo["driver"],proof).json()["status"]=="CAPTURED"
    with client.app.state.session_factory() as db:
        assert len(list(db.scalars(select(Ledger).where(Ledger.booking_id==held["id"]))))==1
    for role, kind in (("driver","confirmed"), ("owner","new_reservation")):
        inbox = client.get("/api/notifications", headers=demo[role]).json()
        assert [item["kind"] for item in inbox["items"]] == [kind]
    assert post(client,f"/bookings/{held['id']}/cancel",demo["driver"]).status_code==409
    row=next(x for x in client.get("/api/bookings",headers=demo["driver"]).json() if x["id"]==held["id"])
    assert row["payment_provider"]=="RAZORPAY_TEST" and row["gateway_status"]=="CAPTURED"


def test_webhook_and_reconcile_race_idempotent(client,demo,held,gateway):
    proof=gateway.capture(order(client,demo,held)["order_id"])
    with ThreadPoolExecutor(2) as pool:
        a=pool.submit(webhook,client,proof)
        b=pool.submit(post,client,order_path(held,"reconcile"),demo["driver"])
        assert a.result().status_code==200 and b.result().status_code==200
    with client.app.state.session_factory() as db:
        assert len(list(db.scalars(select(Ledger).where(Ledger.booking_id==held["id"]))))==1


def test_late_capture_requires_review_then_verified_full_refund(client,demo,held,gateway):
    oid=order(client,demo,held)["order_id"]
    with client.app.state.session_factory() as db:
        b=db.get(Booking,held["id"]);b.expires=utc_now()-timedelta(seconds=1);db.commit()
    proof=gateway.capture(oid)
    assert webhook(client,proof).json()["status"]=="REVIEW_REQUIRED"
    assert_unfulfilled(client,held)
    assert post(client,order_path(held,"reconcile"),demo["driver"]).json()["status"]=="REVIEW_REQUIRED"
    p=gateway.payments[proof["razorpay_payment_id"]]
    p.update(status="refunded",amount_refunded=p["amount"])
    assert post(client,order_path(held,"reconcile"),demo["admin"]).json()["status"]=="REFUNDED_UNFULFILLED"
    assert_unfulfilled(client,held)
    inbox = client.get("/api/notifications", headers=demo["driver"]).json()
    assert [item["kind"] for item in inbox["items"]] == ["refunded_unfulfilled","review_required"]
    assert client.get("/api/admin/payments",headers=demo["driver"]).status_code==403


def test_other_drivers_cannot_use_order(client,demo,held,gateway):
    order(client,demo,held)
    r=client.post("/api/auth/register",json={"name":"Other Driver","email":"otherdriver@example.com",
        "password":"StrongPassword123!","roles":["driver"],"consent":True})
    assert r.status_code==201,r.text
    headers={"Authorization":"Bearer "+r.json()["access_token"]}
    assert post(client,order_path(held),headers).status_code==404
    assert post(client,order_path(held,"reconcile"),headers).status_code==404


def test_gateway_downgrade_protects_records(client,demo,held,gateway):
    order(client,demo,held)
    from sqlalchemy import delete
    from app.models import AuthSession
    with client.app.state.session_factory() as db:
        db.execute(delete(AuthSession))
        db.commit()
    engine=client.app.state.session_factory.kw["bind"]
    with engine.connect() as conn:
        config=migration_config()
        config.attributes["connection"]=conn
        with pytest.raises(RuntimeError,match="Cannot downgrade"):
            command.downgrade(config,"0004_maintenance_indexes")
    with client.app.state.session_factory() as db:
        assert db.get(GatewayOrder,held["group_id"]) is not None


def test_group_order_confirms_all_occurrences_atomically(client,demo,reservation,gateway):
    from datetime import datetime
    body={**reservation,"windows":[reservation["windows"][0]]}
    first=body["windows"][0]
    body["windows"].append({k:(datetime.fromisoformat(v)+timedelta(days=1)).isoformat() for k,v in first.items()})
    r=post(client,"/bookings",demo["driver"],body)
    assert r.status_code==201,r.text
    held=r.json()
    assert len(held)==2
    first_order=order(client,demo,held[0])
    assert first_order==order(client,demo,held[1])
    assert first_order["amount"]==sum(x["gross"] for x in held)
    proof=gateway.capture(first_order["order_id"])
    confirmed=post(client,order_path(held[1],"verify"),demo["driver"],proof)
    assert confirmed.status_code==200,confirmed.text
    assert all(b["status"]=="CONFIRMED" for b in confirmed.json()["bookings"])
    with client.app.state.session_factory() as db:
        ledger=list(db.scalars(select(Ledger).where(Ledger.booking_id.in_([x["id"] for x in held]))))
        assert len(ledger)==2 and sum(x.gross for x in ledger)==first_order["amount"]
