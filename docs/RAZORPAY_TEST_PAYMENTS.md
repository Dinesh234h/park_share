# ParkShare — Razorpay test checkout

## Run the default interview demo (no external account)

Keep `PARKSHARE_PAYMENT_MODE=local_demo` (the default), run START_WINDOWS.bat, log in as the demo driver, and search/reserve/quote/hold. Simulate successful or failed payment. Local cancellation/refund behavior is unchanged. The standalone HTML also uses only the browser simulation.

## Optional: connect a Razorpay Test Mode account

1. Create or sign in to your own Razorpay dashboard at https://dashboard.razorpay.com/. Select **Test Mode**, not Live Mode. Generate test API credentials (key ID starts with `rzp_test_`).
2. **Windows shortcut:** First run `START_WINDOWS.bat` once to install the dependencies, then stop the server using Ctrl+C. Double-click `SETUP_RAZORPAY_TEST.bat`. Paste the test key ID and then the test key secret at the hidden prompt. Press Enter after each. The script preserves unrelated local settings, generates a separate webhook secret if needed and rejects live keys. It writes only to the Git-ignored local `.env` file. Avoid storing credentials in a cloud-synced Desktop/OneDrive folder; use a local project folder outside cloud sync.

   **Manual alternative:** In the project root, copy `.env.example` to `.env` if it does not already exist. Edit the existing file without replacing unrelated settings. Set:

   ```dotenv
   PARKSHARE_PAYMENT_MODE=razorpay_test
   RAZORPAY_KEY_ID=rzp_test_YOUR_TEST_KEY_ID
   RAZORPAY_KEY_SECRET=YOUR_TEST_KEY_SECRET
   RAZORPAY_WEBHOOK_SECRET=YOUR_SEPARATE_RANDOM_WEBHOOK_SECRET
   ```

   If configuring manually, generate the webhook secret locally (for example, `python -c "import secrets; print(secrets.token_urlsafe(32))"`). Do not share these values in chat, paste them into frontend source, or commit `.env`. The key ID alone is returned to Checkout. The server refuses live key IDs and refuses use of Razorpay test mode in a production environment. Test-mode credentials are required even if you only use callback verification.

3. The setup shortcut validates the configuration format, not the provider account. Check that Test Mode payment capture is configured to capture successful payments. Stop and restart ParkShare using START_WINDOWS.bat or the existing Python launch procedure. Migration 0005 creates `gateway_orders` automatically without rewriting existing booking or ledger rows.
4. Sign in as a driver, find a future parking slot and select **Reserve → Calculate server quote → Acquire hold & continue → Pay with Razorpay (test)**. The server calculates the total in integer paise and creates one non-partial INR order for the full hold group. Use only [Razorpay's test payment details](https://razorpay.com/docs/payments/payment-gateway/test-mode/) (no real card or UPI details). Close or simulate failure to test recovery; an open hold remains until cancelled or expired. Verify the booking shows CAPTURED/CONFIRMED and the access pass appears only after provider capture.
5. Check the Razorpay Test Mode dashboard to confirm the order and payment IDs, exact amount and captured state. In ParkShare, **Bookings → Check payment status** recovers a lost browser callback by querying the stored order and payment. Admin **Audit trail → Razorpay test orders** lists recent orders, Review exceptions, and Reconcile actions.
6. To return to local simulation, change only `PARKSHARE_PAYMENT_MODE=local_demo` in the local `.env` and restart. Existing provider orders stay recorded; never switch a provider hold to simulated payment.
7. For a webhook demonstration, run the test app at an approved publicly reachable HTTPS test URL (not localhost; avoid exposing unrelated demo/admin endpoints). In Razorpay's Test Mode webhook settings configure `https://YOUR-TEST-HOST/api/payments/webhook` with the same separate webhook secret. Subscribe to `payment.captured`. Callback and poll recovery work without a webhook. Do not deploy the insecure demo publicly merely to test webhooks; use the mocked integration test until a hardened test environment exists.

Official integration reference: [Standard Checkout integration](https://razorpay.com/docs/payments/payment-gateway/web-integration/standard/integration-steps), [webhook validation](https://razorpay.com/docs/webhooks/validate-test).

## API and transaction boundary

| Endpoint | Purpose |
|---|---|
| GET /api/payments/config | Public mode (no credentials) |
| POST /api/bookings/{id}/payment/order | Driver-only checkout order |
| POST /api/bookings/{id}/payment/verify | Driver-only signed Checkout proof |
| POST /api/bookings/{id}/payment/reconcile | Driver or admin queries authenticated provider status |
| POST /api/payments/webhook | Signed raw Razorpay event and provider status check |
| GET /api/admin/payments | Admin-only latest 100 gateway records |

Also available under /api/v1. No PAN, card details, UPI identifiers or secrets are stored by ParkShare; hosted Checkout handles test payment entry. The REST adapter uses HTTPS and Basic Auth with server credentials. Checkout is loaded on demand; no network is required in local or offline demo mode.

The intent is committed before calling the external Orders API. Replay of order creation reuses an OPEN order, and concurrent callers cannot create another order for the same group. A timeout or process crash after intent creation is ambiguous: CREATE_UNCERTAIN or CREATING is intentionally not automatically retried. Inspect the test dashboard by receipt (group ID); let the untouched hold expire or cancel it and search again. Do not reuse a hold with unresolved order state.

Checkout callback HMAC-SHA256 uses the **stored** order ID and received payment ID, then server-side Razorpay API reads must match expected amount, currency, receipt, order ID and captured/paid state. Webhooks verify the raw bytes with a separate secret and use the same provider-check path. A signed event is not treated as proof of fulfilment by itself. API reads happen outside the bay lock; booking eligibility is checked again under the bay lock, and confirmation, capture ledger entries, audit and gateway status commit together. Payment ID uniqueness and the booking ledger uniqueness constraint protect repeated callbacks and webhook races. Authorized-only, failed or mismatched payments do not confirm anything.

## Exceptions and scope

- **Expired/cancelled holds, invalid listings, refunded or partially refunded payment:** never revive an expired hold or confirm a new booking. The verified capture is recorded for review instead, with no fulfilment ledger entry/OTP. Inspect the corresponding test payment in the Razorpay dashboard. If appropriate refund the full unfulfilled test payment there and use Reconcile; REFUNDED_UNFULFILLED records the verified full refund. No automatic refund API call is made.
- **Already fulfilled gateway payment:** the existing local demo cancel/refund route deliberately rejects captured gateway cancellations so it cannot pretend funds were refunded. Report a dispute for admin review. Out-of-band provider refunds appear as a review reason; automated cancellation/refund and per-booking ledger reversals for gateway-confirmed groups are **not implemented**. Test dashboard refunds for already fulfilled groups must be manually reconciled; do not use this prototype with money.
- No real settlement, live keys, payout, automatic refund, card handling, provider SLA, durable general-purpose webhook event inbox or background provider polling. Payment state reconciliation is on-demand; signed captured events and replays are idempotent for booking fulfilment, not a generic webhook-event store. Configure production-grade observability, retries, access/security, privacy and refund workflows before any live launch.
- Do not downgrade past 0005 with gateway records; migration refuses to drop them. Back up the database before migration in real deployments.

## What to explain in interviews

Server-generated paise amounts and durable order IDs; HMAC verification vs provider capture validation; transactional ledger and bay locks; idempotency and reconciliation after callback timeout; late-capture exception handling. Distinguish **mock-tested test-mode integration** from an actual Razorpay sandbox transaction and a production payment system.
