from fastapi import APIRouter, HTTPException, Request
from sqlalchemy.exc import IntegrityError

from app.core.security import DUMMY_HASH, create_token, verify_password
from app.database import DB
from app.schemas.accounts import Login, Register, Token
from app.services.accounts import audit, create_user, find_user, normalize_email, user_view

router = APIRouter(prefix="/auth", tags=["Authentication"])


def token_response(user, request):
    settings = request.app.state.settings
    return Token(access_token=create_token(user.id, settings), expires_in=settings.jwt_minutes * 60, user=user_view(user))


@router.post("/register", response_model=Token, status_code=201)
def register(body: Register, db: DB, request: Request):
    ip = request.client.host if request.client else "unknown"
    request.app.state.registration_limiter.check([(ip, 10)])
    if find_user(db, body.email):
        raise HTTPException(409, "An account already uses this email address.")
    try:
        user = create_user(db, body.name, body.email, body.password, body.roles)
        audit(db, user.id, "account.registered", user.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account already uses this email address.") from None
    return token_response(user, request)


@router.post("/login", response_model=Token)
def login(body: Login, db: DB, request: Request):
    settings = request.app.state.settings
    limiter = request.app.state.login_limiter
    ip = request.client.host if request.client else "unknown"
    email_key = f"email:{normalize_email(body.email)}"
    limiter.check([(email_key, settings.login_attempts), (f"ip:{ip}", settings.login_attempts * 10)])
    user = find_user(db, body.email)
    valid = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if not user or not valid or not user.active:
        raise HTTPException(401, "Invalid email or password.")
    limiter.clear(email_key)
    audit(db, user.id, "account.login", user.id)
    db.commit()
    return token_response(user, request)
