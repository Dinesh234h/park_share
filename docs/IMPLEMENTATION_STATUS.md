# Milestones and traceability (current prototype)

This repository extends the earlier Phase 1 foundation rather than overwriting its unrelated files. It delivers a runnable local vertical slice and an offline browser demo. The original A-to-Z prompt is included as the requirements source. 

| Requirement area | Implemented modules / UI / tests | Remaining before prompt-complete |
|---|---|---|
| A Foundation | Auth/account models and endpoints, dashboard, role seed, protected APIs, development database, Alembic migrations, foundation and migration tests | Server-side token revocation/refresh sessions, CSRF/cookie migration and deployment hardening |
| B Supply/trust | Space model, listing form, batch bays, weekly hours, owner blackout, admin decisions and expiry, tests | Physical documents upload/private files, organisation hierarchy and invitations, complete edit/review workflow, CSV import/export, calendar |
| C Discovery/reservation | Locality filter, pricing score, distance, public grid distances and markers, Leaflet map with automatically loaded OSM tiles, coordinate/GPS destination search, privacy-aware API, set-based search, optional API pagination and composite query indexes; DB bay lock, expiry, batch intervals, parallel SQLite/PostgreSQL tests, PostgreSQL exclusion migration | Production tile service/contact and address geocoding, load tests at deployment scale, quote IDs/expiry and request idempotency, full filters, frontend pagination controls |
| D Payments | Local adapter, atomic capture, ledger, simulated refunds, optional Razorpay test order, signed callback and raw-body webhook verification, capture reconciliation, late-capture review, group payment, receipt, mocked provider tests | Real sandbox account verification, automated gateway refunds and fulfilled-payment refund ledger reconciliation, event inbox/monitoring, production payment lifecycle |
| E Gate/trust | Manual OTP + signed booking/direction QR, browser camera and image decoder, scoped operator, actual active occupancy check, request rate limit, separate entry/exit codes, review and dispute, automatic lifecycle-managed maintenance worker, idempotent no-show/overstay events, standalone worker process | Physical camera acceptance testing, secure credential storage/rotation review, durable distributed rate limits, user-facing notifications and incident escalation, overstay additional payment, external worker monitoring |
| F Reporting/commercial | Database-derived counts, ledger & PDFs, hourly ML forecasts (Random Forest vs seasonal baseline, chronological test MAE/RMSE, availability estimates and advisory price scenarios), 50 individually addressable commercial bays, consecutive-night group quotes and holds, independent scenario tests | Date-filtered utilization / historical schedule versions, floor/site capacity charts, all date selections, detailed guard management, payout/reconciliation |
| G UI/QA | Responsive desktop/mobile, Chromium workflow and offline preview, Vite build, API, browser and offline preview regression tests | Full test checklist, TypeScript conversion, exhaustive accessibility/security/production readiness |

## Architectural notes

```mermaid
flowchart LR
 UI[React role UI] --> API[FastAPI REST]
 API --> AUTH[Authentication and scoped authorization]
 API --> TRUST[Trust and availability]
 API --> RES[Reservation and pricing]
 RES --> DB[(SQLAlchemy DB)]
 AUTH --> DB
 TRUST --> DB
 API --> PAY[Local demo / Razorpay test payment]
 PAY --> PGW[Razorpay test API]
 PAY --> DB
 API --> GATE[OTP / QR access]
 GATE --> DB
 API --> PDF[ReportLab receipts and reports]
 DB --> PDF
```

```mermaid
erDiagram
 USERS ||--o{ SPACES : owns
 USERS ||--o{ VEHICLES : owns
 USERS ||--o{ BOOKINGS : requests
 SPACES ||--o{ BOOKINGS : reserves
 VEHICLES ||--o{ BOOKINGS : uses
 BOOKINGS ||--o{ LEDGER : posts
 BOOKINGS ||--o{ DISPUTES : concerns
 USERS ||--o{ GUARD_ASSIGNMENTS : assigned
 USERS ||--o{ AUTH_SESSIONS : authenticates
 AUTH_SESSIONS ||--o{ USED_REFRESH_TOKENS : rotates
 USERS ||--o{ AUDIT_LOG : acts
```

Actual booking status is separate from payment/disputes. A booking stores integer paise, policy snapshot, interval, grouping key, hold expiry, actual timestamps and state. Space holds are half-open, compared under a physical bay lock; The PostgreSQL GiST exclusion constraint is versioned in Alembic and exercised in integration tests. SQLite writer locking is development-only. A group is committed atomically in one transaction. Booking/group capture creates one immutable CAPTURE ledger record each, refund adds reversal. Reports sum ledger entries. QR carries a HMAC-signed versioned booking/direction pass, bound to the rotating credential version; manual authenticated OTP check-in remains the fallback. Images and camera frames are decoded locally and never sent to the server. Only an explicit operator submission can change booking status.

## Useful assumptions and constraints
- A simple synthetic declaration replaces uploaded identity documents for this prototype. Approval is manual and not legal certification.
- The demo uses synthetic Bengaluru coordinates; the live application shows public grid pins over optional street geometry and supports coordinate/GPS searches. Exact coordinates are withheld until booking confirmation or authorized private listing access. The standalone preview keeps its schematic map.
- Live authentication now uses short-lived memory-only access JWTs, rotating HttpOnly cookies, revocable database sessions and browser-origin checks. See [authentication security](AUTH_SECURITY.md) for limitations and deployment prerequisites.
- PostgreSQL is recommended for concurrency, but the local launch defaults to SQLite for easy evaluation. Both databases use the same versioned Alembic migration chain. Existing matching legacy schemas are adopted in place; backups and verification of deployment environments are still necessary.
- In the offline preview, all data, roles, access and payments are browser simulation, not authentication or a security boundary. Do not enter real information. Its local demo state persists per browser profile. It is not the deployed FastAPI app.
- The demo adapter is denied for PARKSHARE_ENV=production; seed command also fails closed in production. The app nevertheless needs extensive hardening before deployment.
