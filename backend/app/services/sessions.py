"""Durable refresh-token rotation for ParkShare's same-origin browser client."""
from datetime import timedelta
import hashlib
import hmac
import re
import secrets
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import delete, update

from app.database import utc_now
from app.models import AuthSession, UsedRefreshToken
from app.services.accounts import audit

COOKIE = "parkshare_refresh"
COOKIE_PATH = "/api"
CSRF_HEADER = "X-ParkShare-Session"
EXPECTED_HEADER = "X-ParkShare-Session-Id"
COOKIE_PATTERN = re.compile(r"^([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.[A-Za-z0-9_-]{43}$")
DEMO_EMAILS = {f"{role}@parkshare.example.com" for role in ("driver","owner","manager","guard","admin")}


def user_allowed(user, settings):
    return user is not None and user.active and (settings.demos_allowed or user.email not in DEMO_EMAILS)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def parse_cookie(value):
    match = COOKIE_PATTERN.fullmatch(value or "")
    return match.group(1) if match else None


def new_refresh(sid):
    return f"{sid}.{secrets.token_urlsafe(32)}"


def session_valid(session, now=None):
    now = now or utc_now()
    return session is not None and session.revoked_at is None and session.expires_at > now and session.idle_expires_at > now


def locked_session(db, sid):
    # Same semantics on SQLite and PostgreSQL: only one refresh/revoke may
    # mutate a session at a time. SQLite reserves its writer lock first.
    if db.bind.dialect.name == "sqlite":
        db.execute(update(AuthSession).where(AuthSession.id==sid)
                   .values(refresh_hash=AuthSession.refresh_hash).execution_options(synchronize_session=False))
    return db.get(AuthSession, sid, with_for_update=True, populate_existing=True)


def create_session(db, user, settings):
    now = utc_now()
    # Expired absolute-lifetime sessions cannot authorize anything; remove
    # their replay history via FK cascade to bound retained credential hashes.
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
    sid = str(uuid4())
    raw = new_refresh(sid)
    absolute = now + timedelta(days=settings.session_days)
    session = AuthSession(id=sid, user_id=user.id, refresh_hash=digest(raw),
                          created_at=now, refreshed_at=now, expires_at=absolute,
                          idle_expires_at=min(absolute, now+timedelta(minutes=settings.session_idle_minutes)))
    db.add(session)
    return session, raw


def rotate_session(db, session, old_raw, settings):
    now = utc_now()
    db.add(UsedRefreshToken(token_hash=digest(old_raw), session_id=session.id))
    raw = new_refresh(session.id)
    session.refresh_hash = digest(raw)
    session.refreshed_at = now
    session.idle_expires_at = min(session.expires_at, now+timedelta(minutes=settings.session_idle_minutes))
    return raw


def known_refresh(db, session, raw):
    hashed = digest(raw)
    if hmac.compare_digest(session.refresh_hash, hashed):
        return "current"
    previous = db.get(UsedRefreshToken, hashed)
    if previous and previous.session_id == session.id:
        return "reused"
    return "unknown"


def revoke(db, session, reason):
    if session.revoked_at is None:
        session.revoked_at = utc_now()
        audit(db, session.user_id, reason, session.id)


def check_browser_origin(request, require_header=False):
    # A non-simple custom header cannot be set by a cross-origin HTML form.
    # Browsers can send it only with same-origin access or an approved CORS preflight.
    settings = request.app.state.settings
    origin = request.headers.get("origin")
    same_origin = f"{request.url.scheme}://{request.url.netloc}"
    if origin is not None and origin not in {same_origin, *settings.cors_origins}:
        raise HTTPException(403, "Untrusted browser origin.")
    if require_header and request.headers.get(CSRF_HEADER) != "1":
        raise HTTPException(403, "Session request header required.")


def cookie_secure(request):
    settings = request.app.state.settings
    return settings.cookie_secure or settings.is_production or request.url.scheme == "https"


def set_refresh_cookie(response, request, raw):
    # Session cookie (no persistent Max-Age); server enforces both deadlines.
    response.set_cookie(COOKIE, raw, path=COOKIE_PATH, httponly=True,
                        secure=cookie_secure(request), samesite="strict")


def clear_refresh_cookie(response, request):
    response.delete_cookie(COOKIE, path=COOKIE_PATH, httponly=True,
                           secure=cookie_secure(request), samesite="strict")
