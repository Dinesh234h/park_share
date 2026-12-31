# Database performance verification

## Search bottleneck and implementation

The original search selected every live space for the requested vehicle type and issued one conflict query and one owner-rating query for each nearby, eligible bay. For N eligible spaces with no conflicts, this was 2 + 2N SELECT statements (configuration and space lookup included).

Step 3 used a latitude/longitude bounding rectangle to filter candidates before exact Haversine calculations. Step 5 expanded the rectangle by half a public grid cell and evaluates Haversine distances to the rounded public coordinates to protect private locations. The historical timing comparison below is from Step 3; the constant two-query regression remains in place. A SQL NOT EXISTS check excludes blocking overlaps, and one grouped rating query joins each candidate owner's average to the candidate spaces. Availability schedules, expiry, blackouts and privacy checks remain in place. Search still computes global scores before paging to preserve ranking.

Booking reads now apply authorization in SQL, including a guard's assigned building, and join space/vehicle data before serialization. The optional pages for booking, listing, dispute and ledger reads use SQL LIMIT/OFFSET. Earnings totals aggregate the entire authorized ledger in SQL irrespective of page size.

## Measured query counts

Measured locally using Python 3.12, SQLAlchemy, FastAPI TestClient and a disposable SQLite database seeded with the original demo plus 100 synthetic nearby bays. Both versions ran against the same database rows (upgraded in place with Alembic) and the same Indiranagar one-hour search. An SQLAlchemy before_cursor_execute listener counted SELECT and WITH statements. Five warm requests per version were measured, after one discarded warm-up. The two full unpaginated JSON responses were byte-for-byte identical after sorting object keys.

| Metric | Previous code | Optimized code |
|---|---:|---:|
| Matching spaces | 103 | 103 |
| SELECT/CTE statements per search | 208 | 2 |
| Median local request time (5 runs) | 185.16 ms | 24.92 ms |

This is a controlled synthetic benchmark, not a production latency or throughput guarantee. Query count decreased by 99.0%. Latency depends on the database, hardware, data distribution and traffic.

## Indexes and tradeoffs

| Index | Purpose |
|---|---|
| ix_spaces_search_bounds (status, vehicle, lat, lon) | Filter live compatible spaces geographically |
| ix_bookings_status_expires (status, expires) | Expired-hold maintenance |
| ix_bookings_driver_created (driver_id, created_at, id) | Driver booking history |
| ix_bookings_created_id (created_at, id) | Ordered booking history |
| ix_bookings_space_rating (space_id, rating) | Rating aggregation per owner |

On the synthetic SQLite database, EXPLAIN QUERY PLAN confirmed use of ix_spaces_search_bounds for status, vehicle and latitude range filtering. The existing reservation interval and PostgreSQL exclusion constraints remain unchanged. These indexes add storage and write overhead. PostgreSQL may choose sequential scans on small tables; actual index usage and workload performance should be measured against representative deployments.

## Regression tests

`backend/tests/test_query_performance.py` checks constant search query count as inventory grows, radius boundary handling, conflict and expired-hold semantics, global sorting across pages, authorization and totals across pages, parameter validation, and bounded booking list queries. Migration tests verify the frozen legacy schema can upgrade through revision 0003 and preserve rows.

API clients can opt into bounded responses via limit/offset. The bundled frontend continues to use the existing unpaginated endpoints to preserve dashboard-wide totals and filters. Adding frontend pagination and testing production-scale loads remain future work.
