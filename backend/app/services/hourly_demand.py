"""Hourly booked-demand estimates; no credentials, external API or persisted model.

The target is scheduled starts and distinct bays reserved at any point in an hour,
not searches, unmet demand, or actual vehicle presence. All times are IST.
"""
from datetime import timedelta
from functools import lru_cache
from math import ceil, floor, sin, cos, pi

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sqlalchemy import select

from app.models import Booking, Space
from app.services.market import IST, trust, within

HISTORY_DAYS = 56
HOURS = 24
TRAIN = 42 * HOURS
VALIDATION = 49 * HOURS
QUALIFYING = ("CONFIRMED", "ACTIVE", "COMPLETED")
DEMO_CAPACITY = 20


def features(first, count):
    """Calendar-only features known at prediction time (no future booking labels)."""
    result = []
    for i in range(count):
        stamp = first + timedelta(hours=i)
        h, d = stamp.hour, stamp.weekday()
        result.append([h, d, int(d >= 5), sin(2*pi*h/24), cos(2*pi*h/24),
                       sin(2*pi*d/7), cos(2*pi*d/7)])
    return np.asarray(result)


def seasonal_fit(first, values):
    groups = [[] for _ in range(168)]
    for i, value in enumerate(values):
        stamp = first + timedelta(hours=i)
        groups[stamp.weekday()*24 + stamp.hour].append(value)
    return np.array([np.mean(group) for group in groups])


def seasonal_predict(first, count, means):
    return np.array([means[stamp.weekday()*24 + stamp.hour]
                     for stamp in (first + timedelta(hours=i) for i in range(count))])


def forest():
    return RandomForestRegressor(n_estimators=48, max_depth=9, min_samples_leaf=3,
                                 random_state=42, n_jobs=1)


def scores(actual, predicted):
    error = np.asarray(actual) - predicted
    return {"mae": round(float(np.mean(np.abs(error))), 3),
            "rmse": round(float(np.sqrt(np.mean(error**2))), 3)}


def fit_target(first, history, future):
    """42 days fit; 7 days choose model; 7 untouched days evaluate winner.

    After measuring the holdout, refit the selected algorithm on all 56 days.
    Both the forest and the hour-of-week seasonal mean have their own holdout
    scores; selection never inspects the final seven days.
    """
    y = np.asarray(history, dtype=float)
    x = features(first, len(y))
    validation_first = first + timedelta(hours=TRAIN)
    test_first = first + timedelta(hours=VALIDATION)
    rf = forest().fit(x[:TRAIN], y[:TRAIN])
    baseline = seasonal_fit(first, y[:TRAIN])
    rf_val = scores(y[TRAIN:VALIDATION], rf.predict(x[TRAIN:VALIDATION]))["mae"]
    base_val = scores(y[TRAIN:VALIDATION], seasonal_predict(validation_first, VALIDATION-TRAIN, baseline))["mae"]
    use_rf = rf_val < base_val
    rf.fit(x[:VALIDATION], y[:VALIDATION])
    baseline = seasonal_fit(first, y[:VALIDATION])
    rf_test = scores(y[VALIDATION:], rf.predict(x[VALIDATION:]))
    base_test = scores(y[VALIDATION:], seasonal_predict(test_first, len(y)-VALIDATION, baseline))
    if use_rf:
        rf.fit(x, y)
        predicted = rf.predict(features(future, 7*24))
    else:
        predicted = seasonal_predict(future, 7*24, seasonal_fit(first, y))
    return predicted, {"selected": "Random Forest" if use_rf else "Seasonal hourly mean",
                       "validation_mae": {"random_forest": rf_val, "seasonal_mean": base_val},
                       "test": {"random_forest": rf_test, "seasonal_mean": base_test,
                                "selected": rf_test if use_rf else base_test}}


@lru_cache(maxsize=16)
def fit_hourly(first, starts, reserved, future):
    # Small, fixed-size aggregates only. The cache key includes the entire
    # training series and date; no owner IDs, addresses or raw records.
    y_starts, start_metrics = fit_target(first, starts, future)
    y_reserved, reserved_metrics = fit_target(first, reserved, future)
    return tuple(y_starts), tuple(y_reserved), start_metrics, reserved_metrics


def synthetic_history(first):
    """Simulate arrivals and 1–3 h bookings in a fictional 20-bay car park."""
    rng = np.random.default_rng(42)
    release = np.zeros(DEMO_CAPACITY, dtype=int)
    starts, reserved = [], []
    for i in range(HISTORY_DAYS*24):
        stamp = first + timedelta(hours=i)
        h = stamp.hour
        peak = 7*np.exp(-((h-9)/3)**2) + 5*np.exp(-((h-18)/3)**2)
        demand = rng.poisson(.5 + peak*(.65 if stamp.weekday() >= 5 else 1))
        free = np.flatnonzero(release <= i)
        arrivals = min(int(demand), len(free))
        release[free[:arrivals]] = i + rng.integers(1, 4, size=arrivals)
        starts.append(arrivals)
        reserved.append(int(np.count_nonzero(release > i)))
    return starts, reserved


def overlap_indices(start, end, first, count):
    """Half-open [start,end); include an hour if a reservation overlaps it."""
    a = max(0, floor((start-first).total_seconds()/3600))
    b = min(count, ceil((end-first).total_seconds()/3600))
    return range(a, max(a, b))


def history_and_known(records, first, today, future):
    count = HISTORY_DAYS*24
    starts = [0]*count
    reserved = [set() for _ in range(count)]
    known = [set() for _ in range(7*24)]
    for space_id, start, end, status, expires in records:
        if status in QUALIFYING:
            if first <= start < today:
                starts[floor((start-first).total_seconds()/3600)] += 1
            for i in overlap_indices(start, end, first, count):
                reserved[i].add(space_id)
        # The query has already excluded expired holds. Known future
        # reservations are a lower bound, not inputs to the fitted model.
        if status in ("CONFIRMED", "ACTIVE", "HELD"):
            for i in overlap_indices(start, end, future, 7*24):
                known[i].add(space_id)
    return starts, [len(bays) for bays in reserved], known


def pricing_hint(available, reserved):
    """Conservative rule-based scenario; not a learned price-elasticity model."""
    if not available:
        return None
    utilisation = reserved / available
    return 10 if utilisation >= .70 else -10 if utilisation < .30 else 0


def report(db, owner_id, now, *, context_hour=None):
    today = now.astimezone(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    first = today - timedelta(days=HISTORY_DAYS)
    future = today + timedelta(days=1)
    end = future + timedelta(days=7)
    query = select(Space).where(Space.status == "LIVE")
    if owner_id is not None:
        query = query.where(Space.owner_id == owner_id)
    spaces = {s.id: s for s in db.scalars(query)
              if trust(s.identity, s.permission, s.permission_expiry, s.access, now=now) == "LIVE"}
    public_context = context_hour is not None
    if public_context and (len(spaces) < 10 or len({s.owner_id for s in spaces.values()}) < 3):
        return None
    records = []
    if spaces:
        # Join ownership in SQL, then filter to the currently trusted cohort.
        q = select(Booking.space_id, Booking.start, Booking.end, Booking.status, Booking.expires).join(Space).where(
            Space.status == "LIVE", Booking.start < end, Booking.end > first,
            Booking.status.in_(QUALIFYING) | ((Booking.status == "HELD") & (Booking.expires > now)))
        if owner_id is not None:
            q = q.where(Space.owner_id == owner_id)
        records = (row for row in db.execute(q) if row.space_id in spaces)
    starts, reserved, known = history_and_known(records, first, today, future)
    daily = [sum(starts[i:i+24]) for i in range(0, len(starts), 24)]
    active = sum(n > 0 for n in daily)
    observed_starts = sum(starts)
    synthetic = not (spaces and active >= 28 and any(daily[:7]) and any(daily[-7:]))
    if synthetic and public_context:
        return None
    if synthetic:
        starts, reserved = synthetic_history(first)
    forecast_starts, forecast_reserved, start_metrics, reserved_metrics = fit_hourly(
        first, tuple(starts), tuple(reserved), future)
    values = []
    for i, (predicted_starts, predicted_reserved) in enumerate(zip(forecast_starts, forecast_reserved)):
        if public_context and i != context_hour:
            continue
        stamp = future + timedelta(hours=i)
        if synthetic:
            capacity, committed = DEMO_CAPACITY, None
        else:
            finish = stamp + timedelta(hours=1)
            open_ids = {s.id for s in spaces.values()
                        if s.permission_expiry >= finish and within(s, stamp, finish)}
            if public_context and (len(open_ids) < 10 or len({spaces[k].owner_id for k in open_ids}) < 3):
                return None
            capacity = len(open_ids)
            committed = len(open_ids.intersection(known[i]))
        busy = min(capacity, max(0, committed or 0, float(predicted_reserved)))
        busy = round(busy, 2)
        values.append(dict(time=stamp.isoformat(), starts=round(float(predicted_starts), 2),
                           eligible_bays=capacity, reserved=busy,
                           available=round(capacity-busy, 2), known_reserved=committed,
                           price_hint_pct=pricing_hint(capacity, busy)))
    return dict(synthetic=synthetic, inventory_count=len(spaces), observed_starts=observed_starts,
                active_days=active, history_days=HISTORY_DAYS, training_days=42,
                validation_days=7, test_days=7, as_of=now.isoformat(), timezone="Asia/Kolkata",
                metrics={"starts": start_metrics, "reserved": reserved_metrics}, values=values)
