# Database schema
**Implemented in Phase 1:** users, roles, user_roles, configuration and audit_log. All additional tables below are planned for their respective phases. Foreign keys shown as FK. Money is integer paise. All absolute timestamps use UTC (display Asia/Kolkata). Local recurring weekly times use minutes from midnight with explicit weekday and local timezone.

| Implemented table | Fields / constraints |
|---|---|
| users | id PK; unique normalized email; name; password_hash; kyc_status; active; consent_at; deletion_requested_at; created_at |
| roles | name PK (driver, owner, manager, guard, admin) |
| user_roles | composite PK (user_id FK, role_id FK) |
| configuration | key PK; value typed JSON; updated_at; updated_by FK |
| audit_log | id PK; actor_id FK nullable; action; target; created_at |

## Future schema plan
| Table | Primary fields / constraints |
|---|---|
| kyc_details | user_id unique FK, masked identifier, status, reviewed_by, reviewed_at |
| vehicles | id PK, user_id FK, vehicle_number, type, dimensions |
| buildings | id PK, manager_id FK, name, locality, verified permission status, access rule |
| building_staff | building_id FK, user_id FK, unique pair; guard assignment |
| spaces | id PK, owner_id FK, optional building_id FK, slot_label, address, approximate location, lat/lon, size, type, access method, trust states, listing verdict |
| weekly_windows | id PK, space_id FK, weekday, start_minute, end_minute, crosses_midnight, hourly_price_paise |
| self_use_blocks | id PK, space_id FK, start_utc, end_utc |
| documents | id PK, owner_id FK, building_id or space_id FK, kind, storage_path, review_status, declaration, reviewed_by |
| bookings | id PK, space_id FK, driver_id FK, vehicle_id FK, start_utc, end_utc, status, hold_expires_at, price snapshots, rule snapshots |
| booking_status_history | id PK, booking_id FK, old_status, new_status, changed_by, timestamp |
| payments | id PK, booking_id FK, gateway_order_id unique, gateway_payment_id unique, amount_paise, status, timestamps |
| refunds | id PK, payment_id FK, amount_paise, gateway_refund_id, status, reason |
| payouts | id PK, booking_id FK, owner_id FK, commission_paise, payout_paise, status |
| access_codes | id PK, booking_id FK, signed-token nonce, OTP digest, attempts, expires_at, used_at |
| entry_exit_logs | id PK, booking_id FK, guard_id FK, event, event_at, overstay_charge_paise |
| ratings | id PK, booking_id FK, reviewer_id FK, subject_id FK, stars, review; unique booking/reviewer |
| disputes | id PK, booking_id FK, raised_by FK, reason, description, attachment, state, resolution |
| notifications | id PK, user_id FK, kind, message, created_at, read_at |

Time-based holds and confirmed/active occupancy must be checked in a transaction. SQLite will use BEGIN IMMEDIATE; PostgreSQL will lock the space row before checking and inserting. Half-open intervals permit adjacent bookings. Bookings hold integer rate and money snapshots so price updates do not rewrite history.
```mermaid
erDiagram
    USERS ||--o{ USER_ROLES : holds
    ROLES ||--o{ USER_ROLES : assigned
    USERS ||--o{ AUDIT_LOG : performs
    USERS ||--o{ CONFIGURATION : updates
    USERS ||--o{ VEHICLES : owns
    USERS ||--o{ BUILDINGS : manages
    USERS ||--o{ SPACES : lists
    BUILDINGS o|--o{ SPACES : contains
    SPACES ||--o{ WEEKLY_WINDOWS : schedules
    SPACES ||--o{ SELF_USE_BLOCKS : blocks
    SPACES ||--o{ BOOKINGS : reserved
    USERS ||--o{ BOOKINGS : makes
    BOOKINGS ||--o{ PAYMENTS : paid_by
    PAYMENTS ||--o{ REFUNDS : refunded_by
    BOOKINGS ||--o{ ACCESS_CODES : issues
    BOOKINGS ||--o{ ENTRY_EXIT_LOGS : logs
    BOOKINGS ||--o{ RATINGS : receives
    BOOKINGS ||--o{ DISPUTES : contested
    BOOKINGS ||--o{ PAYOUTS : earns
    BOOKINGS ||--o{ BOOKING_STATUS_HISTORY : transitions
```
