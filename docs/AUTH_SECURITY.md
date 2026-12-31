# Authentication and session security

ParkShare's live FastAPI application uses Argon2id password hashes, short-lived signed access JWTs and database-backed sessions. The standalone HTML preview uses simulated identities only.

## Browser flow

1. Login/register checks credentials, creates a session row and sends a short-lived bearer JWT plus a host-only, HttpOnly, SameSite=Strict refresh cookie scoped to /api.
2. React holds the access token in memory only. Reload restores the session via POST /api/auth/refresh, using the cookie and a required custom session header. Ordinary authenticated endpoints require a bearer, not a cookie.
3. Refresh replaces the random 256-bit secret, stores only its SHA-256 digest and records previously consumed hashes to detect replay. The database serializes mutation of a session. Reuse of a known consumed token revokes the session, but guessing an unknown token cannot revoke a valid session.
4. Access requests check signature, issuer, audience, expiry, session ownership, revocation, account activation and current role permissions. A 401 triggers one browser refresh and retry; in-flight refreshes share a promise. Web Locks serialize cookie lifecycle requests across supported browser tabs. A session ID header prevents an old tab from refreshing a different account after a role switch.
5. Sign out revokes the session and clears its cookie. Profile and roles lists active sessions and can sign out everywhere. Cookie operations require a custom header and reject unexpected browser origins. Use separate browser profiles for simultaneously testing different identities.

## Configuration

| Setting | Local default | Meaning |
|---|---|---|
| JWT_MINUTES | 15 | Short-lived access token (1–60; production max 15) |
| PARKSHARE_SESSION_DAYS | 7 | Absolute server session lifetime |
| PARKSHARE_SESSION_IDLE_MINUTES | 1440 | Maximum inactivity between refreshes, bounded by absolute lifetime |
| PARKSHARE_COOKIE_SECURE | false | Requires HTTPS when true; automatically true for HTTPS requests |
| PARKSHARE_DEMO_ENABLED | true | Enables seeded demo credentials; disabled in production |
| PARKSHARE_ENV | development | Production validates secure settings |
| CORS_ORIGINS | local Vite origins | Explicit permitted origins; no wildcard |

Production requires an explicit strong JWT_SECRET, HTTPS, Secure cookies, disabled demos, explicit HTTPS CORS origins (empty for same-origin deployment), and short JWT lifetime. The browser and API should be served from the same HTTPS origin; use the built frontend or a trusted reverse proxy. Do not expose the local demo instance publicly. Production payment processing remains deliberately disabled until a separate integration and review.

Migration 0006 adds auth_sessions and used_refresh_tokens, preserving existing accounts and bookings. Old access tokens do not have a session ID and intentionally require a fresh login. Back up the database before upgrades. The downgrade rejects populated auth session tables. Expired session rows and their replay records are pruned on new sign-ins. API responses have no-store, security headers and sanitized request validation responses.

## Interview explanation

* Why Argon2id for passwords but SHA-256 for refresh secrets? Human passwords have low entropy; randomly generated secrets have 256 bits of entropy and need a cheap indexed lookup/verification.
* Why refresh rotation? A consumed refresh token cannot be exchanged twice; replay revokes all access tied to that session.
* Why both a JWT and a database session? JWTs can be verified cryptographically but a server-held session permits immediate revocation and enforceable expiry. This is deliberately not a stateless API.
* Why cookie rather than sessionStorage? JavaScript cannot read an HttpOnly cookie. Memory-only access tokens reduce persistence of stolen tokens; cookies still require CSRF defenses.
* Why session ID on refresh? Two tabs can share one browser cookie. A stale tab must not silently switch to another user's identity.
* Why role checks on every request? Roles and active status may change; trusting old role claims would allow outdated permissions.

## Remaining deployment work

These are defense-in-depth measures, not a security certification. XSS can still use a logged-in browser; add and test a restrictive CSP and dependency scanning. Browser tabs without Web Locks may race during refresh and must sign in again if replay detection fires. Multi-instance deployment requires shared rate limits (current limiters are process-local), trusted proxy configuration, TLS, backup/restore and monitoring, security review and account recovery/email verification/MFA. Existing demo passwords are public; do not reuse them. Do not put bearer tokens, refresh cookies or secrets into logs, screenshots or Git. 
