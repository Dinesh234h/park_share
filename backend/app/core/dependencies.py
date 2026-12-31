from typing import Annotated
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt

from app.core.security import decode_token
from app.database import DB, utc_now
from app.models import User,AuthSession
from sqlalchemy import select
from app.services.sessions import user_allowed

bearer = HTTPBearer(auto_error=False)


def current_user(request: Request, db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    unauthorized = HTTPException(401, "Sign in with a valid access token.", headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    try:
        user_id, sid = decode_token(credentials.credentials, request.app.state.settings)
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        raise unauthorized from None
    now=utc_now()
    # Join the session check with the user read; role loading remains
    # unchanged and no per-object query growth is introduced.
    user=db.scalar(select(User).join(AuthSession,AuthSession.user_id==User.id).where(
        User.id==user_id, User.active.is_(True), AuthSession.id==sid, AuthSession.revoked_at.is_(None),
        AuthSession.expires_at>now, AuthSession.idle_expires_at>now))
    if not user_allowed(user, request.app.state.settings):
        raise unauthorized
    request.state.auth_session_id=sid
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_roles(*allowed):
    def check(user: CurrentUser):
        if not set(allowed).intersection(role.name for role in user.roles):
            raise HTTPException(403, "Your account does not have permission for this action.")
        return user
    return check


AdminUser = Annotated[User, Depends(require_roles("admin"))]
