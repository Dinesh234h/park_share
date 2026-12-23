# ParkShare verification report

Executed on Dec 23, 2026 in the supplied Linux sandbox. Exact package versions in backend/requirements.txt and frontend/package-lock.json.

## Final results

| Check | Result |
|---|---|
| pytest foundation and marketplace, temporary SQLite files | **43 passed, 1 skipped**, 2 deprecation warnings |
| PostgreSQL exclusion constraint test | **Skipped**: real PostgreSQL unavailable |
| Frontend Vite production-format bundle | **Passed** |
| Real FastAPI + React Chromium browser smoke | **Passed** |
| Offline single-file interactive preview Chromium smoke | **Passed** |
| 360 px responsive layout, checked document scroll width | **Passed** in browser smoke |
| PDF | **Passed**: server receipt / statement bytes begin with %PDF, browser receipt download succeeded |

An earlier test run found outdated price-bound regression expectation after correcting the prompt defaults. Fixed expectation to assert the actual configured bound. Earlier browser run found horizontal overflow at 360 px; fixed CSS and reran successfully. Offline smoke initially had an ambiguous locator during navigation; corrected the test to wait for the target heading and reran. Two dependency deprecation warnings remain (pytest/Starlette test client).

## What was exercised

- Registration/login/password hashing, unique normalized email, privileged role escalation rejection, account suspension and admin-only settings.
- Half-up paise arithmetic, 15% split, 90-minute rounding; independent residential and commercial scenario values; Haversine known pair; interval boundary and overnight schedule; trust outcomes.
- Search privacy/ranking, permission review, pause, booking hold and sequential/parallel same-bay rejection on SQLite, expiry and late demo payment rejection, payment failure release, idempotent capture, cancellation refund ledger balance.
- Group all-or-nothing conflict; bulk duplicate rollback; blackout conflicts; revocation prevents capture; guard valid entry and exit, invalid/replayed OTP, no guard financial or admin access, review eligibility; no-show maintenance, disputes and ledger PDF.
- Browser: driver search, quote, hold, payment capture, pass, receipt download; owner submission; admin approval; manager seed inventory of 50; guard roster; 360px desktop/browser navigation.
- Offline preview: synthetic role login, discovery, quote, hold, simulated payment, access pass, owner switch, 360px layout.

## Unverified / not performed

Real PostgreSQL server, migrations from empty PostgreSQL, PostgreSQL concurrent races and direct exclusion exercise (included runnable opt-in tests), external payment sandbox/webhook verification, real camera scanning, map tiles/geocoding provider, full accessibility audit, dependency vulnerability scanning, penetration testing, Windows launcher execution, full FR1–FR8 exhaustive matrix. Browser script is a smoke test, not exhaustive coverage of every UI branch. All monetary transactions are simulated. Do not present this as production-ready or that all requested tests passed.
