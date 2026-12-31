import secrets
from datetime import timedelta
from uuid import UUID
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
import jwt

from app.database import utc_now

# Argon2id default parameters are suitable for ordinary development machines.
hasher = PasswordHasher()
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))
ISSUER = "parkshare"


def hash_password(password):
    return hasher.hash(password)


def verify_password(password, digest):
    try:
        return hasher.verify(digest, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


AUDIENCE = "parkshare-api"


def create_token(user_id, session_id, settings, deadline):
    now = utc_now()
    expiry = min(now + timedelta(minutes=settings.jwt_minutes), deadline)
    token = jwt.encode({
        "sub": str(user_id), "iss": ISSUER, "aud": AUDIENCE, "typ": "access",
        "sid": session_id, "iat": now, "exp": expiry,
        "jti": secrets.token_urlsafe(16),
    }, settings.jwt_secret, algorithm="HS256")
    return token, max(0, int((expiry-now).total_seconds()))


def decode_token(token, settings):
    data = jwt.decode(
        token, settings.jwt_secret, algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE,
        options={"require": ["sub", "iat", "exp", "iss", "aud", "jti", "sid", "typ"]},
    )
    user_id = int(data["sub"])
    sid = str(UUID(data["sid"]))
    if user_id <= 0 or sid != data["sid"] or data["typ"] != "access":
        raise ValueError("Invalid access claims")
    return user_id, sid
