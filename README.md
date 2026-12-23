# ParkShare — interactive Bengaluru pilot prototype

ParkShare connects fictional parking hosts with drivers. This is an engineering mini-project implementation, **not a public marketplace, production-hardened deployment, or real payment system**.

## Quick start (Windows 10/11)

1. Extract the ZIP to a normal folder.
2. To explore without setup, open `preview/ParkShare_Interactive_Preview.html` using Chrome or Edge. It uses the browser-only adapter and synthetic local state, not the backend.
3. For the actual application, install Python 3.12, then double-click `START_WINDOWS.bat`. The first run installs Python packages, creates the local database, seeds synthetic data and opens http://127.0.0.1:8000. Allow a few seconds for the server to start, then refresh.
4. Click one of the five demo role buttons. Sign-in credentials are below. Switch roles from the sidebar.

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

## Optional PostgreSQL development setup (not executed in delivery environment)

Start Docker Desktop and run `docker compose up -d postgres`. Copy .env.example to .env, set:
```
DATABASE_URL=postgresql+psycopg://parkshare:local_demo_only@127.0.0.1:5432/parkshare
```
Then follow manual startup. Development schema bootstraps SQLAlchemy tables and applies backend/migrations/001_postgres_reservations.sql (requires btree_gist privilege). This is a preliminary PostgreSQL design, **not verified as production safe**. For real deployment you must implement an ordered versioned migration lifecycle, backups, restore and concurrency/regression testing. Never point a test fixture at a real database.

## Build and test

```sh
cd frontend
npm ci
npm run build
cd ../backend
pytest -q
```

To run the real PostgreSQL tests, create a **disposable** database named e.g. parkshare_test, set PARKSHARE_TEST_POSTGRES_URL to its psycopg SQLAlchemy URL, then run pytest. The fixture drops that database's ParkShare tables before tests; it requires a database ending in _test. The supplied CI definition invokes both database suites, but CI was not run here.

Browser suite: run seed/start against a fresh disposable demo DB, then from repository root run `python e2e/test_browser.py` (set CHROMIUM to your Chrome/Chromium executable, PARKSHARE_URL to the running server). Browser tests mutate the disposable database. Offline preview: `python preview/test_preview.py` (same CHROMIUM environment setting). Rebuild preview after frontend changes via `python preview/build_preview.py`.

Maintenance worker (optional second local terminal with backend as cwd): `python -m scripts.worker`. Releases expired holds and marks overdue confirmed bookings as no-show. Request-time hold expiry also runs on booking operations. The worker is not started by default.

## College live demo

1. Driver: search Indiranagar, future date 10:00–12:00 IST, Car. Choose a result, inspect rule-based ranking, request quote, acquire hold, simulate successful payment. View booking and PDF receipt.
2. Driver: attempt a second reservation for the same bay and times (search should now exclude it). A conflicting direct request returns HTTP 409. Cancel a booking and observe sandbox refund.
3. Owner: add a space with a fictional address, synthetic permission declaration and schedule. It is submitted, not bookable.
4. Admin: review the new listing and approve, request verification, or reject. Switch back to driver, search its eligible window.
5. Guard: use the seeded confirmed booking on the initial fresh demo, which starts two minutes before seeding. Obtain the entry OTP from Driver → Bookings, switch to Guard → Gate roster, enter OTP and vehicle label; switch back for the exit OTP. The entry window is real, so use the example promptly (15 minutes). A future booking rejects early entry.
6. Owner: earnings report and ledger PDF; dispute/review after completed booking. Admin can resolve a dispute and inspect audit trail.
7. Manager: 50 synthetic commercial bays in Tech Square. Search Whitefield from 20:00 to 07:00 next day, reserve and quote multiple consecutive nights. Manager can add individual bays or a batch.
8. Show test results from docs/TEST_REPORT.md and describe limitations.

## Project files

```
backend/app/models/       ORM account and marketplace models
backend/app/services/     Trust, scheduling, pricing, ranking helpers
backend/app/routers/      API authorization and workflow operations
backend/migrations/       Development PostgreSQL constraint SQL
backend/scripts/          Seed, maintenance and admin bootstrap
backend/tests/            Foundation + marketplace pytest cases
frontend/src/             React user interface
frontend/dist/            Prebuilt production-format local UI
e2e/                     Chromium browser test
preview/                 Standalone offline interactive preview + its test
docs/                    Test report, architecture and limitations
```

See docs/IMPLEMENTATION_STATUS.md for what remains. In particular, the pilot uses a local payment adapter, synthetic declarations, a schematic area diagram, and manual code entry. There is no production deployment authorization. Do not use real private documents, payments, or property data in this prototype.
