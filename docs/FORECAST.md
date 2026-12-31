# Booking demand forecast

Open Analytics as an owner, manager or admin. Expand the synthetic example on a fresh demo. Its fixed-seed sample is generated in memory, never written to the ledger and never mixed with operator counts. Example errors only describe generated data.

The analytics API groups confirmed, active and completed scheduled starts by IST date within the same ownership scope as the dashboard. It uses 56 complete days ending yesterday, including zero days. At least 28 days must have starts, including activity in both the oldest and newest weeks. This heuristic cannot distinguish missing records from zero demand.

The first six weeks train a weekday regression. For each weekday the prediction is (sum of starts on that weekday + 2 × overall daily mean) / (weeks + 2). This is ridge regression on weekday offsets with an unpenalized intercept for balanced full weeks. Shrinkage reduces the impact of isolated spikes.

Compare against the training mean using mean absolute error on the final two weeks. Choose the mean on ties, refit the winner on all eight weeks and return tomorrow through day seven. The displayed validation error helps choose the model. It is not an independent estimate of future performance. Historical statuses use their current values, so this is a retrospective comparison.

The output estimates expected booking starts, not unmet demand, unique drivers or guaranteed occupancy. Supply changes, holidays and already scheduled future bookings are not modeled. Validate with rolling backtests on representative data before using it for operational decisions.
