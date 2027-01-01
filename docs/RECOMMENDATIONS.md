# Personalized parking search

Open **Driver → Find parking → Personalize results** in the running app. On a freshly seeded database with the default Indiranagar car search, Metro Corner has the lowest price. Balanced personalization moves Cedar Courtyard up because the demo driver completed two trips there. Select **Lower cost** to see Metro Corner first again. Expand **Why this result?** to inspect the weights. **Use standard ranking** returns to the public search. The standalone offline preview keeps its standard sort.

## How ranking works

1. The regular search and recommendation routes share a candidate query. Vehicle type, public-grid radius, verified listing, hours, blackouts and overlapping reservations constrain eligibility. Recommendations also exclude a driver's own listings. Standard search retains its existing API and weights.
2. The driver endpoint uses the authenticated identity. It reads up to 100 recent completed booking rows in the last 180 days for the requested vehicle category, taking one sample per group for up to 20 trips. Cancellations, future ends and incomplete trips have no influence. A multi-night reservation contributes once. Price uses the booked hourly rate in paise. Cover uses the current listing attribute.
3. Each trip raises the history weight by 8 percentage points up to 32%. The remaining weight goes to the normal distance, price, rating and verification score. With no history, Balanced uses the normal score. The history score combines affordability (40%, median past rate divided by candidate rate, capped at one), frequency of visiting that bay (35%), and frequency of choosing the same cover type (25%).
4. **Lower cost** and **Closer first** reserve 35% of the final score for the cheapest candidate rate divided by this rate, or one minus the public distance divided by the search radius. Both scale the existing blend to 65%. These are soft preferences. The price and distance sorts still provide strict ordering. We have no history of trip destinations, so proximity uses the current destination only.
5. Scores sort globally before pagination. Ties break by public distance, rate and listing ID. Explanations reflect the whole search before the local residential/commercial display filter. A score is a ranking value, not a probability.

## Forecast and data boundaries

The optional citywide indicator uses the hourly forecast for the arrival hour in IST across all vehicle classes, from tomorrow through day seven. It requires history sufficient for the existing model, at least ten full-hour eligible bays and at least three operators at that hour. Only a broad band is shown (limited at up to 30% estimated free, plentiful above 70%, moderate otherwise). Synthetic fallback data never drives this indicator. The fresh demo has only two supplying operators so the indicator stays hidden. Forecasts do not change ranking, quotes or availability checks. A citywide signal cannot distinguish individual listings.

The ranking is a deterministic heuristic. The separate forecast compares Random Forest and a seasonal baseline. Ranking weights have not been validated against real conversion data. Evaluate on held-out trips using top-k retrieval and compare to ordinary search before claiming improvements. For a larger deployment, precompute the citywide indicator and measure latency.

## API and tests

Use authenticated GET `/api/recommendations` or `/api/v1/recommendations` with the same location, start, end, vehicle, radius and optional pagination parameters as search. The optional `priority` accepts `balanced`, `budget` or `nearby`. The response contains `results`, `history_count`, `priority` and nullable `city_availability`. Results include a `match` explanation and final score. Responses are private with caching disabled. No new database tables, stored preferences or external service are required.

From backend run `python -m pytest -q tests/test_recommendations.py`. With a fresh local demo running, run `python e2e/test_browser.py` from the repository root using the documented Chromium setup.
