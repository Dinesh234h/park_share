"""Maintenance correctness, concurrency, automatic scheduling and shutdown."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import threading
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.settings import Settings
from app.database import make_database, utc_now
from app.main import create_app
from app.models import AuditLog, Booking, Ledger, Space
from app.models.market import uid
from app.services.configuration import initialize_database
from app.services.maintenance import CycleResult, MaintenanceWorker, OVERSTAY_EVENT, run_once
from scripts.seed_demo import seed


def clone(row, **changes):
    values = {c.name: getattr(row, c.name) for c in row.__table__.columns if c.name != "id"}
    return type(row)(id=uid(), **(values | changes))


def due_bookings(factory, now):
    """Eight separate bays with due, boundary and not-yet-due reservations."""
    with factory() as db:
        seed(db)
        original = db.scalar(select(Booking).where(Booking.status == "COMPLETED"))
        source = db.get(Space, original.space_id)
        cases = [
            ("expired", "HELD", now+timedelta(hours=2), now+timedelta(hours=3), now, 15, 5),
            ("held", "HELD", now+timedelta(hours=2), now+timedelta(hours=3), now+timedelta(minutes=5), 15, 5),
            ("no_show", "CONFIRMED", now-timedelta(minutes=16), now+timedelta(minutes=44), now, 15, 5),
            ("in_grace", "CONFIRMED", now-timedelta(minutes=15), now+timedelta(minutes=45), now, 15, 5),
            ("overstay", "ACTIVE", now-timedelta(hours=2), now-timedelta(minutes=6), now, 15, 5),
            ("exit_grace", "ACTIVE", now-timedelta(hours=2), now-timedelta(minutes=5), now, 15, 5),
            ("future", "CONFIRMED", now+timedelta(hours=2), now+timedelta(hours=3), now, 15, 5),
            ("completed", "COMPLETED", now-timedelta(hours=3), now-timedelta(hours=2), now, 15, 5),
        ]
        ids = {}
        for name,status,start,end,expires,no_show,grace in cases:
            bay = clone(source, name=name, bay=f"worker-{name}")
            db.add(bay)
            db.flush()
            policy = {**original.policy, "no_show_minutes": no_show, "overstay_grace_minutes": grace}
            b = clone(original, group_id=uid(), space_id=bay.id, status=status,
                      payment="AWAITING" if status == "HELD" else "CAPTURED",
                      start=start, end=end, expires=expires, policy=policy,
                      entry=start if status in ("ACTIVE","COMPLETED") else None,
                      exit=end if status == "COMPLETED" else None,
                      overstay=0, rating=None)
            db.add(b)
            ids[name] = b.id
        db.commit()
        return ids


def assert_due_state(factory, ids):
    with factory() as db:
        wanted = {"expired":"EXPIRED","held":"HELD","no_show":"NO_SHOW",
                  "in_grace":"CONFIRMED","overstay":"ACTIVE","exit_grace":"ACTIVE",
                  "future":"CONFIRMED","completed":"COMPLETED"}
        assert {name: db.get(Booking, bid).status for name,bid in ids.items()} == wanted
        assert db.get(Booking, ids["expired"]).payment == "EXPIRED"
        assert db.get(Booking, ids["no_show"]).payment == "CAPTURED"
        assert db.get(Booking, ids["overstay"]).overstay == 0
        assert db.get(Booking, ids["overstay"]).exit is None
        expected = {"expired":"booking.hold_expired","no_show":"booking.no_show","overstay":OVERSTAY_EVENT}
        for name, action in expected.items():
            rows = list(db.scalars(select(AuditLog).where(AuditLog.action == action,
                                                        AuditLog.target == ids[name])))
            assert len(rows) == 1
            assert rows[0].actor_id is None
        assert not db.scalar(select(AuditLog.id).where(AuditLog.action == OVERSTAY_EVENT,
                                                     AuditLog.target == ids["exit_grace"]))


def test_due_batch_transitions_idempotent_and_no_financial_mutation(client):
    factory = client.app.state.session_factory
    now = utc_now()
    ids = due_bookings(factory, now)
    with factory() as db:
        ledger_before = db.scalar(select(func.count()).select_from(Ledger))
    result = run_once(factory, batch_size=1, now=now)
    assert result.expired_holds == result.no_shows == result.overstays_detected == 1
    assert_due_state(factory, ids)
    result = run_once(factory, batch_size=2, now=now)
    assert result.expired_holds == result.no_shows == result.overstays_detected == 0
    assert_due_state(factory, ids)
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Ledger)) == ledger_before


def test_concurrent_workers_do_not_duplicate_transitions(client):
    factory = client.app.state.session_factory
    now = utc_now()
    ids = due_bookings(factory, now)
    barrier = threading.Barrier(2)
    def cycle():
        barrier.wait(timeout=5)
        return run_once(factory, batch_size=2, now=now)
    with ThreadPoolExecutor(max_workers=2) as executor:
        outputs = list(executor.map(lambda _: cycle(), range(2)))
    assert sum(r.expired_holds for r in outputs) == 1
    assert sum(r.no_shows for r in outputs) == 1
    assert sum(r.overstays_detected for r in outputs) == 1
    assert_due_state(factory, ids)


def wait_until(predicate, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.025)
    pytest.fail("Timed out waiting for maintenance worker")


def test_worker_automatic_lifespan_and_admin_status(database_url):
    # Seed first, then let the real API background thread process a due booking
    # with no /bookings HTTP request, which also has on-demand cleanup.
    engine, factory = make_database(database_url)
    try:
        initialize_database(engine, factory)
        ids = due_bookings(factory, utc_now())
    finally:
        engine.dispose()
    app = create_app(Settings(database_url=database_url, jwt_secret="testing-secret-" * 4,
                              worker_enabled=True, worker_interval_seconds=1, worker_batch_size=2))
    with TestClient(app) as client:
        worker = app.state.maintenance_worker
        def transitioned():
            with app.state.session_factory() as db:
                return (db.get(Booking,ids["expired"]).status=="EXPIRED"
                        and db.get(Booking,ids["no_show"]).status=="NO_SHOW"
                        and db.scalar(select(AuditLog.id).where(AuditLog.action==OVERSTAY_EVENT,
                                                               AuditLog.target==ids["overstay"])) is not None)
        wait_until(transitioned)
        wait_until(lambda: worker.snapshot()["completed_cycles"] >= 1)
        assert client.get("/api/health").json()["maintenance"] == "running"
        assert client.get("/api/v1/admin/maintenance").status_code == 401
        for role in ("driver","admin"):
            login=client.post("/api/auth/login",json={"email":f"{role}@parkshare.example.com","password":"ParkShareDemo123!"})
            assert login.status_code == 200
            response=client.get("/api/v1/admin/maintenance",headers={"Authorization":"Bearer "+login.json()["access_token"]})
            if role=="driver":
                assert response.status_code==403
            else:
                assert response.status_code==200
                assert response.json()["last_success_at"]
                assert response.json()["completed_cycles"]>=1
        # A hold created after the first cycle expires in a subsequent cycle,
        # without invoking HTTP booking cleanup.
        with app.state.session_factory() as db:
            expired = db.get(Booking, ids["expired"])
            another = clone(expired, group_id=uid(), status="HELD", payment="AWAITING",
                            expires=utc_now()-timedelta(seconds=1))
            db.add(another); db.commit()
            another_id = another.id
        def second_cycle_processed():
            with app.state.session_factory() as db:
                return db.get(Booking, another_id).status == "EXPIRED"
        wait_until(second_cycle_processed)
        assert worker.thread.is_alive()
    assert not worker.thread.is_alive()
    assert worker.snapshot()["status"] == "stopped"


def test_retry_and_stop_interrupt_wait():
    failed=threading.Event()
    allow_success=threading.Event()
    calls=[]
    def flaky(factory, **kwargs):
        calls.append(1)
        if len(calls)==1:
            failed.set()
            raise RuntimeError("simulated transient failure")
        allow_success.wait(timeout=2)
        return CycleResult(expired_holds=1)
    worker=MaintenanceWorker(None, interval_seconds=.05, cycle_runner=flaky)
    worker.start()
    try:
        assert failed.wait(2)
        wait_until(lambda: worker.snapshot()["consecutive_failures"] == 1)
        assert worker.snapshot()["status"] == "degraded"
        allow_success.set()
        wait_until(lambda: worker.snapshot()["completed_cycles"] >= 1)
        assert worker.snapshot()["consecutive_failures"]==0
        assert worker.snapshot()["last_error"] is None
        assert worker.snapshot()["last_success_at"] is not None
    finally:
        allow_success.set()
        worker.stop()
    assert worker.snapshot()["status"]=="stopped"


def test_worker_disabled(client):
    assert client.app.state.maintenance_worker is None
    assert client.get("/api/health").json()["maintenance"] == "disabled"
