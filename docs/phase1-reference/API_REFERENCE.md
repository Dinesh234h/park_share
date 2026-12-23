# API reference
Local API base: http://127.0.0.1:8000/api. Swagger UI: /docs.

## Implemented endpoints
| Method | Path | Permission | Request |
|---|---|---|---|
| GET | /health | Public | none |
| POST | /auth/register | Public | name, email, password, roles, consent |
| POST | /auth/login | Public | email, password |
| GET | /users/me | Authenticated | Bearer token |
| PATCH | /users/me | Authenticated | name |
| POST | /users/me/roles | Marketplace account | roles (driver/owner/manager) |
| POST | /users/me/deletion-request | Authenticated | none; records review request |
| GET | /configuration | Public | returns validated marketplace settings |
| PUT | /admin/configuration | Admin | complete configuration JSON |
| GET | /admin/overview | Admin | account and deletion request count |

Example register request:
```json
{"name":"Kiran Rao","email":"kiran@example.com","password":"StrongPassword12","roles":["driver","owner"],"consent":true}
```
Auth returns access_token, token_type, expires_in and user. Role checks resolve the current roles from the database, not untrusted body claims. Headers: Authorization: Bearer YOUR_TOKEN. Errors: 401 invalid auth, 403 forbidden, 409 duplicate email, 422 invalid input, 429 too many attempts.

## Planned API surface (not implemented yet)
- Phase 2: GET/PUT /kyc; GET/POST /vehicles; PATCH/DELETE /vehicles/{id}; GET/POST /buildings; POST /buildings/{id}/guards; GET/POST /spaces; PATCH /spaces/{id}; PUT /spaces/{id}/availability; POST /spaces/{id}/self-use; POST /buildings/{id}/bulk-spaces.
- Phase 3: POST /documents; GET /documents/{id}; GET /admin/reviews; POST /admin/reviews/{id}/decision.
- Phase 4: GET /search; GET /spaces/{id}; GET /search/price-band.
- Phase 5: POST /bookings/quote; POST /bookings; GET /bookings; GET /bookings/{id}; POST /bookings/{id}/cancel; POST /bookings/bulk.
- Phase 6: POST /payments/order; POST /payments/confirm; POST /payments/webhook; GET /bookings/{id}/receipt; GET /payouts.
- Phase 7: GET /bookings/{id}/pass; POST /access/check-in; POST /access/check-out; POST /admin/no-shows/run.
- Phase 8: POST /ratings; POST /disputes; GET /disputes; POST /admin/disputes/{id}/resolve; GET /notifications; PATCH /notifications/{id}.
- Phase 9: GET /reports/owner; GET /reports/admin; GET /reports/city; GET /reports/earnings.pdf.
- Phase 10: POST /feedback; complete tests and seed script.
