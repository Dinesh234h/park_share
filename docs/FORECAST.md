# Booking demand forecast

Open Analytics as an owner, manager or admin. Expand the synthetic example on a fresh demo. Its fixed-seed sample is generated in memory, never written to the ledger and never mixed with operator counts. Example errors only describe generated data.

The analytics API groups confirmed, active and completed scheduled starts by IST date within the same ownership scope as the dashboard. It uses 56 complete days ending yesterday, including zero days. At least 28 days must have starts, including activity in both the oldest and newest weeks. This heuristic cannot distinguish missing records from zero demand.

The first six weeks train a weekday regression. For each weekday the prediction is (sum of starts on that weekday + 2 × overall daily mean) / (weeks + 2). This is ridge regression on weekday offsets with an unpenalized intercept for balanced full weeks. Shrinkage reduces the impact of isolated spikes.

Compare against the training mean using mean absolute error on the final two weeks. Choose the mean on ties, refit the winner on all eight weeks and return tomorrow through day seven. The displayed validation error helps choose the model. It is not an independent estimate of future performance. Historical statuses use their current values, so this is a retrospective comparison.

The output estimates expected booking starts, not unmet demand, unique drivers or guaranteed occupancy. Supply changes, holidays and already scheduled future bookings are not modeled. Validate with rolling backtests on representative data before using it for operational decisions.

## Hourly machine-learning forecast

The existing seven-day weekday-ridge forecast remains available. The new **Intelligent demand forecast** in Owner, Building Manager or Admin → Analytics calls `GET /api/reports/demand-forecast` (also under `/api/v1`). Drivers and guards receive 403. Admins see all eligible inventory; owners and managers see their own.

- **Targets:** expected booking starts per IST hour and the number of distinct bays with a qualifying scheduled reservation overlapping any part of that hour. Half-open intervals prevent counting a booking that ends exactly when the hour starts. These are scheduled reservations, not physical occupancy, searches or unconstrained demand.
- **Dataset:** 56 complete days for currently trusted live bays. Calendar features (hour, weekday, weekend and cyclical encodings) are known before prediction. Canceled, expired and failed reservations are excluded from training. Today and future bookings are not included in training. At least 28 active days, with activity in the first and last weeks, are required. Current status and current inventory are retrospective proxies; historical availability and point-in-time status snapshots are unavailable.
- **Candidate models:** Scikit-learn Random Forest regression (48 trees, depth capped at 9, minimum leaf size 3, seed 42) versus the historical mean for the same hour of the week. Fit and select each target separately. The first 42 days train both candidates, the next seven choose the lower validation MAE (seasonal mean wins ties), and the final seven days evaluate both candidates without informing selection. Both refit on the first 49 days for that holdout; only the winner refits on all 56 days for tomorrow through the seventh future day. MAE and RMSE measure the raw model forecasts before future schedule/commitment adjustments, in starts/hour or bays/hour; they are not accuracy percentages. The resulting retrospective holdout is not an estimate of generalized production performance.
- **Insufficient history:** a fixed-seed simulated arrival/duration process in a fictional 20-bay car park supplies a self-contained example. Its values, error metrics, availability and pricing suggestions are explicitly synthetic, never mixed with real counts or inserted into the database. Actual scoped history counts are shown only as an explanation for the fallback.
- **Availability estimates:** future full-hour capacity respects the current weekly schedule, blackouts, and permission expiry; forecast reserved bays are clamped between known overlapping, still-blocking reservations/holds in eligible bays and capacity. Free bays = eligible minus estimated reserved. Fractional expectations are not guaranteed availability. Starts remain a history-only estimate (not a capacity-constrained count). The independent server-side booking checks still apply. The synthetic example assumes 20 always-open bays and no known reservations.
- **Price scenario:** estimated reserved/eligible utilization of ≥70% shows +10%, <30% shows −10%, otherwise keep the base rate. No suggestion for zero eligible capacity. This is an illustrative rule, not a trained price optimizer; it never writes rates or changes booking quotes.
- **Operational design:** NumPy + Scikit-learn run locally in the Python backend; no API key, external model service, persisted model file or schema migration is needed. Only fixed-size aggregate series feed the model; the bounded in-process cache is keyed by the complete series and forecast date. The endpoint returns seven days × 24 hours, model-selection and holdout metrics. Forecasts are descriptive decision support, not guaranteed booking availability; before production, validate with longer representative time series, historical inventory versions, rolling-origin backtests and load testing. The standalone file preview still requires the live backend for analytics.

Tests: `backend/tests/test_hourly_demand.py` covers temporal splits, deterministic simulation, interval semantics and pricing thresholds; `backend/tests/test_market.py` covers real-history and fallback paths, operator authorization, schedule blackouts and known reservations; `e2e/test_design_browser.py` covers day/hour selection, chart modes and theme layout.

### Dashboard preview (generated example data)

![Hourly forecast in Urban Mint](previews/hourly-demand-light.png)

[View the Midnight Drive version](previews/hourly-demand-dark.png).
