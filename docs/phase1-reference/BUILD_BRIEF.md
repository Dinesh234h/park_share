# MASTER PROMPT: Build "ParkShare" from A to Z

You are a senior full-stack developer. Build a complete, working, tested web application called **ParkShare: Idle Parking Space Sharing and Rental Platform for Indian Cities**. It is a college mini-project (VTU, Computer Science and Business System) by a team of three students, who must be able to understand and explain every part of it in a viva.

## 0. How you must work
1. First show the folder structure, database schema, API list and phase plan. Then build phase by phase (Section 17).
2. Write complete, runnable code. No placeholders, no "TODO", no "rest of code here", no dead buttons.
3. After each phase, run the tests, fix failures, and tell me how to run and check it. Then wait for me to say "next".
4. Keep code simple and commented. Pricing, availability, matching and listing decisions must be plain, pure, testable functions.
5. If something is not specified, choose the simplest sensible option, put it in configuration and list it in `docs/ASSUMPTIONS.md`.
6. Never claim something works unless you have run it.

## 1. Problem and idea
Parking is scarce in Indian cities, yet many slots sit idle: residential slots while owners are at work, and office parking at night and on weekends. ParkShare is a two-sided marketplace for parking time. Owners and building managers list idle spaces with recurring weekly slots and an hourly price. Drivers search by destination and time, see verified spaces ranked by distance, price and rating, and book without conflicts. The platform earns a commission.

Central question: *Can an empty parking space be safely rented to a nearby driver for the hours it is unused, so that the owner earns money, the driver saves search time, and the platform earns a commission?*

Workflow: Owner listing → Verification → Search and match → Booking engine → Payment → Access control → Trust rules → Dashboard.

## 2. Tech stack
- Frontend: React (Vite), plain CSS or Tailwind, React Router, Leaflet with OpenStreetMap, Chart.js
- Backend: Python, FastAPI, SQLAlchemy, Pydantic
- Database: SQLite by default; PostgreSQL switchable through an environment variable
- Auth: JWT, bcrypt or argon2 password hashing, role-based access
- Libraries: a QR code generator, a browser camera QR scanner, ReportLab for PDFs, pytest
- Payments: UPI through a gateway in **test mode only** (for example Razorpay test mode), plus a built-in mock gateway so the app runs with no keys
- Version control: Git, with `.gitignore` and `.env.example`
- Must run on Windows 10/11 and Linux, on a machine with 4 GB RAM

## 3. Users and roles
- **Driver:** register, add vehicles, search, book, pay, show QR/OTP, cancel, rate, raise a dispute.
- **Owner (individual):** register, submit KYC, list spaces, set schedules and prices, upload permission, check in drivers, view earnings, rate, dispute.
- **Building manager (organisation, RWA, apartment manager):** everything an owner does, plus bulk listing of a whole floor, building-level permission, a common access rule, and control of which slots are shared, who enters, and records of how earnings are used.
- **Gate guard:** created by an owner or manager; can only scan or enter OTPs for their own building.
- **Admin:** review KYC and documents, approve or reject listings, flag fraud, resolve disputes, edit configuration, view platform dashboard.

One account may be both driver and owner.

## 4. Data model
Design tables for: users (with role, KYC status), KYC details (store only what is needed; mask ID numbers), vehicles, buildings, spaces (location, latitude, longitude, size, building type: residential or office/commercial, access method, status, trust labels), weekly availability windows (days, start, end, hourly price), owner self-use blocks, documents (permission or society NOC, owner declaration, review status), bookings, booking status history, payments, refunds, payouts, access codes, entry/exit logs, ratings, disputes, notifications, configuration, audit log.

Bookings are stored separately from schedules, so one weekly schedule repeats every week. Store money as integer paise or Decimal, never float. Store times in UTC and display in Asia/Kolkata.

## 5. Availability and conflict rules
- A new booking [s, e) conflicts with an existing booking [s2, e2) if and only if `(s < e2) and (s2 < e)`. Back-to-back bookings do not conflict.
- Accept a booking only if it lies fully inside an available window **and** has no conflict with any confirmed or active booking.
- Handle windows that cross midnight (for example 8 PM to 7 AM) and all-weekend availability.
- Prevent double booking under concurrent requests using a transaction and slot lock (PostgreSQL exclusion constraint or row lock; SQLite `BEGIN IMMEDIATE`). A slot held for payment is released after a configurable timeout.
- Reject bookings in the past, with end before start, or shorter than a configurable minimum.

## 6. Search and matching
- Input: destination (place search or map pin), start and end time, radius (default 1 km).
- Distance by the haversine formula, R = 6371 km:
  `d = 2R · arcsin( √( sin²(Δφ/2) + cos φ1 · cos φ2 · sin²(Δλ/2) ) )`
- Include only spaces that are bookable, within the radius and free for the **whole** window.
- Rank by: `score = 0.40(1 − d/dmax) + 0.30(1 − p/pmax) + 0.20(r/5) + 0.10v`
  where dmax = search radius, p = hourly price, pmax = highest price among results, r = owner rating out of 5, v = 1 if verified else 0.
- Weights are configurable. Show the formula and each result's score breakdown to the user.
- Show results as a ranked list and a Leaflet map, with filters and trust labels.
- Owners with no rating yet get a configurable default rating.

## 7. Pricing, commission and payout
- `B = ρ × h` (booking amount = hourly rate × hours; the driver pays this)
- `C = c × B` (commission, default c = 15%, configurable)
- `P = B − C` (owner payout; commission comes out of the owner's share)
- Platform revenue per booking = C. Show applicable taxes as a separate, configurable line (default 0, with a note that real tax rules must be confirmed).
- Suggested price band per locality, based on the median hourly rate of nearby listings.
- Configurable minimum and maximum hourly price.
- Overstay: extra time is charged at 1.5 × hourly rate (configurable). Define and show the grace period and rounding rule. If an overstay runs into the next booking, notify both parties and the owner, offer the next driver another space or a full refund, and allow a dispute.
- Cancellation (configurable defaults): full refund 2 hours or more before start; 50% refund within 2 hours; no refund after start or on no-show. If the owner cancels, the driver gets a full refund.
- Show the price breakdown before payment and on every receipt.

## 8. Booking lifecycle and access control
- States: Requested → Confirmed → Active → Completed, or Cancelled / No-show / Disputed. Enforce allowed transitions in code and record every change.
- Confirm only after successful sandbox payment. Verify the payment signature on the server and make payment callbacks safe to repeat.
- On confirmation, issue a QR code and an OTP tied to the booking, vehicle number, time window and space. Codes are signed, expire, cannot be reused for a second entry and have limited OTP attempts.
- The owner or guard scans the QR (or types the OTP) at entry, which starts the booking; the exit scan completes it and applies any overstay charge.
- No special hardware. Include a gate-pass view. OTP is shown in the app; SMS is optional.
- Automatically mark no-shows after a configurable time.

## 9. Listing decision rule (trust and safety)
Implement as one pure function, checked in this order:

| Verdict | Condition |
|---|---|
| **Reject** | Permission refused by building or society, documents invalid, or listing flagged for fraud |
| **Modify listing** | No entry method for outsiders (access not guaranteed), or slot overlaps the owner's declared own use |
| **Verify first** | Identity not yet verified, or permission missing, unclear or under admin review. Listing is saved but cannot be booked |
| **Go live** | KYC verified, building permission or society NOC verified, and an access method defined (QR/OTP, guard or gate pass) |

Show the verdict and the reason to the owner. Every listing carries trust labels: identity verified, building permission verified, access method defined, or pending. A space must never appear bookable unless permission and access conditions are met. Permission is collected as a document upload plus owner declaration, reviewed by an admin.

## 10. Office and commercial bulk listing
A building manager registers a parking floor and creates many slots at once (form-based range such as B1-01 to B1-50, and CSV upload with row-level error messages), for off-hours such as 8 PM to 7 AM and weekends. They use the same availability engine, with a building-level permission and a common access rule. Residents can book per night, or monthly (create the month's nightly bookings together, all or nothing, after showing any unavailable dates).

## 11. Ratings and disputes
Ratings only after a completed booking, once per party. Disputes have a reason, description, optional photo, status and admin resolution (refund, penalty or dismiss).

## 12. Dashboards and reports
- **Owner/manager:** bookings, booked hours, available hours, utilisation %, revenue, commission, payout; monthly charts; per-space view; low-utilisation suggestion (below 60%: lower price or widen hours); downloadable PDF earnings statement.
- **Admin:** total users, listings by status, bookings, commission revenue, utilisation by locality, pending reviews, disputes.
- **City planner view:** anonymised utilisation counts by locality only, with no personal data.
- **Local businesses and event organisers:** can search and pre-book several spaces for a busy day.

## 13. Screens
Landing page; register and login; profile and KYC; vehicles; add/edit space with weekly schedule editor; bulk upload; search with map; space details; checkout with price breakdown; payment result; my bookings; booking pass with QR and OTP; guard scanner; earnings dashboard; ratings; disputes; admin review queue; configuration; admin dashboard; "How ranking and pricing work" page; feedback form on clarity and trust.

Use plain wording, large buttons and mobile-friendly layouts suitable for first-time users and guards. Include loading, empty and error states. Optional translation support for local languages.

## 14. Non-functional requirements
- **Correctness:** no double booking under any sequence of requests; price, commission and payout match an independent spreadsheet.
- **Transparency:** every price, ranking and listing decision shows its formula or rule.
- **Maintainability:** commission, price limits, penalty, cancellation rules and weights live in configuration, not in code.
- **Security and privacy (in line with the Digital Personal Data Protection Act, 2023):** hashed passwords; role-based checks on every API; collect only necessary data; show exact address and vehicle number only after a booking is confirmed (show an approximate map pin before that); consent at signup; account data deletion request; validate inputs and file uploads (type and size); uploaded documents visible only to their owner and admin; rate-limit login and OTP; no secrets in Git.

## 15. Sample data
Write a seed script for one pilot locality in Bengaluru (around Mallathahalli): realistic but clearly fictional users, vehicles, about 30 residential spaces, one office building with 50 slots, documents, and past bookings, ratings and disputes so dashboards have data. Include every listing verdict and booking state. Print demo logins for each role.

## 16. Testing and acceptance
Automated tests for: overlapping, adjacent and nested intervals; overnight windows; concurrent requests for the same slot (exactly one succeeds); haversine; ranking; pricing; cancellation; overstay; every listing verdict when KYC, permission and access change; booking state transitions; QR/OTP check-in; role permissions.

These reference cases must pass exactly (illustrative assumptions, commission 15%):

**Residential owner:** 8 h × 22 days = 176 h at Rs. 25. Maximum Rs. 4,400.

| Utilisation | Revenue | Commission | Payout | Status |
|---|---|---|---|---|
| 100% | 4,400 | 660 | 3,740 | Very good |
| 80% (140.8 h) | 3,520 | 528 | 2,992 | About Rs. 3,000 target |
| 60% | 2,640 | 396 | 2,244 | Acceptable |
| 40% | 1,760 | 264 | 1,496 | Low: reduce price or widen hours |

**Office building:** 50 slots × 11 h × 30 nights = 16,500 slot-hours at Rs. 15. Maximum Rs. 2,47,500. At 60% utilisation: revenue Rs. 1,48,500, commission Rs. 22,275, payout Rs. 1,26,225.

Also export a CSV of test bookings so I can verify the sums in a spreadsheet.

## 17. Build phases
1. Setup, database, configuration, authentication and roles
2. KYC, spaces, weekly availability, bulk upload
3. Documents, admin review, listing decision rule
4. Search, haversine, ranking, map
5. Booking engine: conflicts, locking, pricing, cancellation
6. Sandbox payment, payout, receipts
7. QR/OTP check-in, guard screen, no-show, overstay
8. Ratings, disputes, notifications
9. Dashboards, PDF statement
10. Seed data, full testing, polish, documentation

## 18. Final deliverables
- Complete source code and tests
- `README.md`: beginner-friendly setup on Windows and Linux, run commands, demo logins, how to test QR check-in on a smartphone on the same network (note that phone cameras need HTTPS, and explain how to set it up)
- `docs/`: architecture, ER diagram, use-case, sequence and data-flow diagrams (Mermaid), API reference, formulas, test report with real results, assumptions, limitations, feedback questionnaire for owners, drivers and building managers
- `docs/DEMO_SCRIPT.md`: a 10-minute demo from listing to dashboard
- `docs/VIVA.md`: likely questions and answers, and which team member could present which module

## 19. Out of scope (list as future work only)
Local-language rollout, smart gates, number-plate recognition, dynamic pricing, monthly subscription plans with auto-renewal, more cities, real-money payments.

Present the product as a prototype that works within building permission and local rules, not as a replacement for them. Do not claim no other shared-parking system exists.

**Start now with Section 0, step 1.**
