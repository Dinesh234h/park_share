# ParkShare

**A parking marketplace prototype for Bengaluru.** Drivers search for a bay, reserve a time window and present a signed pass at the gate. Owners manage listings and earnings, building managers handle multiple bays, guards verify arrivals, and admins review listings and disputes.

[Run on Windows](#quick-start-windows-1011) · [Run with Docker](#run-the-isolated-docker-demo) · [Architecture and data model](docs/ARCHITECTURE.md) · [Demo and interview guide](docs/INTERVIEW.md) · [CI runs](https://github.com/Dinesh234h/park_share/actions)

![ParkShare driver dashboard — Urban Mint](docs/previews/urban-dashboard-light.webp)

[Light and dark themes, landing page and analytics screenshots](docs/UI_DESIGN.md)

## What happens when two drivers choose the same bay?

Both drivers may see the same search result. The API checks availability again when it creates a hold. PostgreSQL rejects overlapping reservations for the same bay with an exclusion constraint. A booking ending at 11 AM can coexist with one starting at 11 AM. Gate access separately enforces one active vehicle per bay.

| Layer | Implementation |
| --- | --- |
| Web | React, Vite, responsive CSS themes and motion, Leaflet, automatically loaded OpenStreetMap tiles and local QR decoding |
| API | Python 3.12, FastAPI, SQLAlchemy, Argon2id and revocable sessions |
| Storage | PostgreSQL 16 with Alembic migrations, SQLite for local evaluation |
| Operations | [In-app notifications, reminders and optional SMTP](docs/NOTIFICATIONS.md), background maintenance, signed QR passes, OTP fallback and PDF receipts |
| Analytics / ML | Live occupancy, ledger totals, seven-day forecast and [hourly Random Forest demand/availability estimates](docs/FORECAST.md) with chronological holdout metrics |
| Delivery | Docker Compose, GitHub Actions, pytest and Playwright |

**Demo scope.** Use synthetic data only. Checkout uses local simulation or Razorpay test mode. The forecast shows a labeled example when history is sparse. The downloadable Docker image is for evaluation. There is no public production service.

## Try it in three minutes

1. Start the full app below. Choose **Driver → Find parking** and select **Personalize results**. Compare Balanced, Lower cost and Closer first. Expand **Why this result?** to see [how ranking works](docs/RECOMMENDATIONS.md), then calculate a quote for an available bay.
2. Acquire a hold, simulate payment, check the **notification bell** and open **Bookings** to view the receipt and entry pass.
3. Switch to **Owner → Analytics**. Compare occupancy with booking starts. Explore the hourly demand forecast, day/hour controls and model evaluation, then expand the original daily forecast if offered. A fresh demo clearly labels generated example data. The standalone HTML preview covers only a subset of these flows.

## Run the isolated Docker demo

Install Docker Desktop with Linux containers and open a terminal in the extracted project root. Run:

```sh
docker compose -f compose.demo.yml up --build --wait
```

Open http://127.0.0.1:8000 and choose **Owner → Analytics**. The first build downloads dependencies. If port 8000 is occupied, set `$env:PARKSHARE_PORT="8080"` in PowerShell before starting and open http://127.0.0.1:8080. Check status with `docker compose -f compose.demo.yml ps` and startup logs with `docker compose -f compose.demo.yml logs --tail 80 app`.

Stop with `docker compose -f compose.demo.yml down`. Repeat the start command to resume. Named volumes preserve the demo database and generated signing key. The original SQLite and development PostgreSQL installations stay separate. Use synthetic data only. This local stack has public demo credentials and simulated payments. Keep it on loopback.

### Deployment handoff

GitHub Actions builds and smoke-tests the container on a disposable PostgreSQL instance, including app recreation. After a successful main container job, download the image artifact within seven days, unzip it and run `docker load -i parkshare.tar.gz` on a Linux AMD64 Docker host. Use only commits with passing database and container jobs. The resulting image is tagged `parkshare-demo:local`.

For a private staging deployment, run the image's default command on a managed container host with a dedicated PostgreSQL database, an explicit strong JWT_SECRET, PARKSHARE_ENV=production, PARKSHARE_DEMO_ENABLED=false and PARKSHARE_COOKIE_SECURE=true. Configure secrets on the host. Use HTTPS, the assigned PORT (default 8000), and /api/health. Enable btree_gist on PostgreSQL and back up data before rollout. Start one instance for migrations and the embedded worker. The default command skips demo seeding. Verify registration and sign-in over HTTPS. Retain the previous image and a tested backup for rollback. Production payment collection remains disabled. No hosting service is provisioned by this workflow.



## Quick start (Windows 10/11)

1. Extract the ZIP to a normal folder.
2. To explore without setup, open `preview/ParkShare_Interactive_Preview.html` using Chrome or Edge. It uses the browser-only adapter and synthetic local state, not the backend.
3. For the actual application, install Python 3.12, then double-click `START_WINDOWS.bat`. The first run installs Python packages, creates the local database, seeds synthetic data and opens http://127.0.0.1:8000. Allow a few seconds for the server to start, then refresh.
4. Click one of the five demo role buttons. Sign-in credentials are below. Switch roles from the sidebar. Select **Dark** or **Light** in the header to switch themes, or **Explore ParkShare** from login to view the new public introduction page.

The pre-built React frontend is included, so Node is not needed to run the bundled build. Keep the server terminal open. Use Ctrl+C to stop it. Use the offline preview when there is no Python installation or internet for installing dependencies.

## Demo credentials (development only)

All five accounts use `ParkShareDemo123!`.

| Role | Email |
|---|---|
| Driver | driver@parkshare.example.com |
| Owner | owner@parkshare.example.com |
| Manager | manager@parkshare.example.com |
| Guard | guard@parkshare.example.com |
| Admin | admin@parkshare.example.com |

If you already have a local database, demo seed is idempotent. To reset **only your own disposable local demo**, stop the server, make a backup of backend/data/parkshare.db if needed, remove that file and seed again. Never delete a production database.

## Manual startup

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
python -m scripts.seed_demo
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

API docs: http://127.0.0.1:8000/docs. API prefix /api/v1 (legacy /api also works). The single-process local server uses SQLite by default. Data persists in backend/data; the JWT secret is generated there and excluded from this package.

## Authentication and session security

The live app uses 15-minute access JWTs held in memory, rotating HttpOnly refresh cookies, database-backed revocation and server-side role checks. Profile and roles shows active sessions and lets users sign out everywhere. Existing users must sign in again after the update; account and booking data are preserved. Demo accounts remain available only in enabled development mode. See [authentication configuration, testing and interview notes](docs/AUTH_SECURITY.md).

## Optional PostgreSQL development setup

Start Docker Desktop and run `docker compose up -d postgres`. Copy .env.example to .env, set:
```
DATABASE_URL=postgresql+psycopg://parkshare:local_demo_only@127.0.0.1:5432/parkshare
```
Then follow manual startup. PostgreSQL migrations require permission to enable the `btree_gist` extension (ask your database administrator to install it beforehand if necessary). PostgreSQL 16 is covered by integration tests; production deployment still requires the security, backup/restore and load-testing work described in the status document.

## Database migrations (SQLite and PostgreSQL)

Alembic tracks schema revisions in the `alembic_version` table. The API, seed script and Windows launcher automatically upgrade the selected database before use. A new database is created from the frozen baseline revision; a matching older unversioned database is adopted in place after schema validation, preserving existing rows. An incomplete or incompatible legacy schema is rejected without modifying its data.

Before updating an existing installation, stop the API/worker and make a database backup. For the default SQLite database, use the SQLite backup API from the backend directory (choose a new backup filename):

```sh
python -c "import sqlite3; s=sqlite3.connect('data/parkshare.db'); d=sqlite3.connect('data/parkshare-before-upgrade.db'); s.backup(d); d.close(); s.close()"
```

For PostgreSQL, export the existing database with `pg_dump` using your own connection settings and verify that the backup restores into a separate disposable database. Keep backup files and credentials out of Git.

Once dependencies are installed, you can also run the commands explicitly from `backend/` using the same `DATABASE_URL` as the API:

```sh
python -m alembic current
python -m alembic upgrade head
python -m alembic current
python -m alembic history
python -m alembic check
```

To develop the next schema change, modify the ORM models and run `python -m alembic revision --autogenerate -m "describe change"` against a disposable database already at head. Review the generated revision, including its PostgreSQL-specific constraints and SQLite batch operations, and verify upgrade and downgrade on disposable databases before committing. Migration 0002 maintains PostgreSQL exclusion and partial unique constraints explicitly. Revisions 0003 and 0004 add query and maintenance indexes. Revision 0005 adds the gateway order/reconciliation table; downgrade refuses to discard stored gateway orders. Revision 0006 adds revocable authentication sessions and hashed refresh history. Revision 0007 adds the notification inbox and email delivery state.

Do not manually stamp legacy databases or run `downgrade base` on a database you want to keep. The baseline downgrade removes ParkShare tables and their data. SQL-only/offline migration generation is unsupported because adoption needs a live schema inspection. For a multi-instance deployment, run migrations and initial configuration once before rolling out new application instances.


## Query performance and optional API pagination

Parking search uses an indexed geographic bounding rectangle expanded by half a public location-grid cell, followed by Haversine distance to the rounded public point, weekly availability, blackout and listing-trust checks. The database excludes overlapping active, confirmed and unexpired held bookings using a correlated query and aggregates ratings once per eligible owner. The exact final ranking still uses all eligible spaces before page slicing, so paging does not change price normalization or scores. The booking endpoint applies user and guard building permissions in the SQL query and joins the associated space and vehicle in a single read.

The following endpoints accept optional `limit` (1–100) and `offset` (default 0). The response body keeps the existing shape; when paginated, read the response headers `X-Total-Count`, `X-Limit` and `X-Offset`.

| Endpoint (also available via `/api/v1`) | Page contents |
|---|---|
| `GET /api/search` | Globally ranked, matching spaces |
| `GET /api/spaces` | Eligible spaces for the requesting owner, manager or admin |
| `GET /api/bookings` | Authorized bookings |
| `GET /api/disputes` | Authorized disputes |
| `GET /api/reports/earnings` | Ledger entries (aggregated totals remain for all authorized entries) |

For example, `GET /api/v1/bookings?limit=20&offset=0` returns the first 20 visible bookings and their total count. Omit both parameters for the existing unpaginated response used by the bundled frontend. SQL list pagination limits rows before serialization. Search pagination limits the response after global ranking; a stable result across multiple pages assumes the underlying matching data has not changed.

Alembic revision 0003 adds five composite indexes for geographic candidate filtering, expiry, driver/booking ordering and rating aggregation. It does not rewrite booking data. See [database performance verification](docs/DATABASE_PERFORMANCE.md) for the measured query counts and test approach.

## Interactive map and destination search

- On **Find parking**, use a supported locality, choose a destination on the Leaflet map, or use your device location with browser permission. Press **Search** to apply changes; the radius circle and approximate parking pins update together. GPS requires a secure context (HTTPS or localhost). It is not required for the app.
- Click a parking marker to select a bay from its popup. Multiple bays in the same public grid cell share one marker. Search, filtering and checkout remain usable if the street map cannot load.
- Street tiles load automatically when Find parking opens. The browser requests the visible geographic area from OpenStreetMap; attribution is displayed, and no tile prefetch or offline cache is implemented. If the provider is unavailable, approximate markers, search and booking still work, and a retry control appears. The offline HTML preview remains self-contained and uses only its illustrative map.
- The public API accepts either the existing `area=Indiranagar` parameter or a `lat=12.9784&lon=77.6408` pair; do not combine them. Coordinates must be inside the Bengaluru pilot rectangle (latitude 12.75–13.20, longitude 77.35–77.90). Example: `GET /api/search?lat=12.9784&lon=77.6408&start=...&end=...&radius=2` (future timezone-aware dates).
- New owner/manager listings may include both private `lat` and `lon`; omitted coordinates retain the synthetic locality pin. Search returns a 0.01° grid point, not the private point, and omits building/bay/address fields. The radius filter, distance and score use the same public point to avoid exposing precise locations via repeated distance queries. This is an approximate straight-line search, not road distance. Exact pins are visible only in authorized private listing views and the booking driver's confirmed/active/completed booking response. Names and user-supplied content can still identify places; production moderation is needed.
- Use synthetic locations for demos. Device coordinates enter search query parameters (and may appear in HTTP access logs); do not enable sensitive query logging in production. The confirmed demo pin link opens OSM only on a user click; there is no address geocoder, turn-by-turn navigation or real availability guarantee.
- Local demonstration only: public street tiles are best-effort. Before a public launch, configure an appropriate supported tile service or review [OSM tile usage policy](https://operations.osmfoundation.org/policies/tiles/) including an actual project contact email and the provider's usage requirements. No OSM service availability is assumed by tests.

## Razorpay test-mode integration (optional)

ParkShare defaults to `local_demo`, so a fresh download still runs with no external payment account. To open the Razorpay-hosted checkout on Windows, stop ParkShare and run `SETUP_RAZORPAY_TEST.bat` after you obtain your own Test Mode API keys. Restart using `START_WINDOWS.bat`; never enter live keys or commit the local `.env` file. See [test-payment setup and interview notes](docs/RAZORPAY_TEST_PAYMENTS.md) for step-by-step setup. The optional mode creates Razorpay test orders server-side, verifies callback and webhook signatures, checks captured payment and paid order facts with the provider, and atomically confirms the booking group. It never accepts live keys. The offline file has only its local simulation.

Run the isolated mocked checkout browser test from repository root with `python e2e/test_gateway_browser.py` (set CHROMIUM as for the other browser tests). It uses fake credentials and intercepts the external script. All automated payment tests use a fake provider; an actual Razorpay Test Mode transaction must be verified using your own sandbox credentials before claiming an end-to-end live-provider integration.

## Gate access with signed QR passes

The driver's current confirmed/active booking shows a signed entry/exit QR alongside the existing numeric OTP. The guard, assigned manager, or owner selects the matching booking in the roster, chooses **Scan QR**, starts the camera or selects a QR image, types the actual vehicle label and presses **Check in** or **Check out**. Decoding is local with bundled jsQR; camera and file contents are never uploaded. A scan alone never changes a booking. Camera permission and a secure origin (HTTPS or localhost) are required; manual OTP entry works if the camera is unavailable.

The server signs a versioned payload bound to booking ID, current credential version, and direction. Under the existing bay lock the server verifies assignment, exact vehicle, signature/OTP, state, timing and occupancy; it rotates the version and records audit events after a successful transition. A repeated or wrong-direction QR is rejected. No database migration or external QR service is required. Old QR screenshots containing a six-digit OTP are not the new signed format; refresh the booking pass or enter the OTP manually. The self-contained offline HTML intentionally retains only manual simulated entry.

See [Gate QR workflow and interview notes](docs/QR_GATE_ACCESS.md). Run the dedicated browser test against a freshly seeded disposable demo server with `python e2e/test_qr_browser.py`; it reads real server-generated QR images and uses a generated test video as the Chromium camera input. No physical webcam is requested in automated tests.

## Build and test

```sh
cd frontend
npm ci
npm run build
cd ../backend
pytest -q
```

To run the real PostgreSQL tests, create a **disposable** database named e.g. parkshare_test, set PARKSHARE_TEST_POSTGRES_URL to its psycopg SQLAlchemy URL, then run pytest. The fixture drops that database's ParkShare tables and Alembic version table before tests; it requires a database ending in _test. The [CI workflow](.github/workflows/ci.yml) runs both database suites, builds the frontend and checks the Docker demo after recreating the app container.

Authentication browser checks: run against a fresh local demo server with `python e2e/test_auth_browser.py`. Browser suite: run seed/start against a fresh disposable demo DB, then from repository root run `python e2e/test_browser.py` (set CHROMIUM to your Chrome/Chromium executable, PARKSHARE_URL to the running server). Browser tests mutate the disposable database. Offline preview: `python preview/test_preview.py` (same CHROMIUM environment setting). Rebuild preview after frontend changes via `python preview/build_preview.py`.

## Automated background maintenance

The existing Windows launcher, Linux launcher and manual Uvicorn startup now start the maintenance worker automatically through the FastAPI lifespan. No second terminal is required. Stop the API with Ctrl+C and the worker stops and joins before its database connections are closed.

The worker immediately checks due bookings, then waits 30 seconds between cycles by default. It processes candidate bays in configurable batches, releases expired holds, marks confirmed bookings as no-shows after the booked grace period, and records a single overstay audit event when an active booking exceeds its exit grace period. An overstaying car remains ACTIVE and the bay remains occupied until verified exit. Existing checkout fee and refund logic is preserved. Request-time hold expiry also remains as a fallback.

Check `GET /api/health` for the embedded maintenance status. Administrators can view local cycle counts, recent transitions and the last success/error via `GET /api/v1/admin/maintenance` in Swagger UI. Example environment settings (copy to the project-root `.env`):

```dotenv
PARKSHARE_WORKER_ENABLED=true
PARKSHARE_WORKER_INTERVAL_SECONDS=30
PARKSHARE_WORKER_BATCH_SIZE=100
```

The interval may be 1–3600 seconds and the batch size 1–500 candidate bays. The same per-bay database lock as booking and access operations protects transitions; status changes and audit entries are committed together. Database failures are retried with bounded exponential backoff. PostgreSQL maintenance transactions use lock and statement timeouts. Shutdown interrupts the idle/retry wait and lets the current transaction finish.

For deployments with several API processes, set `PARKSHARE_WORKER_ENABLED=false` in the shared environment, initialize/migrate the database once, then run a dedicated maintenance process from `backend/`:

```sh
python -m scripts.worker
```

Stop that process with Ctrl+C (or SIGTERM on Linux). A one-cycle maintenance invocation is also available via `python -m scripts.worker --once`. When the embedded worker is disabled, the API health endpoint reports "disabled"; it does not monitor a separate worker process. Use your deployment supervisor for restart and monitoring. The worker does not send email/user notifications, schedule reports, or charge additional overstay payments. A separate notification delivery feature and production monitoring remain future work.


## College live demo

1. Driver: search Indiranagar, future date 10:00–12:00 IST, Car. Choose a result, inspect rule-based ranking, request quote, acquire hold, simulate successful payment. View booking and PDF receipt.
2. Driver: attempt a second reservation for the same bay and times (search should now exclude it). A conflicting direct request returns HTTP 409. Cancel a booking and observe sandbox refund.
3. Owner: add a space with a fictional address, synthetic permission declaration and schedule. It is submitted, not bookable.
4. Admin: review the new listing and approve, request verification, or reject. Switch back to driver, search its eligible window.
5. Guard: use the seeded confirmed booking on the initial fresh demo, which starts two minutes before seeding. Obtain the entry QR or OTP from Driver → Bookings, switch to Guard → Gate roster, scan the signed QR or enter OTP and the actual vehicle label, then check in; switch back for the fresh exit credential. The entry window is real, so use the example promptly (15 minutes). A future booking rejects early entry.
6. Owner: earnings report and ledger PDF; dispute/review after completed booking. Admin can resolve a dispute and inspect audit trail.
7. Manager: 50 synthetic commercial bays in Tech Square. Search Whitefield from 20:00 to 07:00 next day, reserve and quote multiple consecutive nights. Manager can add individual bays or a batch.
8. Open the latest successful GitHub Actions run and explain what the tests cover. The historical test report documents an earlier release.

## Project files

```
backend/app/models/       ORM account and marketplace models
backend/app/services/     Trust, scheduling, pricing, ranking helpers
backend/app/routers/      API authorization and workflow operations
backend/migrations/       Alembic revision chain and legacy PostgreSQL SQL
backend/scripts/          Seed, maintenance and admin bootstrap
backend/tests/            Foundation, marketplace and migration pytest cases
frontend/src/             React user interface
frontend/dist/            Prebuilt production-format local UI
e2e/                     Chromium browser test
preview/                 Standalone offline interactive preview + its test
docs/                    Test report, architecture and limitations
```

See docs/IMPLEMENTATION_STATUS.md for what remains. In particular, the pilot uses a local payment adapter or optional Razorpay test checkout, synthetic declarations, approximate interactive map pins, and QR/OTP gate verification. There is no production deployment authorization. Do not use real private documents, payments, or property data in this prototype.
