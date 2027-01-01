"""Transaction-safe, scheduled parking maintenance for both supported databases."""
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import logging
import threading

from sqlalchemy import and_, exists, or_, select

from app.database import utc_now
from app.models import AuditLog, Booking
from app.services.accounts import audit
from app.services.market import lock_space
from app.services.notifications import reminder_conditions, remind
from app.services.delivery import MailWorker

logger = logging.getLogger("uvicorn.error.parkshare.maintenance")
OVERSTAY_EVENT = "booking.overstay_detected"


@dataclass
class CycleResult:
    bays_checked: int = 0
    expired_holds: int = 0
    no_shows: int = 0
    overstays_detected: int = 0


def due_conditions(now):
    """Cheap SQL prefilter; booking-specific grace periods are checked under lock."""
    marked = exists(select(AuditLog.id).where(
        AuditLog.action == OVERSTAY_EVENT, AuditLog.target == Booking.id
    ))
    return or_(
        and_(Booking.status == "HELD", Booking.expires <= now),
        and_(Booking.status == "CONFIRMED", Booking.start < now),
        and_(Booking.status == "ACTIVE", Booking.end < now, ~marked),
    )


def postgres_timeouts(db):
    # Keep a worker transaction from blocking behind a busy booking indefinitely.
    if db.bind.dialect.name == "postgresql":
        db.connection().exec_driver_sql("SET LOCAL lock_timeout = '5s'")
        db.connection().exec_driver_sql("SET LOCAL statement_timeout = '15s'")


def run_once(factory, *, batch_size=100, stop_event=None, now=None):
    """Process candidate bay IDs in keyset batches and recheck under the bay lock.

    Committed transitions and audit events are atomic for each bay. The worker
    never releases an occupied bay, captures funds, or issues refunds.
    """
    if not 1 <= batch_size <= 500:
        raise ValueError("Maintenance batch size must be between 1 and 500.")
    now = now or utc_now()
    result = CycleResult()
    after = None
    while stop_event is None or not stop_event.is_set():
        with factory() as db:
            postgres_timeouts(db)
            query = (select(Booking.space_id).where(or_(due_conditions(now), reminder_conditions(now)))
                     .distinct().order_by(Booking.space_id).limit(batch_size))
            if after is not None:
                query = query.where(Booking.space_id > after)
            ids = list(db.scalars(query))
        if not ids:
            break
        for bay_id in ids:
            if stop_event is not None and stop_event.is_set():
                return result
            with factory() as db:
                postgres_timeouts(db)
                space = lock_space(db, bay_id)
                if space is None:
                    continue
                # Same lock order as booking/payment/access: bay, then bookings.
                bookings = list(db.scalars(
                    select(Booking).where(Booking.space_id == bay_id, due_conditions(now))
                    .order_by(Booking.id).with_for_update()
                ))
                changes = CycleResult(bays_checked=1)
                for booking in bookings:
                    if booking.status == "HELD" and booking.expires <= now:
                        booking.status = "EXPIRED"
                        booking.payment = "EXPIRED"
                        audit(db, None, "booking.hold_expired", booking.id)
                        changes.expired_holds += 1
                    elif (booking.status == "CONFIRMED"
                          and now > booking.start + timedelta(minutes=booking.policy["no_show_minutes"])):
                        booking.status = "NO_SHOW"
                        audit(db, None, "booking.no_show", booking.id)
                        changes.no_shows += 1
                    elif (booking.status == "ACTIVE"
                          and now > booking.end + timedelta(minutes=booking.policy["overstay_grace_minutes"])):
                        # Audit once, keeping the bay occupied until verified exit.
                        # The correlated NOT EXISTS is evaluated inside the lock.
                        audit(db, None, OVERSTAY_EVENT, booking.id)
                        changes.overstays_detected += 1
                # Flush no-shows before evaluating reminders under the same bay lock.
                db.flush()
                for booking in db.scalars(select(Booking).where(
                        Booking.space_id == bay_id, reminder_conditions(now)).with_for_update()):
                    remind(db, booking, space, now)
                db.commit()
                for key, value in asdict(changes).items():
                    setattr(result, key, getattr(result, key) + value)
        after = ids[-1]
    return result


class MaintenanceWorker:
    """An interruptible OS thread, with bounded retry backoff and local health."""

    def __init__(self, factory, interval_seconds=30, batch_size=100, cycle_runner=run_once, *, settings=None):
        self.factory = factory
        self.interval_seconds = interval_seconds
        self.batch_size = batch_size
        self.cycle_runner = cycle_runner
        self.stop_event = threading.Event()
        self.mail = (MailWorker(factory, settings, self.stop_event)
                     if settings and settings.smtp_enabled else None)
        self.lock = threading.Lock()
        self.thread = None
        self.running = False
        self.last_started_at: datetime | None = None
        self.last_success_at: datetime | None = None
        self.consecutive_failures = 0
        self.last_error = None
        self.completed_cycles = 0
        self.last_result = None

    def start(self):
        if self.thread is not None:
            raise RuntimeError("Maintenance worker already started.")
        self.thread = threading.Thread(
            target=self.run_forever, name="parkshare-maintenance", daemon=False
        )
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread is not None and self.thread.ident is not None:
            self.thread.join()

    def snapshot(self):
        with self.lock:
            status = "degraded" if self.running and self.consecutive_failures else (
                "running" if self.running else "stopped"
            )
            return {
                "status": status,
                "last_started_at": self.last_started_at,
                "last_success_at": self.last_success_at,
                "completed_cycles": self.completed_cycles,
                "consecutive_failures": self.consecutive_failures,
                "last_error": self.last_error,
                "last_result": dict(self.last_result) if self.last_result is not None else None,
            }

    def run_forever(self):
        if self.mail:
            self.mail.start()
        with self.lock:
            self.running = True
        logger.info("Parking maintenance started (interval=%ss, batch=%s)", self.interval_seconds, self.batch_size)
        try:
            while not self.stop_event.is_set():
                with self.lock:
                    self.last_started_at = utc_now()
                try:
                    result = self.cycle_runner(
                        self.factory, batch_size=self.batch_size, stop_event=self.stop_event
                    )
                except Exception as exc:
                    # Do not expose database connection details or SQL parameters in logs.
                    with self.lock:
                        self.consecutive_failures += 1
                        self.last_error = type(exc).__name__
                        failures = self.consecutive_failures
                    delay = min(self.interval_seconds * 2 ** min(failures - 1, 5),
                                max(300, self.interval_seconds))
                    logger.warning("Maintenance cycle failed (%s); retrying in %ss", type(exc).__name__, delay)
                else:
                    with self.lock:
                        self.completed_cycles += 1
                        self.last_success_at = utc_now()
                        self.consecutive_failures = 0
                        self.last_error = None
                        self.last_result = asdict(result)
                    if any((result.expired_holds, result.no_shows, result.overstays_detected)):
                        logger.info("Maintenance changes: %s", asdict(result))
                    delay = self.interval_seconds
                # Event.wait is interruptible, unlike a fixed sleep.
                self.stop_event.wait(delay)
        finally:
            self.stop_event.set()
            if self.mail:
                self.mail.join()
            with self.lock:
                self.running = False
            logger.info("Parking maintenance stopped")
