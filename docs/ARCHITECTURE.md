# ParkShare architecture

The React app and FastAPI API share one origin in the bundled build. The API serves the compiled frontend and exposes routes under both /api and /api/v1. During development Vite proxies API requests.

```mermaid
flowchart LR
    Browser[React browser] --> API[FastAPI]
    Browser -->|Visible street tiles| OSM[OpenStreetMap]
    Browser -->|Test checkout| Gateway[Razorpay test]
    Gateway -->|Webhook| API
    API -->|Order and verification| Gateway
    API --> Auth[Session and role checks]
    Auth --> Services[Booking, access and reporting services]
    Services --> DB[(PostgreSQL or SQLite)]
    Worker[Maintenance worker] --> DB
    Alembic[Schema migrations] --> DB
```

The browser decodes camera frames locally. A guard submits the credential to the API for authorization and validation. Search exposes approximate map pins. See [gate access](QR_GATE_ACCESS.md), [session security](AUTH_SECURITY.md) and [test payments](RAZORPAY_TEST_PAYMENTS.md).

## Core relationships

This diagram selects the relationships relevant to a reservation. Roles, configuration, audit events and other operational fields are omitted.

```mermaid
erDiagram
    USERS ||--o{ AUTH_SESSIONS : opens
    AUTH_SESSIONS ||--o{ USED_REFRESH_TOKENS : rotates
    USERS ||--o{ SPACES : owns
    USERS ||--o{ VEHICLES : registers
    USERS ||--o{ BOOKINGS : requests
    SPACES ||--o{ BOOKINGS : reserves
    VEHICLES ||--o{ BOOKINGS : uses
    BOOKINGS ||--o{ LEDGER : posts
    BOOKINGS ||--o{ DISPUTES : concerns
    USERS ||--o{ GUARD_ASSIGNMENTS : receives
```

Each occurrence has a booking row. A shared group ID links multiple nights. The server stores rate and policy snapshots, integer paise and time windows. Captures add positive ledger entries. Refunds add signed reversals. Joining a booking directly to multiple ledger rows can inflate booking counts, so the analytics service computes starts and collections separately.

## Booking lifecycle

```mermaid
stateDiagram-v2
    [*] --> HELD
    HELD --> CONFIRMED: payment captured
    HELD --> EXPIRED: hold timeout
    HELD --> CANCELLED: failed demo payment
    CONFIRMED --> CANCELLED: permitted cancellation
    CONFIRMED --> NO_SHOW: arrival window missed
    CONFIRMED --> ACTIVE: verified check-in
    ACTIVE --> COMPLETED: verified check-out
```

These are the main booking transitions. Payment reconciliation and dispute states are tracked separately. The worker processes expired holds and no-shows. The default application starts the worker in its lifespan. A standalone worker can be used with the embedded worker disabled.

## Why two database constraints?

The PostgreSQL GiST exclusion constraint rejects intersecting half-open intervals for the same bay in HELD, CONFIRMED or ACTIVE state. An expired hold needs a state transition before the constraint stops applying. The booking flow cleans up stale holds and validates requested windows under a lock. The partial unique index on ACTIVE bookings protects physical occupancy when a driver overstays a scheduled interval. SQLite uses writer locking for the local demo.

## Verification

- [Reservation and operator tests](../backend/tests/test_market.py)
- [Migration and legacy data tests](../backend/tests/test_migrations.py)
- [Session replay tests](../backend/tests/test_sessions.py)
- [Daily forecast tests](../backend/tests/test_forecast.py) and [hourly ML tests](../backend/tests/test_hourly_demand.py)
- [Container smoke test](../e2e/container_smoke.py)

The [deployment guide](../README.md#deployment-handoff) covers private staging. Before public use, review TLS and proxy settings, distributed rate limiting, account recovery, backups, load tests, privacy practices and payment-provider requirements.
