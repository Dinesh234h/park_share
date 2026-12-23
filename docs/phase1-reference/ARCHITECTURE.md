# Architecture and phased implementation plan
## Technology
React/Vite with React Router → REST API → FastAPI routers → service functions → SQLAlchemy → SQLite or PostgreSQL. JWT validates account identity; server resolves current roles in the database. Argon2id hashes passwords. Future pure functions handle availability, pricing, matching, and listing verdicts.
```mermaid
flowchart TD
    D[Driver] --> UI[Mobile-friendly React UI]
    O[Owner / Manager] --> UI
    G[Guard] --> UI
    A[Admin] --> UI
    UI -->|HTTP JSON and Bearer JWT| API[FastAPI routers]
    API --> AUTH[Authentication and role checks]
    API --> SV[Service functions]
    AUTH --> DB[(SQLAlchemy database)]
    SV --> DB
    SV -. future .-> PAY[Mock / sandbox payments]
    UI -. future .-> MAP[Leaflet map]
```
## Source layout
```text
backend/app/core       Settings, JWT, password hashing, rate limiting, role dependencies
backend/app/models     SQLAlchemy models
backend/app/schemas    Pydantic input and response contracts
backend/app/routers    HTTP API
backend/app/services   Account and configuration operations
backend/tests          Pytest tests and optional browser smoke test
backend/scripts        Admin bootstrap
frontend/src/context   Session and authenticated request handling
frontend/src/pages     Page-level React views
frontend/src/components Reusable brand and role selection
frontend/src/services  API client
docs                   Schema, architecture, API reference, assumptions, test report
```
## Phase plan
| Phase | Deliverable | Acceptance |
|---|---|---|
| 1 | Setup, accounts, roles, configuration | Auth, RBAC, validated settings, frontend production build |
| 2 | KYC, buildings, spaces, weekly availability, bulk listing | Correct relationships, validation and overnight schedule storage |
| 3 | Documents, admin reviews, trust verdict | Every verdict test, no unapproved listing bookable |
| 4 | Search, geographic distance, ranking, map | Radius filtering, availability integration, explainable score |
| 5 | Booking, conflicts, locking, price and cancellation | Concurrent same-slot requests yield exactly one hold; pricing cases |
| 6 | Sandbox payment, refund, payout and receipt | Successful payment confirmation with verified idempotent callback |
| 7 | QR/OTP, guard, check-in/out, no-show | Signed scoped codes, limited attempts, one entry, overstay handling |
| 8 | Ratings, disputes, notifications | Completed-booking ratings and admin decisions |
| 9 | Analytics and statements | Accurate utilisation, revenue, commission, payout and PDF |
| 10 | Seeds, full acceptance tests, polish, viva | Demo script, sample logins, CSV pricing cases, diagrams, documentation |

Complete one phase, verify it, and pause for approval.
