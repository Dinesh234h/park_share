from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
import jwt

from app.core.dependencies import CurrentUser
from app.core.security import DUMMY_HASH, create_token, decode_token, verify_password
from app.database import DB, utc_now
from app.models import AuthSession, User
from app.schemas.accounts import Login, Register, Token
from app.services.accounts import audit, create_user, find_user, normalize_email, user_view
from app.services.sessions import (
    COOKIE, EXPECTED_HEADER, DEMO_EMAILS, check_browser_origin, clear_refresh_cookie,
    create_session, known_refresh, locked_session, parse_cookie, revoke, rotate_session,
    session_valid, set_refresh_cookie, user_allowed,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def token_response(user, session, request):
    token, seconds = create_token(user.id, session.id, request.app.state.settings,
                                  min(session.expires_at, session.idle_expires_at))
    return Token(access_token=token, session_id=session.id, expires_in=seconds, user=user_view(user))


def issue(db, user, request, response):
    session, raw = create_session(db, user, request.app.state.settings)
    db.commit()
    set_refresh_cookie(response, request, raw)
    return token_response(user, session, request)


@router.get("/config")
def config(request: Request):
    return {"demo_enabled": request.app.state.settings.demos_allowed}


@router.post("/register", response_model=Token, status_code=201)
def register(body: Register, db: DB, request: Request, response: Response):
    check_browser_origin(request)
    ip = request.client.host if request.client else "unknown"
    request.app.state.registration_limiter.check([(ip, 10)])
    if normalize_email(body.email) in DEMO_EMAILS or find_user(db, body.email):
        raise HTTPException(409, "An account already uses this email address.")
    try:
        user = create_user(db, body.name, body.email, body.password, body.roles)
        audit(db, user.id, "account.registered", user.id)
        return issue(db, user, request, response)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account already uses this email address.") from None


@router.post("/login", response_model=Token)
def login(body: Login, db: DB, request: Request, response: Response):
    check_browser_origin(request)
    settings = request.app.state.settings
    limiter = request.app.state.login_limiter
    ip = request.client.host if request.client else "unknown"
    email_key = f"email:{normalize_email(body.email)}"
    limiter.check([(email_key, settings.login_attempts), (f"ip:{ip}", settings.login_attempts * 10)])
    user = find_user(db, body.email)
    valid = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if not valid or not user_allowed(user, settings):
        raise HTTPException(401, "Invalid email or password.")
    limiter.clear(email_key)
    audit(db, user.id, "account.login", user.id)
    return issue(db, user, request, response)


def invalid_refresh(request, clear=True):
    response = JSONResponse({"detail":"Session expired or invalid. Sign in again."}, status_code=401)
    if clear:
        clear_refresh_cookie(response, request)
    return response


@router.post("/refresh", response_model=Token)
def refresh(db: DB, request: Request, response: Response):
    check_browser_origin(request, require_header=True)
    raw = request.cookies.get(COOKIE)
    sid = parse_cookie(raw)
    expected = request.headers.get(EXPECTED_HEADER)
    if expected and expected != sid:
        # Another tab may have switched accounts. Never refresh a different
        # identity or destroy that tab's cookie when the old tab retries.
        return invalid_refresh(request, clear=False)
    if not sid:
        return invalid_refresh(request)
    ip = request.client.host if request.client else "unknown"
    request.app.state.refresh_limiter.check([(f"ip:{ip}",120),(f"session:{sid}",30)])
    session = locked_session(db, sid)
    if not session_valid(session):
        return invalid_refresh(request)
    status = known_refresh(db, session, raw)
    if status == "reused":
        revoke(db, session, "session.refresh_reused")
        db.commit()
        return invalid_refresh(request)
    if status != "current":
        # A guessed token with a valid-looking session ID must not revoke
        # a legitimate session.
        return invalid_refresh(request)
    user = db.get(User, session.user_id)
    if not user_allowed(user, request.app.state.settings):
        revoke(db, session, "session.account_unavailable")
        db.commit()
        return invalid_refresh(request)
    new = rotate_session(db, session, raw, request.app.state.settings)
    db.commit()
    set_refresh_cookie(response, request, new)
    return token_response(user, session, request)


def bearer_claims(request):
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    try:
        return decode_token(auth[7:], request.app.state.settings)
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        return None


@router.post("/logout", status_code=204)
def logout(db: DB, request: Request):
    check_browser_origin(request, require_header=True)
    raw = request.cookies.get(COOKIE)
    sid = parse_cookie(raw)
    expected = request.headers.get(EXPECTED_HEADER)
    claims = bearer_claims(request)
    # A valid bearer is sufficient to revoke its own session, even if the
    # browser has switched cookies. Otherwise require a known refresh token.
    target = claims[1] if claims and (not expected or expected==claims[1]) else sid if not expected or expected==sid else None
    if target:
        session = locked_session(db, target)
        if session and ((claims and claims==(session.user_id, session.id)) or
                        (raw and sid==session.id and known_refresh(db,session,raw) in ("current","reused"))):
            revoke(db, session, "session.logout")
            db.commit()
    response = Response(status_code=204)
    if not sid or (target == sid and (not expected or expected == sid)):
        clear_refresh_cookie(response, request)
    return response


@router.post("/logout-all", status_code=204)
def logout_all(db: DB, user: CurrentUser, request: Request):
    check_browser_origin(request, require_header=True)
    db.execute(update(AuthSession).where(AuthSession.user_id==user.id,AuthSession.revoked_at.is_(None))
               .values(revoked_at=utc_now()))
    audit(db,user.id,"session.logout_all",user.id)
    db.commit()
    response=Response(status_code=204)
    if parse_cookie(request.cookies.get(COOKIE)) == request.state.auth_session_id:
        clear_refresh_cookie(response,request)
    return response


@router.get("/sessions")
def sessions(db: DB, user: CurrentUser, request: Request):
    now=utc_now()
    rows=db.scalars(select(AuthSession).where(AuthSession.user_id==user.id, AuthSession.revoked_at.is_(None),
                   AuthSession.expires_at>now, AuthSession.idle_expires_at>now)
                   .order_by(AuthSession.created_at.desc()).limit(100))
    return [{"id":s.id,"created_at":s.created_at,"refreshed_at":s.refreshed_at,
             "expires_at":min(s.expires_at,s.idle_expires_at),"current":s.id==request.state.auth_session_id} for s in rows]
