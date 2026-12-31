from datetime import date, timedelta
from app.services.forecast import forecast, predict

TODAY = date(2026, 12, 31)


def test_seasonality_and_dates():
    rows = {TODAY - timedelta(days=i): (21 if i % 7 == 6 else 7) for i in range(1,57)}
    result = forecast(rows, TODAY)
    assert not result['synthetic']
    assert result['model_mae'] < result['baseline_mae']
    assert result['values'][0]['date'] == TODAY + timedelta(days=1)
    assert result['values'][-1]['date'] == TODAY + timedelta(days=7)
    assert result['values'][0]['expected'] > result['values'][1]['expected']
    assert forecast({**rows, TODAY:999, TODAY+timedelta(days=1):999}, TODAY) == result


def test_sparse_history_and_example_isolation():
    sparse = forecast({TODAY-timedelta(days=1):100}, TODAY)
    assert sparse['synthetic'] and sparse['active_days'] == 1
    assert sparse['values'] == forecast({}, TODAY)['values']


def test_baseline_and_holdout():
    rows = {TODAY - timedelta(days=i): (10 if i > 14 else 24) for i in range(1,57)}
    result = forecast(rows, TODAY)
    assert result['method'] == 'Historical mean'
    assert result['model_mae'] == result['baseline_mae'] == 14
    assert result['values'][0]['expected'] == 13.5
    assert predict([10] * 42) == [10] * 7
