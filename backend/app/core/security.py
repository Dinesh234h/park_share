import secrets
from datetime import timedelta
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


def create_token(user_id, settings):
    now = utc_now()
    return jwt.encode({
        "sub": str(user_id), "iss": ISSUER,
        "iat": now, "exp": now + timedelta(minutes=settings.jwt_minutes),
        "jti": secrets.token_urlsafe(16),
    }, settings.jwt_secret, algorithm="HS256")


def decode_token(token, settings):
    data = jwt.decode(
        token, settings.jwt_secret, algorithms=["HS256"], issuer=ISSUER,
        options={"require": ["sub", "iat", "exp", "iss", "jti"]},
    )
    user_id = int(data["sub"])
    if user_id <= 0:
        raise ValueError("Invalid subject")
    return user_id
