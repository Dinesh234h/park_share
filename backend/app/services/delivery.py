"""Bounded SMTP retries. Claim atomically and release the DB before network I/O."""
from datetime import timedelta
from email.message import EmailMessage
import logging
import smtplib
import ssl
import threading

from sqlalchemy import select, update

from app.database import utc_now
from app.models import Booking, Notification as N, User

MAX_ATTEMPTS = 4
log = logging.getLogger("uvicorn.error.parkshare.mail")


def send_mail(settings, recipient, item):
    msg = EmailMessage()
    msg["From"] = settings.smtp_sender
    msg["To"] = recipient
    msg["Subject"] = f"ParkShare · {item.title}"
    msg["Message-ID"] = f"<parkshare.{item.booking_id}.{item.id}@parkshare.invalid>"
    msg.set_content(f"{item.title}\n\n{item.message}\n\nOpen ParkShare for current booking details.")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=8) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(msg)


def eligible(item, booking, user, settings, now):
    if not user or not user.active or user.deletion_requested_at or not booking:
        return False
    if user.email.casefold() not in settings.smtp_recipients:
        return False
    if item.kind == "arrival":
        return booking.status == "CONFIRMED" and now < booking.start
    if item.kind == "ending":
        return booking.status in ("ACTIVE", "CONFIRMED") and now < booking.end
    if item.kind in ("confirmed", "new_reservation"):
        return booking.status in ("CONFIRMED", "ACTIVE") and now < booking.end
    return True


def dispatch(factory, settings, *, now=None, sender=send_mail, stop=None):
    if not settings.smtp_enabled:
        return
    at = now or utc_now()
    with factory() as db:
        ids = list(db.scalars(select(N.id).where(
            N.mail_state == "pending", N.next_attempt <= at
        ).order_by(N.next_attempt, N.id).limit(25)))
    for item_id in ids:
        if stop and stop.is_set():
            break
        stamp = now or utc_now()
        with factory() as db:
            # A pending row with a future due time is leased. A crashed worker
            # releases it automatically after the lease. Attempts fence late writes.
            claimed = db.execute(update(N).where(
                N.id == item_id, N.mail_state == "pending", N.next_attempt <= stamp
            ).values(next_attempt=stamp+timedelta(minutes=5), attempts=N.attempts+1))
            if claimed.rowcount != 1:
                continue
            item = db.get(N, item_id)
            user = db.get(User, item.user_id)
            booking = db.get(Booking, item.booking_id)
            if item.attempts > MAX_ATTEMPTS:
                item.mail_state = "failed"
            elif not eligible(item, booking, user, settings, stamp):
                item.mail_state = "skipped"
            db.commit()
            if item.mail_state != "pending":
                continue
            recipient = user.email
        try:
            sender(settings, recipient, item)
            state = "sent"
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            state = "failed" if item.attempts >= MAX_ATTEMPTS else "pending"
            log.warning("Notification email %s (%s)", state, type(exc).__name__)
        with factory() as db:
            db.execute(update(N).where(N.id == item_id, N.mail_state == "pending",
                                       N.attempts == item.attempts).values(
                mail_state=state, next_attempt=stamp+timedelta(minutes=2**(item.attempts-1))))
            db.commit()


class MailWorker(threading.Thread):
    def __init__(self, factory, settings, stop):
        super().__init__(name="parkshare-mail", daemon=False)
        self.factory, self.settings, self.signal = factory, settings, stop

    def run(self):
        while not self.signal.is_set():
            try:
                dispatch(self.factory, self.settings, stop=self.signal)
            except Exception as exc:
                log.warning("Notification delivery cycle failed (%s)", type(exc).__name__)
            self.signal.wait(10)
