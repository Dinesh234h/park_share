"""Create inbox and email work in the transaction that changes a booking."""
from datetime import timedelta

from sqlalchemy import and_, exists, or_, select

from app.database import utc_now
from app.models import Booking, Notification
from app.services.market import IST


def stamp(value):
    return value.astimezone(IST).strftime("%d %b %Y, %H:%M IST")


def notify(db, booking, recipient, kind, title, message, now=None):
    now = now or utc_now()
    db.add(Notification(user_id=recipient, booking_id=booking.id, kind=kind, title=title,
                        mail_state="pending" if db.info.get("email_enabled") else "disabled",
                        message=f"#{booking.id[:8]} · {message}", created_at=now, next_attempt=now))


def confirmed(db, b, space):
    detail = f"{space.name} · {stamp(b.start)} to {stamp(b.end)}."
    notify(db, b, b.driver_id, "confirmed", "Booking confirmed", detail)
    notify(db, b, space.owner_id, "new_reservation", "New reservation", detail)


def cancelled(db, b, space, refund):
    detail = f"{space.name} · {stamp(b.start)}."
    if refund is None:
        notify(db, b, b.driver_id, "released", "Hold cancelled", detail + " No payment was captured.")
        return
    label = "Full" if b.payment == "REFUNDED" else "Partial"
    detail += f" {label} simulated refund of ₹{refund/100:.2f} recorded."
    for recipient in (b.driver_id, space.owner_id):
        notify(db, b, recipient, "cancelled", "Booking cancelled", detail)


def reminder_conditions(now):
    def missing(kind):
        return ~exists(select(Notification.id).where(
            Notification.booking_id == Booking.id, Notification.kind == kind))
    return or_(
        and_(Booking.status == "CONFIRMED", Booking.start > now,
             Booking.start <= now + timedelta(minutes=30), missing("arrival")),
        and_(Booking.status.in_(["ACTIVE", "CONFIRMED"]), Booking.start <= now,
             Booking.end > now, Booking.end <= now + timedelta(minutes=15), missing("ending")),
    )


def remind(db, b, space, now):
    # Called for rows selected under the same bay lock as check-in and cancellation.
    if b.status == "CONFIRMED" and now < b.start <= now + timedelta(minutes=30):
        notify(db, b, b.driver_id, "arrival", "Parking starts soon",
               f"{space.name} · Your reservation starts at {stamp(b.start)}.", now)
    elif b.status in ("ACTIVE", "CONFIRMED") and b.start <= now < b.end <= now + timedelta(minutes=15):
        notify(db, b, b.driver_id, "ending", "Parking ends soon",
               f"{space.name} · Your reservation ends at {stamp(b.end)}.", now)
