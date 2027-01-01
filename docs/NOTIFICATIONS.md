# Booking notifications

## Local demo

Start the application and sign in as Driver. Open Find parking, reserve a space and complete a simulated payment. Open the bell next to the theme button. The confirmation includes the booking reference, listing and scheduled times in IST. Mark it read, then switch to the space owner to see a separate reservation alert. For a local simulated capture, cancel the booking and inspect the refund label and amount in both inboxes.

The full application stores inbox records in SQLite or PostgreSQL. The standalone HTML preview omits the inbox. Older bookings are eligible for upcoming reminders, but the migration does not fabricate historical confirmations.

## Events and timing

- A successful local payment or verified Razorpay test capture creates one confirmation per occurrence for the driver and one reservation notice for the owner or building manager. Payment retries reuse the existing outcome. A failed local payment or release of an unpaid hold only informs the driver.
- Cancelling a captured local reservation informs both parties of the simulated full or partial refund. A Razorpay test payment requiring review, a verified full test refund on an unfulfilled order, and a provider refund requiring manual reconciliation have distinct driver alerts. Existing payment and refund rules still apply.
- The maintenance worker checks confirmed bookings within 30 minutes of arrival. After the start, it checks confirmed and active bookings within 15 minutes of the scheduled end. It skips no-shows, cancellations and completed stays. Timing follows worker cycles (30 seconds by default). A worker that is offline for an entire window misses that reminder.
- Booking changes and inbox rows commit together. The bay lock, repeated status checks and unique booking, event and recipient constraint protect against duplicate reminders. No access codes, QR contents, payment credentials or private entry directions are included.

## Inbox API

All routes require an authenticated account. The service derives the recipient from the session and limits access to that account, including for admins. Both /api and /api/v1 are supported.

| Method and route | Result |
| --- | --- |
| GET /notifications | Latest 20 messages, unread count and next cursor. Optional limit from 1 to 50 and before ID. |
| GET /notifications/unread | Account unread count |
| POST /notifications/{id}/read | Mark one message read. Unknown and foreign IDs return 404. |
| POST /notifications/read-all | Mark all messages for this account read, including older pages |

The bell checks on navigation, booking actions, tab visibility and every 30 seconds while visible. Use Refresh for new messages on an already open inbox.

## Optional email delivery

SMTP is disabled by default. Inbox notifications work without credentials. For private testing, use a STARTTLS-capable SMTP sandbox and test addresses you control. In the project root .env, set PARKSHARE_SMTP_ENABLED=true, SMTP_HOST, SMTP_PORT (default 587), SMTP_SENDER and SMTP_ALLOWED_RECIPIENTS (comma-separated exact account addresses). Supply SMTP_USERNAME and SMTP_PASSWORD together if the server requires authentication. Keep .env private. Use the same settings for the API and any standalone worker and restart both. Demo addresses are synthetic. The application does not verify mailbox ownership, so restrict delivery to controlled test accounts.

With email enabled, each inbox row doubles as a durable outbox entry. A separate worker thread polls every ten seconds, claims up to 25 due rows per cycle individually, and uses certificate-verified STARTTLS before optional login. The sender skips recipients outside the allowlist, inactive accounts and stale reminders. Events created with delivery disabled remain inbox-only. Email failures never reverse bookings. The retry schedule is one, two and four minutes after failed attempts, with four attempts maximum. A five-minute claim lease allows recovery after a crash. SMTP acceptance followed by a crash before the final database update can cause duplicate delivery. The Message-ID is stable across retries.

The embedded worker starts by default. With PARKSHARE_WORKER_ENABLED=false, run `python -m scripts.worker` from backend to process reminders and mail. The --once option runs one maintenance cycle and one mail batch. Alembic revision 0007 adds notifications and refuses downgrade when the inbox contains data. Back up an existing database before upgrading.

## Tests

From backend, run `python -m pytest -q tests/test_notifications.py tests/test_payments.py tests/test_maintenance.py tests/test_migrations.py`. SMTP and provider calls are simulated. The Chromium workflow in e2e/test_browser.py exercises driver and owner inboxes, mobile layout, and read state.
