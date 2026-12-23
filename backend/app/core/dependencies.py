from typing import Annotated
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt

from app.core.security import decode_token
from app.database import DB
from app.models import User

bearer = HTTPBearer(auto_error=False)


def current_user(request: Request, db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    unauthorized = HTTPException(401, "Sign in with a valid access token.", headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    try:
        user_id = decode_token(credentials.credentials, request.app.state.settings)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized from None
    user = db.get(User, user_id)
    if not user or not user.active:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_roles(*allowed):
    def check(user: CurrentUser):
        if not set(allowed).intersection(role.name for role in user.roles):
            raise HTTPException(403, "Your account does not have permission for this action.")
        return user
    return check


AdminUser = Annotated[User, Depends(require_roles("admin"))]
