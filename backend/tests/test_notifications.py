from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch

from sqlalchemy import select

from app.database import utc_now
from app.models import Booking, Notification as N
from app.services.delivery import dispatch
from app.services.maintenance import run_once
from app.services.notifications import notify
from test_market import demo, reservation, post


def hold(client, demo, reservation):
    r = post(client, "/bookings", demo["driver"], reservation)
    assert r.status_code == 201, r.text
    return r.json()[0]["id"]


def pay(client, demo, bid, success=True):
    r = post(client, f"/bookings/{bid}/pay", demo["driver"], {"success":success})
    assert r.status_code == 200, r.text


def inbox(client, headers, **params):
    return client.get("/api/notifications", headers=headers, params=params).json()


def test_scoped_inbox_and_atomic_refund(client, demo, reservation):
    driver, owner = demo["driver"], demo["owner"]
    assert client.get("/api/notifications").status_code == 401
    bid = hold(client, demo, reservation)
    assert inbox(client, driver)["items"] == []
    pay(client, demo, bid)
    pay(client, demo, bid)
    for h, kind in [(driver, "confirmed"), (owner, "new_reservation")]:
        page = inbox(client, h)
        assert page["unread"] == 1 and len(page["items"]) == 1
        assert page["items"][0]["kind"] == kind
        assert set(page["items"][0]) == {"id", "kind", "title", "message", "created_at", "read_at"}
    item = inbox(client, driver)["items"][0]
    for role in ("owner", "admin", "guard"):
        assert post(client, f"/notifications/{item['id']}/read", demo[role]).status_code == 404
    for _ in range(2):
        assert post(client, f"/bookings/{bid}/cancel", driver).status_code == 200
    first = inbox(client, driver, limit=1)
    assert first["unread"] == 2 and first["items"][0]["kind"] == "cancelled"
    assert "Full simulated refund" in first["items"][0]["message"]
    assert inbox(client, driver, before=first["next"])["items"] == [item]
    for _ in range(2):
        assert post(client, f"/notifications/{item['id']}/read", driver).json()["unread"] == 1
    assert post(client, "/notifications/read-all", driver).json()["unread"] == 0
    assert client.get("/api/v1/notifications/unread", headers=owner).json()["unread"] == 2
    assert client.get("/api/notifications?limit=51", headers=driver).status_code == 422
    with client.app.state.session_factory() as db:
        assert set(db.scalars(select(N.mail_state))) == {"disabled"}


def test_failed_payment_and_rollback(client, demo, reservation):
    bid = hold(client, demo, reservation)
    pay(client, demo, bid, False)
    assert [r["kind"] for r in inbox(client, demo["driver"])["items"]] == ["failed"]
    with client.app.state.session_factory() as db:
        b = db.get(Booking, bid)
        notify(db, b, b.driver_id, "rollback", "Test", "Should disappear")
        db.flush()
        db.rollback()
    assert inbox(client, demo["driver"])["unread"] == 1
    assert inbox(client, demo["owner"])["unread"] == 0


def test_reminder_boundaries_and_concurrent_workers(client, demo, reservation):
    bid = hold(client, demo, reservation)
    pay(client, demo, bid)
    factory = client.app.state.session_factory
    with factory() as db:
        b = db.get(Booking, bid)
        start, end = b.start, b.end
    run_once(factory, now=start-timedelta(minutes=31))
    def kinds():
        return [x["kind"] for x in inbox(client, demo["driver"])["items"]]
    assert kinds() == ["confirmed"]
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda _: run_once(factory, now=start-timedelta(minutes=30)), range(2)))
    assert kinds() == ["arrival", "confirmed"]
    with factory() as db:
        db.get(Booking, bid).status = "ACTIVE"
        db.commit()
    for _ in range(2):
        run_once(factory, now=end-timedelta(minutes=15))
    assert kinds() == ["ending", "arrival", "confirmed"]
    assert inbox(client, demo["owner"])["unread"] == 1


def smtp_settings(client):
    return replace(client.app.state.settings, smtp_enabled=True, smtp_host="smtp.invalid",
                   smtp_sender="alerts@example.com", smtp_recipients=("driver@parkshare.example.com",),
                   smtp_username="test", smtp_password="example-secret")


def test_delivery_retries_suppression_and_tls(client, demo, reservation):
    factory = client.app.state.session_factory
    factory.configure(info={"email_enabled":True})
    settings = smtp_settings(client)
    bid = hold(client, demo, reservation)
    pay(client, demo, bid)
    now = utc_now()
    calls = []
    def fail_once(config, target, item):
        calls.append(target)
        raise TimeoutError("private mail details")
    dispatch(factory, settings, now=now, sender=fail_once)
    dispatch(factory, settings, now=now+timedelta(seconds=59), sender=fail_once)
    assert calls == ["driver@parkshare.example.com"]
    with patch("app.services.delivery.smtplib.SMTP") as smtp:
        dispatch(factory, settings, now=now+timedelta(minutes=1))
        dispatch(factory, settings, now=now+timedelta(minutes=2))
        server = smtp.return_value.__enter__.return_value
        server.starttls.assert_called_once()
        server.login.assert_called_once_with("test", "example-secret")
        server.send_message.assert_called_once()
        msg = server.send_message.call_args.args[0]
        assert msg["To"] == calls[0] and "Booking confirmed" in msg["Subject"]
        assert "OTP" not in msg.get_content() and "example-secret" not in msg.get_content()
    with factory() as db:
        assert set(db.execute(select(N.mail_state, N.attempts)).all()) == {("sent",2), ("skipped",1)}
        b = db.get(Booking, bid)
        start = b.start
    run_once(factory, now=start-timedelta(minutes=30))
    post(client, f"/bookings/{bid}/cancel", demo["driver"])
    sent = []
    dispatch(factory, settings, now=start-timedelta(minutes=29), sender=lambda s,r,n:sent.append(n.kind))
    assert sent == ["cancelled"]
    assert "example-secret" not in repr(settings)


def test_retry_limit_and_competing_delivery_workers(client, demo, reservation):
    factory = client.app.state.session_factory
    factory.configure(info={"email_enabled":True})
    settings = smtp_settings(client)
    pay(client, demo, hold(client, demo, reservation))
    calls = []
    def timeout(config, recipient, item):
        calls.append(item.id)
        raise TimeoutError()
    now = utc_now()
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda _: dispatch(factory, settings, now=now, sender=timeout), range(2)))
    assert len(calls) == 1
    for minutes in (1,3,7,20):
        dispatch(factory, settings, now=now+timedelta(minutes=minutes), sender=timeout)
    assert len(calls) == 4
    with factory() as db:
        assert db.get(N, calls[0]).mail_state == "failed"
    assert inbox(client, demo["driver"])["unread"] == 1
