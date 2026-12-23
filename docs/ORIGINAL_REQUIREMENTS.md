# ParkShare — A-to-Z master development prompt

Copy this entire document into a coding agent (Gemini, Claude Code, Codex, Cursor, or another agent that can create and run a repository). Attach the original ParkShare synopsis alongside it if possible. Execute it in one existing project workspace, not as a series of unrelated code snippets.

---

## 1. Your role, objective and working agreement

Act as a senior full-stack architect, UX designer, backend engineer, database engineer, QA engineer, and DevOps engineer. Build **ParkShare: Idle Parking Space Sharing and Rental Platform for Indian Cities** as a working, semester-feasible, deployment-ready web application prototype.

The project originates from a mini-project synopsis, not an already implemented application. The pilot is Bengaluru, India. The application connects people who have idle residential or commercial parking spaces with drivers who need parking for specific times. The platform earns a configurable commission from successful rentals. It must be suitable for a convincing live college demo, but do not claim that the demo is a real-money, legally certified, or publicly operating marketplace.

The application must implement the complete workflow:

Owner/building manager lists space → submits identity and building permission → administrator verifies → approved space becomes searchable → driver selects date/time and vehicle → backend verifies availability and calculates a quote → temporary hold → sandbox payment → confirmed booking → QR/OTP gate check-in → active booking → secure check-out → earnings, utilisation, reviews and dispute resolution.

**Non-negotiable implementation instructions**
- Build a real full-stack application, not just a visually attractive frontend, a clickable mockup, an architecture explanation, or a single static HTML file.
- Use persistent backend storage, real APIs, validation, authentication, permissions, migrations, seed data and tests. No business-critical decisions may depend on client-side state alone.
- Review the workspace first. If a working application exists, inspect and preserve compatible functionality; do not overwrite unrelated files or credentials. Otherwise initialize the repository.
- Implement in the milestones in section 25. At the end of each milestone, run relevant tests, fix failures, update the progress checklist and proceed. Do not stop after creating a plan or initial UI.
- Make all normal buttons, menus, filters, forms, charts, dialogs, exports and workflow actions functional; don't leave placeholders presented as finished features.
- Never invent successful test execution, verified KYC, real payment, actual bookings or measured outcomes. Clearly distinguish seed records, local demonstrations and live gateway test transactions.
- Treat the formulas, requirements and evaluation cases below as the source of truth. If a requirement is technically ambiguous, implement the stated default, document the decision, and prevent silent rule changes.
- Keep the app maintainable by a third-year engineering student. Prefer a modular monolith, clear naming and documented business functions over unnecessary microservices, blockchain, or machine learning.
- For current provider integration, setup instructions and dependencies, verify official documentation and use compatible supported versions. Do not invent API methods or credentials.

## 2. Scope and recommended technology

Use a simple, coherent stack, selected from the technologies permitted by the synopsis:

| Layer | Choice |
|---|---|
| Frontend | React + TypeScript + Vite, React Router |
| UI | Tailwind CSS or a well-organised CSS design system; accessible component primitives, Lucide icons |
| Forms and server state | React Hook Form with validated schemas; TanStack Query or a consistent typed API client |
| Backend | Python FastAPI, Pydantic, SQLAlchemy 2.x |
| Database | PostgreSQL as the authoritative development/integration/deployment database |
| Migrations | Alembic |
| Maps | Leaflet + OpenStreetMap-compatible tiles, attribution and terms respected; configurable geocoder provider |
| Charts | Chart.js with accessible data summaries |
| Payment | Razorpay test mode (or a documented equivalent gateway sandbox) through a backend adapter; separate explicit local demo adapter |
| Access | Python QR-code generator, guarded web camera scanning plus manual OTP fallback |
| PDF | ReportLab for downloadable earnings statements and receipts |
| Tests | pytest and PostgreSQL integration tests; Vitest/React Testing Library; Playwright end-to-end tests |
| Infrastructure | Git, Docker Compose for local PostgreSQL and optionally all services; environment-based configuration; HTTPS deployment |

Do not substitute SQLite for the PostgreSQL concurrency tests. If SQLite is offered for a limited standalone demo, explicitly describe its limitations and never represent it as proof of production booking correctness.

Use INR (₹), integer paise for stored money, and Asia/Kolkata for all displayed times and recurring schedules. Store actual timestamps as timezone-aware UTC. Use ISO date/time values at API boundaries and clearly label displayed times as IST.

In scope: individual listings, building bulk listings, verification, search, ranking, scheduling, single and monthly night-rental occurrence bookings, sandbox payment, gate access, cancellation, no-show, overstay, ratings, disputes, dashboards, PDF exports.

Out of scope unless explicitly requested later: actual identity-provider checks, live UPI collection or bank payouts, automated tax determination, automatic smart-gate hardware, ANPR, AI-based dynamic pricing, guaranteed traffic predictions, automatic subscription charging, commercial multi-city rollout. Make these extension points, not fake integrations.

## 3. Product roles and permission model

A user may have driver privileges and owner privileges on one account. An approved organisation membership grants building manager or gate guard access only to that organisation/building. Elevated roles are never selectable through unrestricted public signup.

| Role | Allowed functions |
|---|---|
| Visitor | Landing page, how it works, public approved listings with approximate location, register/sign in |
| Driver | Search, manage own vehicles, quotes, bookings, sandbox checkout, own receipts and access credentials, cancellation, reviews and disputes |
| Individual owner | Manage own parking assets, recurring schedules, blackouts, verification documents, booking roster, authorised entry/exit, earnings reports |
| Building manager | Manage assigned buildings, floors, individual bays, common permission and access rules, bulk import, schedules, guards, booking operations and building earnings |
| Gate guard | View minimum necessary booking details for assigned building, validate QR/OTP, check in/out, raise incident; no payout, identity files or platform settings |
| Administrator | Permission review, account/listing moderation, disputes, payment and ledger reconciliation, configurable business rules, anonymised analytics, audit review |

Use server-side role and object-level authorization on every protected endpoint: verify actor, organisation membership, assigned building and resource ownership. Public signup cannot create a guard, manager, or administrator with privileged access; authorized onboarding or invitation is required. Owners and managers cannot self-approve verification.

## 4. Pages and navigation

Create a consistent responsive navigation system. Drivers and visitors use a public discovery interface; operators use scoped dashboards.

### Public
- Landing: search destination, arrival and departure, vehicle type; explain how ParkShare works, trust and pricing, list-your-space CTA.
- Discover: list and map results with filters, sorting, availability status, accessible card view.
- Listing details: photos, approximate area, vehicle dimensions, features, verified trust status, schedule, price, review summary, access description, quote CTA.
- Sign in, register, optional password reset with verified delivery or a clearly marked development-only recovery path.
- About, support, FAQ, privacy and terms placeholders explicitly marked for legal review before launch.

### Driver
- Dashboard, search, booking detail and history (upcoming/active/completed/cancelled).
- Checkout with itemized amounts, cancellation rules, payment status and accessible loading/error states.
- My vehicles, QR/OTP access pass after confirmation, authorised arrival instructions, receipt download, review and dispute forms.
- Profile, settings, notification history and account data requests.

### Owner
- Overview (upcoming arrivals, income, available spaces, pending approvals, utilisation).
- My spaces: create/edit/pause/submit; listing wizard and review status.
- Availability: weekly calendar, personal-use blocks, one-off closures, future confirmed bookings.
- Booking roster, access controls for owned spaces, earnings, PDF exports, disputes.
- Profile and identity verification.

### Building manager
- Multi-building overview and selector; floor/bay inventory; common availability and building-level access permission.
- Bulk create via form or CSV, preview and per-row validation, schedule template, individual bay overrides, building calendar.
- Bookings and gate roster, guards/invitations, utilisation by floor/time/date, earnings exports.
- Permission files, incidents and disputes.

### Guard
- Clear mobile-first screen with assigned building, current arrivals/departures and search by authorised booking reference.
- Scan or enter entry/exit OTP, masked vehicle details until permitted, explicit success/error, event time and incident form.

### Admin
- Overview: users, listings, approved/under-review counts, bookings, captured sandbox transactions, refunds, commission and utilisation.
- Identity and document review queue, listing decisions and re-review history.
- Accounts, buildings, listings, bookings, disputes, moderation, sandbox payment reconciliation, settings and audit log.
- Global configuration editor with version history; all changes audited.

## 5. UI and accessibility requirements

Create a distinct, polished ParkShare identity: clean light surfaces, strong dark slate typography, teal/emerald action accents, restrained map markers, consistent spacing, legible prices and booking status badges. Use an accessible white-based layout for the public marketplace and a clearly structured operator console. Use original branding, not an imitation of an existing parking app.

- Desktop split map/list search; mobile stacked view or map/list toggle.
- Use responsive layouts from 360 px upward and avoid horizontal overflow.
- Use helpful real-world imagery where suitable; use licensed or original images and mark demo listing photos as examples. No misleading photos associated with real private properties.
- Booking cards show time range, distance (straight-line estimate), hourly price, estimated total, vehicle type, and permission status.
- Calendar differentiates listed availability, unavailable, personal-use, held and booked intervals; text legends as well as colours.
- Include empty, loading, validation, error, retry, disabled and success states. Avoid dummy counts, decorative filler, fake activity and hidden controls.
- Use keyboard-friendly inputs, visible focus, proper headings, semantic labels, accessible dialogs and sufficient contrast. Do not require camera or location permission to use core flows.
- Dashboard charts must be derived from the actual database and selectable date range; include text/table summaries.
- Never expose exact private building addresses, private pin coordinates or vehicle plate numbers to anonymous users. Do not include sensitive information in screenshots or public seed data.

## 6. Authentication, onboarding and profiles

Implement registration, login, logout, refresh/session expiry, password change, profile editing and admin suspension.

- Normalize email, validate input and enforce unique email with database constraints.
- Use Argon2id or another appropriately configured modern password hash, not encryption or plaintext.
- Prefer same-origin frontend/backend with secure HttpOnly, SameSite cookies, CSRF protection where needed, server-side session invalidation, and HTTPS in deployment. Alternatively implement carefully secured short-lived access and rotating refresh tokens; do not store long-lived credentials in localStorage.
- Restrict staff onboarding through invitations/provisioning and audit assignments. Rate-limit login, reset, verification and access-code routes.
- Driver profile: display name, contact details, consent, saved vehicles.
- Vehicle: normalized registration number, category (two-wheeler, hatchback/sedan, SUV/large vehicle), optional dimensions/description; validate a configurable reasonable format rather than excluding valid nonstandard registrations.
- Owners/managers submit minimum identity and permission evidence. For prototype use synthetic documents and manual review; no Aadhaar-number harvesting or claims of official KYC.
- Include email/notification adapter; a local inbox in development is acceptable if plainly labelled.

## 7. Relational data model

Implement normalized PostgreSQL tables with UUID identifiers, appropriate foreign keys, NOT NULL and CHECK constraints, unique indexes, timestamps, soft archival where historical records matter, and audited sensitive transitions. Model organisation and personal ownership explicitly. Keep historical bookings and financial records immutable where required.

Minimum entities (names may vary if equivalent):
- users, user_roles, sessions, user_preferences, consent_events
- organisations, organisation_members, buildings, building_guard_assignments
- vehicles
- parking_spaces: owner/organisation, building/floor/bay, vehicle compatibility, capacity of ONE bay, features, private coordinates/address plus separate coarse public representation, photos, status, access method
- availability_rules: space, weekday, local start/end time, crosses_midnight flag, rate_paise_per_hour, effective dates, active flag, schedule version
- schedule_exceptions: actual start/end, closures, owner-use blocks and optional exceptional open windows; priority documented
- verification_cases, verification_documents, verification_decisions: identity/building permission/access reviews, status, expiry, reason codes, audit metadata, restricted file storage keys
- quotes: space, vehicle, actual start/end, price breakdown snapshot, configuration version, expiration, user
- bookings: driver, physical space, vehicle snapshot or reference, start/end, status, quote snapshot, hold expiry, parent booking/group if applicable, entry/exit timestamps, cancellation/no-show data, timestamps
- booking_groups: recurring night booking request and aggregate status, each occurrence stored separately
- reservation_intervals or equivalent DB-enforced exclusive interval representation for holds and confirmed occupancy
- payments: gateway adapter/order/reference, server-calculated amount, status, currency, idempotency keys, provider events
- refund_requests, refunds, ledger_entries, payout_records: immutable posting/reversal entries, booking reference, currency, settlement status
- access_credentials and access_events: scoped hashed credentials, purpose entry/exit, expiry/use timestamps, verifier, results; avoid storing raw tokens in logs
- reviews: one eligible rating per completed booking, moderation state
- disputes: parties, booking, reason, messages, evidence, resolution, status
- notifications, audit_logs, platform_config_versions.

Include indexes on space, booking time, user/organisation, status, permission expiry and payment references. Add a privacy-safe spatial prefilter if needed; exact Haversine is the final distance calculation. Define safe deletion/retention and operate on existing relationships without orphaning records.

Provide a Mermaid ER diagram, schema migrations and a data dictionary. Do not rely on default ORM table creation for deployment.

## 8. Listing wizard and trust engine

Wizard steps: ownership/building → physical bay and address/pin → features and supported vehicle → access method/guard rules → weekly schedule and personal-use → pricing → identity/building permission upload and declaration → review and submit.

Record identity, permission, and access status as separate fields, not one self-selected boolean. Each permission decision may include a reason, reviewer, expiry and resubmission notes. Building-level verified permission can cover its authorised bays; an individual owner cannot inherit unrelated approval.

Implement the synopsis decision rules in a deterministic backend service:

1. **REJECT:** refused building/society permission, invalid/fraudulent documents or other fraud flag.
2. **VERIFY_FIRST:** identity pending/unverified, permission absent/unclear/pending/expired, or evidence otherwise requiring review.
3. **MODIFY_LISTING:** evidence verified but no guaranteed permitted access method, or offered schedule conflicts with owner-declared use.
4. **GO_LIVE:** valid identity verification, valid building permission/NOC, valid defined access method and no unresolved owner-use overlap, subject to administrator approval and enabled status.

Statuses: DRAFT, SUBMITTED, VERIFY_FIRST, MODIFY_LISTING, REJECTED, LIVE, PAUSED, ARCHIVED. A rejected case must have a reason and cannot be made live except through a permitted new review. Any fraud/refusal takes precedence. A listing is bookable only while LIVE and all current trust conditions remain valid. Changing private location, relevant access, ownership or permission may require re-review; suspend affected new sales until resolved.

- Keep a listing review audit trail. Owners see actionable remediation, but do not manipulate review status.
- Validate uploads: limited allowed file types/size, safe generated filenames, inspect file content and restrict downloads to authorised reviewers/owners; private storage; malware scanning integration before real deployment.
- Never publish ID or permission scans.
- Expired/revoked permissions or suspensions stop new holds and confirmations. Existing bookings require explicit operational review, notification and refund/cancellation handling; do not silently delete them.
- Define the distinction between platform document review and legal permission: an admin workflow is not government certification or a legal safety guarantee.

## 9. Availability and scheduling engine — core project algorithm

Represent recurring schedules independently of actual bookings. Each rule contains day of week, local start, local end and hourly price. Support weekdays, weekends, individual weekdays and overnight openings (e.g. 20:00 Monday to 07:00 Tuesday). The start day determines which overnight occurrence applies.

- Weekly schedules use Asia/Kolkata; expand date occurrences into UTC instants over a configurable booking horizon (pilot default 90 days).
- Use half-open intervals [start, end). Reject start >= end, past start, invalid horizon or incompatible vehicle, and optionally enforce configurable minimum duration (pilot default 30 minutes) and maximum duration.
- In this version, one occurrence must lie entirely inside a single eligible offered window at one rate. Do not silently bridge gaps or rate changes. A manager may create an explicit longer single-rate window where appropriate.
- Exceptions/blackouts and owner personal-use blocks override availability; reject overlaps and conflicting rule definitions.
- Availability changes must never invalidate future confirmed bookings silently. Refuse a conflicting change or provide an explicit, audited cancellation/relocation workflow with notification.
- Booking overlap formula from synopsis: conflict = (s < e2) AND (s2 < e). Adjacent bookings are permitted, e.g. 10:00–11:00 and 11:00–12:00.
- Unexpired holds, confirmed bookings, and active booked intervals block conflicting reservations. Expired holds release safely. Cancelled/released/no-show reservations cease to block when policy permits. An active vehicle that has overstayed may create an operational issue even after its scheduled interval; surface alerts and a reassignment/refund workflow instead of falsely guaranteeing physical access.

### Strict concurrency requirements
Enforce no overlapping accepted booking or hold for the same physical space at database level, not by a client check or a read-then-write race.
- Use PostgreSQL timestamp range exclusion constraints (for example, a reservation table with space equality and tstzrange overlap using the needed extension), or an equally strong transaction design with per-space locks and serialized overlap validation covering all write paths. Prefer an exclusion constraint as a backstop.
- Atomically expire stale holds, re-check listing and schedule, and insert exclusive reservation in one transaction. Lock appropriate configuration/listing state or perform transactionally consistent checks. Retry bounded serialization conflicts safely.
- Return HTTP 409 with an actionable conflict message; do not charge if no hold was acquired.
- Create a short hold (pilot default 10 minutes), with database expiry and background cleanup plus request-time cleanup. Release on confirmed failure, cancellation, expiry or no-show according to policy.
- Confirmation must match the exact active hold, amount, user, vehicle and provider order. Duplicate webhook or double-click must not create duplicate booking/charge/ledger records.
- If payment arrives after the hold expires, never displace a new reservation. Record the late payment, reconcile and trigger a sandbox refund workflow.
- A booking group involving different nights must either acquire all requested intervals atomically or return conflicts without partial silent reservations; use deterministic lock ordering.

Add a diagram, implementation comments, and actual parallel PostgreSQL tests proving that overlapping requests cannot both succeed.

## 10. Discovery, maps and explainable matching

Driver inputs destination (typed locality, search geocoder, or manually dropped pin), arrival/departure, compatible vehicle and radius (default 1 km, configurable). Geolocation is optional with browser permission; support manual location.

- For development, include a local fictional pilot dataset and locality search so the app remains useful without external geocoding.
- Query only currently bookable, approved spaces with compatible vehicle, valid permission and full availability. Pre-filter approximate geography before Haversine.
- Use internal private coordinates for server calculations; public API returns coarse pin/area and rounded distance, not exact private coordinates.
- Use Earth radius R = 6371 km with latitude/longitude converted to radians:

```text
a = sin²((lat2-lat1)/2) + cos(lat1) * cos(lat2) * sin²((lon2-lon1)/2)
distance_km = 2 * 6371 * asin(sqrt(clamp(a, 0, 1)))
```

- Include distances within radius. Label these as straight-line distances; don't claim walking/road time without a route engine.
- Sort verified candidates using the exact synopsis score:

```text
score = 0.40 * (1 - d/dmax)
      + 0.30 * (1 - p/pmax)
      + 0.20 * (r/5)
      + 0.10 * v
```

where d is distance in km, dmax is search radius, p is the offered hourly rate, pmax is the highest hourly rate among the final eligible candidate set, r is the owner's eligible average rating (0–5), and v = 1 for verified and 0 otherwise. In the bookable search every result is verified, so verification is a constant contribution; it remains a transparent component. For no reviews use an explicit configurable neutral rating (default 3/5) visibly labelled "New owner"; do not fabricate reviews. Validate dmax > 0, pmax > 0, weights nonnegative and summing to 1; handle empty candidates before division. Clamp any normalization safely. Resolve ties by lower distance, lower price then stable ID.

- Show score components and weights in a "Why this result?" panel. This is rule-based matching, not AI/ML.
- Filters: date/time, vehicle, radius, price range, covered/open, access type, residential/commercial and rating. Sort alternatives: recommended, distance, price, rating.
- Use map clusters if needed; keep map/list selection linked. Show attribution, no uncontrolled external geocoding requests or scraping, and a graceful no-map fallback.
- Before payment, regenerate and validate the server-side quote; discovery availability is not a reservation.

## 11. Pricing, commission and earnings

Implement pure backend pricing functions. All values are calculated server-side and snapshotted per booking.

```text
h = booked_duration_seconds / 3600
B = hourly_rate × h
C = commission_rate × B
P = B − C
```

Use integer paise storage, decimal arithmetic, round monetary values half-up to nearest paise, compute B first, then C from rounded B, then P as B minus C so the ledger balances. Hourly rates must be positive and within admin price bounds. Preserve booked seconds/duration, rate, policy versions and formula inputs.

Defaults: commission 15%, overstay multiplier 1.5, pricing bounds configurable. Pilot duration prorated by exact duration, not incorrectly rounded to a whole hour. Display itemized base, optional tax separately, amount due, commission deduction and owner share. The driver pays B plus explicitly applicable configured taxes/fees, not B plus the owner-deducted commission again. Default pilot tax = 0, visibly demo configuration; real taxes and legal obligations require separately reviewed configuration.

Example: 2 hours at ₹25/hour, B=₹50, C=₹7.50, P=₹42.50. 90 minutes at ₹25/hour yields ₹37.50; C rounds to ₹5.63; P=₹31.87.

Suggested price band: use median hourly rate of comparable verified nearby dataset listings (excluding the subject space), optionally 80–120% of median as documented pilot band; round and enforce configured price limits. If no reliable comparables, show "insufficient local data". Include sample count and area/vehicle category. Never present the suggestion as a forecast or mandatory rate.

- Overstay charge = actual extra duration beyond reservation end and any configured grace period × snapshotted hourly rate × configured multiplier, rounded in paise. Pilot grace period default 0. Extra commission is calculated consistently on captured overstay revenue. Do not silently auto-debit; show an additional sandbox payment request or dispute process.
- Cancellation/refund/no-show rules: make configurable, display before checkout, snapshot policy. Suggested demo default: at least 2 hours before start = full refund; later pre-start cancellation = 50% refund; owner/platform cancellation = full refund; no-show after 15 minutes = no refund by default. These are project defaults, not legally validated policies. For active bookings use checkout/dispute, not generic cancellation. Refunds reverse the appropriate commission and owner share, with exact paise reconciliation; never report an unpaid fee as settled revenue.
- Early checkout does not automatically change the reservation charge unless explicitly configured. Clearly display the rule.
- Track successful captured funds, pending refunds, posted reversals and actual sandbox payout separately. Never promise automated owner bank transfers; use an internal demo ledger and clearly labelled simulated payout records.

## 12. Booking lifecycle and checkout

Implement a valid transition map, including internal Requested/Held, Confirmed, Active, Completed, Cancelled, No-show and Disputed. Keep payment state separate (created, awaiting, captured, failed, expired, refund_pending, refunded/partially_refunded) and disputes separately tracked so an open dispute cannot accidentally release physical occupancy.

1. Driver chooses compatible vehicle and time.
2. Backend computes quote with expiry and versioned rules; driver accepts.
3. Backend atomically acquires hold; create sandbox order tied to hold and exact amount.
4. Driver completes sandbox payment; server validates provider signature/event, amount, currency and order; idempotently confirm the booking. A client callback alone is insufficient.
5. Confirmed pass and exact access details become available only to the entitled driver and scoped operator.
6. Entry validation transitions Confirmed → Active and records entry timestamp.
7. Exit validation transitions Active → Completed, records exit time, calculates any extra time, posts appropriate settled financial records and unlocks review eligibility.
8. Before entry allow authorized cancellation and policy-backed refund; configurable no-show grace triggers a background transition with clear operator/driver notification and safe release. Once released/no-show, a late driver must make a new booking or request assistance.
9. Attach disputes and incident records without corrupting the physical booking status. Only authorized resolution operations can change ledger amounts.

Reject invalid transitions, check ownership/permissions, prevent duplicate confirmation, prevent check-out before check-in, and append audit events. Expose cancellation consequences and errors before execution.

## 13. Sandbox payment integration

Create a payment adapter interface with two explicit modes:
- Gateway TEST: use a real sandbox provider account/key and provider test instruments, following verified official documentation. Keys are server-side environment variables. Use INR/paise order amounts. Verify signed events with raw-body signature handling where required, and verify server-side order/payment association and amount. Persist unique provider references and idempotent event processing.
- LOCAL_DEMO: separately identified development adapter with controlled success/failure/late/duplicate scenarios and no external transaction. Deny this adapter in a production deployment configuration. Do not call it an actual UPI/payment gateway transaction.

No live payment keys, actual cash collection, card data collection, automatic bank payments, or fake UPI verification in the prototype. Never trust frontend-submitted amounts or status; never expose gateway secret. Provide configuration instructions and a supported end-to-end fallback demo.

Provide receipts and payment/refund reference history. Implement payment ledger reconciliation and handling for pending, duplicate, out-of-order, amount mismatch and expired callbacks. For payout display distinguish calculated earnings, unsettled balances and simulated settled payouts.

## 14. QR/OTP access, guards and actual occupancy

- On valid confirmation generate cryptographically random opaque access tokens and a short OTP with sufficient entropy/rate limits. Associate with booking, exact physical bay, booked vehicle, time window and credential purpose.
- Use separate one-time entry and exit credentials (or issue exit after successful entry). Never embed names, exact address, vehicle plate or document details in public QR payload.
- Store only token/OTP digests using keyed hashing and appropriate secret management; do not write raw tokens to logs. Provide safe controlled delivery/regeneration, revoking old credentials if rotated.
- Driver pass shows QR, OTP, vehicle, booking reference and instructions. Camera permissions and HTTPS are required for scanning where applicable; always provide manual input.
- Gate operator must be authenticated and scoped to that space/building. Server validates credential, current booking status, allowed entry window, vehicle match, expiry, use count and current actual occupancy. Early-entry tolerance defaults to zero and is configurable.
- Mark access event and status atomically; duplicate scans return safe idempotent feedback without double entry, exit or penalty.
- Ensure at most one ACTIVE actual vehicle per bay; if an earlier vehicle is still present, reject the next check-in safely and raise a staffed incident/relocation/refund option. Do not claim sensors or physical presence verification without hardware.
- On cancellation, suspension of access, or no-show invalidate relevant credentials. Enforce rate limits, retry lockout, no guessing feedback, and audited guard access.
- Do not use a public URL that performs check-in merely by opening it; scan must submit a scoped authenticated action.

## 15. Building bulk listing and monthly night rental

A building manager can register a property, create floors, assign common access and permission, and manage many individually identifiable bays. Each bay has its own reservation constraints.

- Input CSV template with building/floor/bay label, vehicle category, covered status, schedule template, hourly price, active state; provide download, preview, duplicate and error report. Validate authorization and sanitize exports against spreadsheet formula injection.
- Bulk create with unique building/floor/bay label, deterministic transaction behavior and clear results. Default to all-or-nothing on invalid rows.
- Support applying same night schedule (20:00–07:00) and weekend schedules to many selected bays; allow individual overrides. Avoid changing booked history silently.
- Show total physical bays, available/booked bays by date/time, scheduled capacity, utilisation and earnings.
- Driver can request a night booking once or for selected nights within a month. Represent each night as its own concrete occurrence and quote/hold all nights using a parent group; show individual dates and aggregated cost. For v1 use a fixed bay per group and one sandbox aggregate payment with correct allocation; if any date conflicts, show affected dates and offer manual changes rather than silently reducing the group.
- No automatic future monthly renewals or subscription charging; these are later extensions. Monthly rental here means a batch of explicitly selected night occurrences.

## 16. Reviews, notifications, disputes and moderation

- Only driver of eligible completed booking can submit one rating (1–5) and text. Edit within configurable policy or retain revision history. Prevent owner self-reviews and spam. Derive owner rating from published eligible reviews.
- Notify parties in app for hold/confirmation, reminders, permission changes, upcoming arrivals, check-in/out, expiry, overstay, cancellation/refund and disputes. Optional email adapter and local demo inbox. Never claim real SMS delivery without provider.
- Driver or authorised host opens dispute with categorized issue (access denied, incorrect bay, overstay, payment/refund, unsafe listing) and evidence. Provide conversation/status and admin resolution notes, no sensitive public evidence.
- Admin may dismiss, request evidence, moderate, or resolve with audited adjustment/refund; preserve history. Avoid automatic punitive decisions without review.
- Provide incident escalation for access failure; show support contact placeholder requiring configuration before public launch.

## 17. Dashboards, analytics and PDFs

All metrics must use database events, not hard-coded charts. Scope date filters and data by current actor/building. Label time zone, currency, booked vs actual utilization and sandbox status.

- Owner: portfolio counts, listed/scheduled hours, booked hours, captured booking revenue, commission, refunds, net earnings, pending payout, upcoming arrivals, weekly/monthly trend and per-space breakdown.
- Manager: above plus floor/bay breakdown, slot-hour capacity, occupancy by local day/night, monthly rental groups and guard activity.
- Admin: approved/pending/rejected listing counts, user counts, booking conversion where tracked, successful sandbox gross revenue, commission, refunds, disputed records, utilisation by locality without exposing individual private details.
- Driver: current bookings, completed history, receipts and amount paid/refunded.
- Scheduled utilization = reserved non-cancelled eligible booked time intersected with reporting period / available listed slot-time intersected with period × 100. Count physical bay-hours, deduplicate overlaps and deduct applicable blackouts. Prefer separately also actual occupied duration / listed capacity with overstay clearly identified. Zero denominator → N/A. Preserve historical schedule/rate versions for defensible reports.
- Explain low utilization as observed historical data, with non-guaranteed price/schedule suggestions. No invented revenue prediction.
- Download PDF earnings statements with report period, owner/building, generation time, line items/bookings, gross, commission, refund adjustments, payout totals and sandbox disclaimer. Generate with the same backend report service and authorize every download. Add booking receipts; appropriately escape CSV and PDF fields.

## 18. API contract and architecture

Use versioned REST endpoints under /api/v1, typed request/response schemas, consistent error envelopes and HTTP statuses (400/422 invalid input, 401 unauthenticated, 403 forbidden, 404 resource not accessible, 409 conflict, 429 throttled), pagination, date/range validation and safe filtering. Generate OpenAPI documentation; provide a Postman collection or curl examples. Examples (adjust resource names consistently):

- /auth/register, /auth/login, /auth/logout, /auth/refresh, /me
- /vehicles (CRUD own)
- /organisations, /buildings, /buildings/{id}/guards
- /spaces, /spaces/{id}, /spaces/{id}/availability, /spaces/{id}/exceptions, /buildings/{id}/spaces/bulk-import
- /verification/cases, /verification/cases/{id}/documents, /admin/verification/{id}/decision
- /search, /spaces/{id}/public, /pricing/suggestion
- /quotes, /bookings, /bookings/{id}, /bookings/groups, /bookings/{id}/cancel
- /payments/orders, /payments/webhooks/{provider}, /payments/{id}/status, /admin/payments/reconcile
- /bookings/{id}/access-pass, /access/validate, /access/check-in, /access/check-out
- /bookings/{id}/review, /disputes, /disputes/{id}/messages, /admin/disputes/{id}/resolve
- /notifications, /reports/earnings, /reports/earnings.pdf, /bookings/{id}/receipt.pdf
- /admin/config, /admin/metrics, /admin/audit, /health, /ready

Access actions should validate and mutate in one authoritative transaction; a separate validation endpoint, if provided, is advisory and must not bypass revalidation.

Organize backend into routers, schemas, models, repository/data access, services (availability, verification, pricing, matching, reservations, payment, access, reporting), security, workers/tasks, and tests. Keep business logic testable without web UI. Keep frontend features organized by role/domain, reusable components, typed API services and route guards. Route guards aid UX, not authorization.

Suggested repository:
```text
parkshare/
  frontend/src/{app,components,features,layouts,pages,services,types}
  backend/app/{api,core,models,schemas,repositories,services,workers}
  backend/alembic/
  backend/tests/
  e2e/
  docs/
  scripts/
  docker-compose.yml
  .env.example
  README.md
```

Provide a small background worker or scheduled job runner for hold expiry, permission expiry, no-shows, reminders and reconciliation. Make jobs idempotent, time-aware and safe under multiple instances. Keep local setup simple.

## 19. Security, privacy and operational safeguards

- Server-side RBAC and object-level access, least privilege, password hashing, secure session management, CSRF as appropriate, strict CORS allowlist, request size limits, prepared/ORM queries, XSS-safe rendering, content security headers and safe output encoding.
- Rate-limit auth, geocode proxy, sensitive access and document operations; separate admin audit and application logs.
- Private address, exact coordinates, identity/legal docs and vehicle registration treated as sensitive. Prefer masked data until confirmed booking and only show to scoped parties for operational need; driver may view their own vehicle records anytime. No bulk private identity exports or public direct document URLs.
- Use private object storage or protected local development storage; encrypt sensitive storage/backups where supported. Rotate secrets, no secrets in repo, logs, frontend bundles, screenshots or seed files.
- Minimise data collection, provide understandable consent notices, data correction/export/deletion request workflow and configurable retention. Preserve legitimate financial/audit records under reviewed requirements rather than deleting them arbitrarily. Design for review against applicable Indian data protection, parking/property and tax requirements; do not label prototype as legally compliant or use real identity data without review.
- Audit moderation, access, role changes, verification decision, payment/refund and policy changes. Record actor, resource, action, timestamp and safe metadata without raw credentials or documents.
- Include backup/restore instructions, scoped health checks, migration plan, logs, error monitoring hooks and documented incident procedures. Never ship default admin password in deployment; provide secure bootstrap and development-only demo credentials.

## 20. Configuration and reproducible seed dataset

Centralize admin-editable policies in versioned records with validated ranges, not repeated constants scattered through the frontend. Seed defaults:
- Currency INR, timezone Asia/Kolkata, commission 15%; overstay multiplier 1.5; grace 0.
- Search radius 1 km; weights 0.40 / 0.30 / 0.20 / 0.10; new owner rating 3/5 (labelled).
- Hold expiry 10 minutes, horizon 90 days, minimum 30 minutes, no-show grace 15 minutes.
- Suggested hourly bounds pilot ₹5–₹500 (adjustable), suggested price band 80–120% median.
- Cancellation defaults as in section 11; tax 0 demo only.

Make changes prospective; quotes expire/requote or bookings retain valid snapshotted policies. Document which policy changes take immediate safety precedence.

Provide an idempotent seed command for fictional Bengaluru neighborhoods (e.g., Jayanagar, Indiranagar, Koramangala, Whitefield, Mallathahalli), labeled synthetic/example listings rather than genuine available properties. Include realistic but synthetic data: at least one driver, owner, commercial manager, guard, secured demo admin; verified and pending/rejected/modify listings; weekday, weekend and overnight schedules; personal-use block; several compatible vehicle types; near/far listings and an empty area; completed/upcoming/cancelled/no-show records, fake sandbox ledger entries, reviews and dispute cases. Include one synthetic commercial building with 50 individually identified slots and 11-hour night shifts. Use relative dates so demos do not expire. Do not use real private addresses, documents, phone numbers or plates. Print development-only sign-in instructions and prevent seed in deployment by default.

## 21. Mandatory independent validation examples (from synopsis)

These are illustrative calculations, not measured project outcomes. Provide a separate test fixture or CSV/spreadsheet-style independent calculation and tests that reproduce them.

Residential slot: 10:00–18:00, 22 workdays, ₹25/hour, 15% commission.
- Listed capacity 176 hours; maximum gross ₹4,400.
- At 100% utilisation: gross ₹4,400, commission ₹660, payout ₹3,740.
- At 80%: booked 140.8 hours, gross ₹3,520, commission ₹528, payout ₹2,992.
- At 60%: gross ₹2,640, commission ₹396, payout ₹2,244.
- At 40%: gross ₹1,760, commission ₹264, payout ₹1,496.

Commercial night: 50 slots × 11 hours × 30 nights = 16,500 slot-hours. At ₹15/hour maximum gross ₹247,500. At 60% utilisation gross ₹148,500, 15% commission ₹22,275, building payout ₹126,225.
These are aggregate scenario projections before per-booking rounding effects; test exact aggregate arithmetic separately from the ledger's per-booking rounding policy.

Provide sample fixed test: 60-minute booking at ₹100, 15% commission = ₹100 gross, ₹15 commission, ₹85 owner payout; 30 minutes of chargeable overstay at multiplier 1.5 = ₹75 extra charge before commission/tax.

## 22. Testing and acceptance checklist

Create real automated tests, seed fixtures, and a manual college-demo checklist. Run tests and report actual pass/fail counts; if external test keys are missing, record that dependency and run local demo tests rather than claiming gateway integration was exercised.

### Unit
- Haversine same point = zero, known coordinate pair, radius boundaries; scoring formula, empty result, price and distance ties, weight validation, unrated owners.
- Full/partial-hour paise calculations, 15% split, rounding, cancellation, overstay and ledger balanced sums.
- Adjacent intervals accepted; partial overlap, identical, nested and containing intervals rejected; outside window rejected; blackout and owner-use overlap rejected.
- Overnight start/end weekday mapping, IST/UTC boundaries, midnight, month boundary, current date and horizon; invalid input.
- All four trust decisions including expired permission, missing access, unverified identity and refused permission; verification cannot be client-forced.
- Booking transition rules, OTP expiry, one-time use, cancellation/no-show policy, reporting zero denominator.

### Integration (real PostgreSQL)
- Simultaneous attempts for the same physical bay/time: exactly one acquires the hold; conflicts are 409; parallel different bays succeed.
- Hold expiry/reuse, refresh/double-click idempotency, payment timeout and late webhook cannot overwrite newer booking, duplicate webhook cannot duplicate ledger or payout.
- Group booking all-or-nothing; bulk bay duplicate detection; permission revocation blocks new confirmations; future booked schedule changes refused safely.
- Users cannot view/edit other users' bookings/documents/vehicles, managers cannot access other buildings, guards cannot access finances/admin, unsigned or wrong-amount payment rejected.
- QR/OTP invalid scope, invalid vehicle, replay, early access, checkout before check-in, simultaneous check-in, occupied bay conflict, overstay.
- Review only after eligible completion; refunds and disputes maintain balances; PDF and metrics match ledger and date range; private address absent in public API.

### End to end
- Owner signup → listing wizard → document submission → admin approves → listed in driver search.
- Driver searches on map, requests quote, chooses vehicle, acquires hold, completes simulated/test payment, sees access pass; exact address only now.
- Guard checks in and out; booking completes; owner earnings update; driver can review; admin sees audit and report.
- Payment failure and retry, cancelled booking/refund, pending listing not discoverable, failed OTP and successful fallback, overstay incident.
- Building manager bulk imports bays, selects night window, driver reserves multiple nights and manager sees building calendar/earnings.
- Check 360 px mobile, desktop, keyboard navigation, network/provider failure, browser reload, expired session and empty states.
- Run type checks, frontend build, migrations from empty DB, backend suite, browser suite, and dependency/security checks where supported. Fix critical issues before completion.

## 23. Deployment and documentation

Provide setup for Windows 10/11 or Linux, Docker and manual local development where practical. Pin compatible dependency versions and lock frontend dependencies. Include:
- .env.example without real secrets; database URL, session/CSRF config, encryption/signing keys, app origin, sandbox payment mode/keys, private storage, map/geocoder config and worker settings.
- Docker Compose with PostgreSQL health check, backend, frontend and worker as appropriate.
- Migration, seed, start, test, lint, build and admin-bootstrap commands in README; explain prerequisites and sample local URLs.
- CI workflow running database migrations, backend and frontend tests and build. No actual secrets committed.
- Deployment guide using a service that supports Python, PostgreSQL and HTTPS; persistent database/private storage, worker/scheduler, restricted origin, backups and rollback. Gate deployment on valid secret configuration, non-local payment adapter, no demo account/seed exposure, security checks and explicit legal/operational readiness review before real users/payments.
- Architecture diagram, ER diagram, data flow/booking sequence diagram, API docs, screenshots of implemented pages, demo script, assumptions and limitations register.
- A requirements traceability matrix mapping FR1–FR8 and NFRs to modules, endpoints, UI screens and test IDs.

Do not automatically deploy to paid/public infrastructure without authorization. A local working project and deployment instructions are the required deliverables; optional staging deployment is a separate authorized step.

## 24. Live demo script for college evaluation

Provide a repeatable 8–12 minute script using synthetic accounts:
1. Explain underused residential daytime and office night parking.
2. Owner creates weekday listing and uploads sample permission; demonstrate pending listing cannot book.
3. Admin verifies identity/permission/access and publishes. Show decision reason.
4. Driver searches in Bengaluru, compares distance/price/rating ranking, opens explanation and books one compatible space.
5. Display actual fee split and sandbox payment; attempt a conflicting second booking and show safe rejection.
6. Show QR/OTP check-in and check-out with guard UI (manual fallback works).
7. Open owner earnings and PDF, verify a calculation manually; show review/dispute and admin audit.
8. Show commercial manager's 50-bay bulk night inventory and multi-night booking.
9. Present the illustrative residential ₹2,992 and commercial ₹126,225 scenarios as calculations, not experimentally observed income.
10. Show passing tests, project architecture and honest limitations (manual verification, sandbox money, no smart hardware, fictional pilot data).

## 25. Implementation order — complete one vertical workflow before embellishment

**Milestone A: Foundation.** Inspect workspace, create README/checklist, set stack, schema, migrations, authentication, RBAC, seed and basic layout. Verify login, DB connection and protected APIs.

**Milestone B: Supply and verification.** Owner/building manager listings, schedule editor, exceptions, document upload, admin review, bulk import. Verify trust transitions and access restrictions.

**Milestone C: Search and reservation.** Haversine, weighted ranking, privacy-safe map/list, quote engine, transaction-safe holds and grouping. Verify concurrency in PostgreSQL.

**Milestone D: Payments and lifecycle.** Explicit demo and gateway sandbox adapters, verification, idempotency, refunds, notices and booking states. Verify end-to-end payment confirmation and financial arithmetic.

**Milestone E: Access and trust.** QR/OTP, guard scope, entry/exit, actual occupancy conflict, no-show/overstay, review/disputes. Test invalid/replayed codes.

**Milestone F: Reporting and commercial workflow.** Owner/building/admin reports, PDF/receipts, selected-night batch booking, capacity/utilization analytics, sample figures.

**Milestone G: Final UI and QA.** Responsive polish, error/empty states, accessibility, complete all functional actions, browser tests, security review, deployment docs, final demo script.

Each milestone must produce code and runnable functionality, not just text. In later UI improvements freeze verified business behavior; rerun regression tests with every change. If genuinely blocked by credentials or an unavailable external service, complete all independently runnable work and state the exact manual setup needed.

## 26. Definition of done and final response

Do not declare the application complete unless:
- All FR1–FR8 implemented and demonstrable; frontend talks to persistent backend; all core features run locally.
- No overlapping confirmed reservations or unexpired holds for a bay in the tested PostgreSQL designs.
- Verified business logic matches calculations and state transitions; rejected/unverified spaces never become bookable.
- No hardcoded dashboard metrics, fake integrations, dead core buttons, plaintext passwords, public identity documents or unrestricted admin actions.
- Demo includes residential and commercial night workflows, accessible search, QR/OTP and PDF reports.
- Actual test/build/migration results documented; external dependencies not tested are identified; limitations and assumptions clearly stated.
- Secure deployment instructions and traceability matrix provided.

Begin immediately by inspecting the repository. Then implement the milestones in order. When finished, deliver the runnable repository, file tree, startup commands and demo role instructions, architecture and database summary, test results, and a concise account of remaining dependencies or limitations. If the environment supports an app preview, launch it and verify the actual workflows. Do not merely return code excerpts or an implementation plan.

---

## Source and decisions for the project owner

This prompt follows the supplied ParkShare mini-project synopsis, especially sections 1.1–1.2, 3, 4.1–4.7, 5, and 7. The exact matching weights, interval-overlap rule, commission/payout equations, trust checks, sandbox payment requirement, office night schedule and illustrative outcomes have been retained.

The synopsis permits technology alternatives. For a coherent implementation, this prompt selects React, FastAPI and PostgreSQL. It additionally specifies transaction-safe temporary holds, RBAC, privacy-preserving public map markers, decimal rounding, auditable ledgers, configuration defaults, security safeguards, and tests. Cancellation timing, new-owner rating, price bounds, booking horizon, grace period, and price-band width are proposed configurable pilot defaults, not requirements or measured facts in the synopsis. The monthly night rental is implemented as explicitly selected nightly occurrences, not auto-renewing subscriptions. Review those defaults before a real pilot. Real KYC, real-money operation, legal compliance review and real payouts are intentionally not claimed.
