from datetime import datetime, timedelta
import math

from app.services.hourly_demand import (DEMO_CAPACITY, HISTORY_DAYS, IST, fit_hourly,
                                        history_and_known, overlap_indices, pricing_hint,
                                        synthetic_history, fit_target)

TODAY = datetime(2027, 1, 1, tzinfo=IST)
FIRST = TODAY-timedelta(days=HISTORY_DAYS)
FUTURE = TODAY+timedelta(days=1)


def test_synthetic_training_and_evaluation():
    starts, reserved = synthetic_history(FIRST)
    assert (starts, reserved) == synthetic_history(FIRST)
    assert len(starts) == len(reserved) == 56*24
    assert max(reserved) <= DEMO_CAPACITY
    a, b, sm, rm = fit_hourly(FIRST, tuple(starts), tuple(reserved), FUTURE)
    assert len(a) == len(b) == 168
    assert min(a) >= 0 and min(b) >= 0 and max(b) <= DEMO_CAPACITY
    for m in (sm, rm):
        expected = "Random Forest" if m["validation_mae"]["random_forest"] < m["validation_mae"]["seasonal_mean"] else "Seasonal hourly mean"
        assert m["selected"] == expected
        key = "random_forest" if expected == "Random Forest" else "seasonal_mean"
        assert m["test"]["selected"] == m["test"][key]
        assert all(math.isfinite(v) and v >= 0 for v in m["test"][key].values())


def test_holdout_cannot_change_algorithm_selection():
    starts, _ = synthetic_history(FIRST)
    _, original = fit_target(FIRST, starts, FUTURE)
    _, changed = fit_target(FIRST, starts[:-168]+[200]*168, FUTURE)
    assert changed["selected"] == original["selected"]
    assert changed["validation_mae"] == original["validation_mae"]
    assert changed["test"] != original["test"]


def test_half_open_intervals_scope_of_training():
    h = FIRST + timedelta(hours=10)
    tail = FUTURE+timedelta(hours=2)
    records = [
        ("bay-a", h, h+timedelta(hours=1), "COMPLETED", h),
        ("bay-a", h+timedelta(minutes=30), h+timedelta(hours=2), "COMPLETED", h),
        ("bay-b", h, h+timedelta(hours=1), "CANCELLED", h),
        ("bay-c", FIRST-timedelta(hours=1), FIRST+timedelta(minutes=30), "COMPLETED", h),
        ("bay-b", tail, tail+timedelta(hours=1), "CONFIRMED", tail),
        ("bay-c", tail, tail+timedelta(hours=1), "HELD", tail),
    ]
    starts, reserved, known = history_and_known(records, FIRST, TODAY, FUTURE)
    assert sum(starts) == 2
    assert reserved[10:13] == [1, 1, 0]
    assert reserved[0] == 1
    assert known[2] == {"bay-b", "bay-c"} and not known[3]
    assert list(overlap_indices(h, h+timedelta(hours=1), FIRST, 24)) == [10]
    assert pricing_hint(0,0) is None
    assert pricing_hint(10,7) == 10 and pricing_hint(10,2.9) == -10
    assert pricing_hint(10,4) == 0
