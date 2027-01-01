# ParkShare placement guide

## 45-second introduction

ParkShare helps drivers reserve unused parking bays. Owners list spaces and guards verify arrivals. The most interesting engineering problem is what happens when two people choose the same time slot. The API rechecks availability when creating a hold, and PostgreSQL enforces non-overlap. A separate check prevents two vehicles from checking into one bay. The reporting dashboard uses ledger entries for collections and booking records for demand. The prototype runs locally with Docker, and its CI workflow exercises both SQLite and PostgreSQL.

Follow this with one change you personally made, a test you ran and one limitation. Credit teammates and explain your use of AI assistance accurately.

## Five-minute demonstration

| Time | Action | Point to explain |
| --- | --- | --- |
| 0–1 min | Open Find parking, personalize results and compare Balanced with Lower cost | Explain the [history weight and cold start](RECOMMENDATIONS.md). Public pins are rounded to protect private addresses. |
| 1–2 min | Quote, hold and simulate payment | A quote leaves the bay available. A hold temporarily reserves it. |
| 2–3 min | Check the notification bell, receipt and entry pass | Explain how the [transactional outbox](NOTIFICATIONS.md) records a confirmation with its payment and handles email retries. |
| 3–4 min | Switch to Owner and open Analytics | Explain how a confirmed reservation can coexist with zero current occupancy. |
| 4–5 min | Expand the synthetic forecast example and open a passing CI run | Explain the hourly Random Forest vs seasonal benchmark, chronological holdout and what the automated checks prove. |

For a gate demonstration use a fresh seeded booking within its entry window. A future booking should reject early check-in. Use only synthetic data. Avoid projecting credentials, tokens or environment files.

## Interview questions to practise

**1. Can two drivers reserve a bay simultaneously?**  
Search results can go stale. The hold path locks the bay, checks overlapping windows and commits a group together. PostgreSQL also enforces a GiST exclusion constraint. Explain why adjacent half-open windows can share an endpoint.

**2. Why does the gate need its own uniqueness rule?**  
Bookings can be adjacent while a driver is still parked. A partial unique index permits one ACTIVE booking per bay. Guard assignment and credential validation control access.

**3. How can logout invalidate a signed JWT?**  
The JWT carries a session ID. Protected requests check the associated database session and the current user. Revocation takes effect on the next authorization check. This costs a database lookup.

**4. Why rotate refresh tokens?**  
The server stores a digest and tracks consumed digests. Replay of a known old credential revokes the session. A guessed secret cannot revoke a legitimate session merely by naming its ID.

**5. How do refunds affect revenue?**  
A capture of ₹100 followed by a ₹25 refund yields ₹75 in net collections before commission. Ledger postings are grouped by posting date. A refund may fall on a different day from the booking.

**6. What does occupancy measure?**  
Active check-ins divided by live bays at refresh time. With zero live bays the percentage is undefined. Historical booking counts cannot establish how long vehicles actually stayed.

**7. Why can joining bookings and payments distort a report?**  
One booking can have a capture and a refund. Counting rows after that join counts the booking twice. Aggregate starts and signed ledger amounts separately.

**8. How does the forecast work?**  
The daily forecast uses weekday ridge regression versus a constant mean. The hourly forecast uses calendar features for Random Forest regression versus an hour-of-week seasonal mean, separately for starts and reserved bays. Chronological 42/7/7-day training, validation and independent test windows prevent future labels from selecting the algorithm. The winner refits on all 56 complete days.

**9. Can you claim a prediction accuracy percentage?**  
No representative production evaluation exists. MAE measures absolute error in starts or bays per hour; RMSE penalizes larger errors. The hourly feature tests the choice on a separate seven-day holdout. It still needs representative production data and rolling backtests before making generalized performance claims. The synthetic example demonstrates mechanics only.

**10. What would you change for a public launch?**  
Prioritize shared rate limits, monitoring, restore drills, privacy review, HTTPS and payment integration review. Test concurrent reservations at realistic load. The current CI smoke test verifies startup and key requests, without measuring throughput.

## Résumé bullet options

Choose two that reflect your personal contribution. Use “contributed to” for shared work. Link the repository and add deployment or performance numbers only after verifying them.

### Full-stack developer

- Developed a React and FastAPI parking reservation prototype with five user roles, time-limited holds, signed QR check-in and PDF receipts.
- Implemented PostgreSQL overlap constraints and Alembic migrations, with GitHub Actions checks for SQLite, PostgreSQL and Docker startup.

### Data analyst

- Built a role-scoped dashboard for live occupancy, peak booking hours and net collections across 7-, 30- and 90-day reporting windows.
- Reconciled booking and payment metrics using separate event dates and signed refund entries, with automated tests against earnings totals.

### ML engineer

- Implemented hourly booking-demand and reserved-bay forecasting with Scikit-learn Random Forest, seasonal baseline comparison, chronological model selection, independent retrospective test MAE/RMSE, and a labeled deterministic simulation for sparse histories.
- Added cold-start checks and a separate synthetic demonstration for accounts with limited booking history.

[Architecture and data model](ARCHITECTURE.md) · [Forecast assumptions](FORECAST.md) · [Run the project](../README.md)
