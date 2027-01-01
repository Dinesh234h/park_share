"""Read-only, content-based parking recommendations for a signed-in driver."""
from collections import Counter
from datetime import timedelta
from statistics import median
from typing import Literal

from sqlalchemy import select

from app.models import Booking, Space, Vehicle
from app.services.market import IST

Priority = Literal["balanced", "budget", "nearby"]


def recent_trips(db, driver_id, vehicle, now):
    # One sample per reservation group prevents a multi-night stay dominating.
    query = (select(Booking.group_id, Booking.space_id, Booking.rate, Space.covered)
             .join(Space, Space.id == Booking.space_id)
             .join(Vehicle, Vehicle.id == Booking.vehicle_id)
             .where(Booking.driver_id == driver_id, Vehicle.category == vehicle,
                    Booking.status == "COMPLETED", Booking.end <= now,
                    Booking.end >= now - timedelta(days=180))
             .order_by(Booking.end.desc(), Booking.id.desc()).limit(100))
    groups = {}
    for row in db.execute(query):
        groups.setdefault(row.group_id, row)
        if len(groups) == 20:
            break
    return list(groups.values())


def rank(rows, trips, priority, radius):
    """Blend bounded, individually explainable signals before pagination."""
    if not rows:
        return []
    usual = median(t.rate for t in trips) if trips else None
    visits = Counter(t.space_id for t in trips)
    cover = Counter(t.covered for t in trips)
    cheapest = min(r["rate"] for r in rows)
    nearest = min(r["distance"] for r in rows)
    history_weight = min(len(trips), 4) * .08
    priority_weight = 0 if priority == "balanced" else .35
    for r in rows:
        reasons = []
        affinity = 0
        if trips:
            budget = min(1, usual / r["rate"])
            familiarity = visits[r["id"]] / len(trips)
            shelter = cover[r["covered"]] / len(trips)
            affinity = .40 * budget + .35 * familiarity + .25 * shelter
            if familiarity:
                reasons.append("You’ve parked here before")
            if budget == 1:
                reasons.append("At or below your usual hourly rate")
            if shelter > .5:
                reasons.append("Matches your usual " + ("covered" if r["covered"] else "open") + " bay")
        if r["rate"] == cheapest:
            reasons.append("Lowest hourly rate in this search")
        if r["distance"] == nearest:
            reasons.append("Among the closest matches")
        if not reasons:
            reasons.append("Matches your vehicle and requested time")
        preference = (cheapest / r["rate"] if priority == "budget"
                      else max(0, 1 - r["distance"] / radius))
        base = r["score"]
        combined = ((1 - history_weight) * base + history_weight * affinity)
        r["score"] = round((1 - priority_weight)*combined + priority_weight*preference, 4)
        r["match"] = dict(reasons=reasons, base_score=base,
                          history_weight=round(history_weight*(1-priority_weight), 4),
                          priority_weight=priority_weight)
    return sorted(rows, key=lambda r: (-r["score"], r["distance"], r["rate"], r["id"]))


def city_outlook(db, start, now):
    """Broad citywide context only. No operator totals or per-bay predictions."""
    today = now.astimezone(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    index = int((start - (today + timedelta(days=1))).total_seconds() // 3600)
    if not 0 <= index < 168:
        return None
    from app.services.hourly_demand import report
    city = report(db, None, now, context_hour=index)
    if not city:
        return None
    hour = city["values"][0]
    if hour["eligible_bays"] < 10:
        return None
    ratio = hour["available"] / hour["eligible_bays"]
    return "limited" if ratio <= .3 else "plentiful" if ratio > .7 else "moderate"
