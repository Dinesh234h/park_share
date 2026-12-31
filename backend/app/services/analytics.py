"""Aggregate operator metrics in Indian calendar days, keeping money in paise."""
from datetime import timedelta, timezone
from sqlalchemy import select, func
from app.models import Booking, Space, Ledger

IST = timezone(timedelta(hours=5, minutes=30))


def summarize(db, owner_id, days, now):
    today = now.astimezone(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    start = today - timedelta(days=days - 1)
    daily = {(start + timedelta(days=i)).date(): dict(bookings=0, gross=0, payout=0)
             for i in range(days)}
    hours = [0] * 24

    def scoped(query):
        return query if owner_id is None else query.where(Space.owner_id == owner_id)

    active = select(Booking.id).where(Booking.space_id == Space.id, Booking.status == 'ACTIVE').exists()
    live = scoped(select(func.count(Space.id)).where(Space.status == 'LIVE'))
    capacity = db.scalar(live)
    occupied = db.scalar(live.where(active))
    starts = select(Booking.start, Booking.status).join(Space).where(
        Booking.start >= start, Booking.start <= now)
    statuses = {}
    for stamp, status in db.execute(scoped(starts)):
        local = stamp.astimezone(IST)
        statuses[status] = statuses.get(status, 0) + 1
        if status in ('CONFIRMED', 'ACTIVE', 'COMPLETED'):
            daily[local.date()]['bookings'] += 1
            hours[local.hour] += 1

    entries = select(Ledger.time, Ledger.gross, Ledger.payout).select_from(Ledger).join(
        Booking).join(Space).where(Ledger.time >= start, Ledger.time <= now)
    for stamp, gross, payout in db.execute(scoped(entries)):
        row = daily[stamp.astimezone(IST).date()]
        row['gross'] += gross
        row['payout'] += payout
    return dict(as_of=now, live=capacity, occupied=occupied, hourly=hours, statuses=statuses,
                daily=[dict(date=d, **values) for d, values in daily.items()])
