"""Seven-day booking-start estimates with chronological validation."""
from datetime import timedelta
from random import Random


def predict(history, horizon=7):
    """Ridge regression on weekday indicators, penalizing offsets from the mean.

    The training window contains whole weeks. With balanced weekday counts,
    the centered one-hot design gives this closed form for penalty 2.
    """
    assert len(history) >= 7 and len(history) % 7 == 0
    mean = sum(history) / len(history)
    return [(sum(history[i % 7::7]) + 2 * mean) / (len(history) // 7 + 2)
            for i in range(horizon)]


def estimate(counts, today):
    # All 56 observations end yesterday. Do not use the partial current day.
    train, actual = counts[:-14], counts[-14:]
    fitted = predict(train, 14)
    flat = sum(train) / len(train)

    def mae(values):
        return sum(abs(y - p) for y, p in zip(actual, values)) / len(actual)

    model_error, baseline_error = mae(fitted), mae([flat] * 14)
    use_model = model_error < baseline_error
    # Refit through yesterday, then skip today's prediction.
    future = predict(counts, 8)[1:] if use_model else [sum(counts) / len(counts)] * 7
    return dict(method='Weekday ridge regression' if use_model else 'Historical mean',
                model_mae=round(model_error, 3), baseline_mae=round(baseline_error, 3),
                values=[dict(date=today + timedelta(days=i), expected=round(n, 2))
                        for i, n in enumerate(future, 1)])


def forecast(rows, today):
    first = today - timedelta(days=56)
    counts = [0] * 56
    for day, count in rows.items():
        if first <= day < today:
            counts[(day - first).days] = count
    # Require evidence of activity in the first week and across the window.
    active = sum(n > 0 for n in counts)
    result = dict(active_days=active, starts=sum(counts))
    if active >= 28 and any(counts[:7]) and any(counts[-7:]):
        return dict(**result, synthetic=False, **estimate(counts, today))
    rng = Random(42)
    example = [(14 if (first + timedelta(days=i)).weekday() < 5 else 5)
               + rng.randint(-2, 2) for i in range(56)]
    return dict(**result, synthetic=True, **estimate(example, today))
