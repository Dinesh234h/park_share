# Background booking maintenance

## Architecture

The local FastAPI process manages a separate OS thread named `parkshare-maintenance` by default. Initialization runs Alembic before that thread starts. Each cycle has its own database sessions and commits changes one bay at a time. The thread performs an immediate cycle and then waits on a threading.Event for the configured interval, so shutdown interrupts the wait. FastAPI joins the thread before disposing of the database engine. The standalone CLI runs the same cycle on a separate process and handles SIGINT and SIGTERM.

## Booking lifecycle rules

| Trigger | Transition or action |
|---|---|
| HELD and hold expires at or before current time | EXPIRED, payment EXPIRED |
| CONFIRMED and current time exceeds its stored no-show deadline | NO_SHOW; retain existing payment state |
| ACTIVE and current time exceeds its stored overstay grace deadline | One `booking.overstay_detected` audit entry; booking remains ACTIVE |
| COMPLETED, CANCELLED, NO_SHOW or EXPIRED | Maintenance does not change the booking |

The exact grace intervals come from each reservation's immutable policy snapshot. Detection of an overstay does not free a physically occupied bay, modify its computed exit fee or create a financial ledger entry. The normal access/checkout workflow remains authoritative.

## Concurrency, scheduling and observability

1. A query selects only candidate bays with potentially due bookings, in keyset batches.
2. The worker acquires the same per-bay lock used for reservation, payment and access operations.
3. It re-reads due rows (with row-level locks in PostgreSQL) and validates the booked policy. The state transition and its audit record share one transaction.
4. Repeated or concurrent cycles skip already-processed transitions. An overstay audit is deduplicated under the bay lock.
5. Errors roll back the current transaction. The loop retries using capped exponential backoff and avoids printing credentials or SQL parameters.
6. New composite indexes support overdue scans and the audit existence check, using Alembic revision `0004_maintenance_indexes`.

The embedded status is visible at `/api/health`; the detailed status endpoint `/api/v1/admin/maintenance` requires an admin login. It reports the last completed cycle, aggregate transition counts, and consecutive failures for the current API process. Health is process-local and does not report on a standalone worker. In a multi-instance deployment, disable the embedded worker and supervise a dedicated process using deployment infrastructure.

## Verification

Automated tests exercise both SQLite and PostgreSQL, including deadline boundaries, different grace periods, atomic state/audit transitions, concurrent runs, no financial mutations, automatic processing with no booking requests, later scheduled cycles, retry recovery, access control and clean thread shutdown. Existing browser flows are tested separately. No real notifications, payments, or external hardware are used.
