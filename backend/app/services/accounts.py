from sqlalchemy import select
from app.models import AuditLog, Role, User
from app.schemas.accounts import UserView
from app.core.security import hash_password


def user_view(user):
    return UserView(
        id=user.id, name=user.name, email=user.email,
        roles=sorted(role.name for role in user.roles),
        kyc_status=user.kyc_status, created_at=user.created_at,
        consent_at=user.consent_at, deletion_requested_at=user.deletion_requested_at,
    )


def normalize_email(email):
    return str(email).lower()


def find_user(db, email):
    return db.scalar(select(User).where(User.email == normalize_email(email)))


def create_user(db, name, email, password, roles):
    user = User(
        name=name, email=normalize_email(email), password_hash=hash_password(password),
        roles=[db.get(Role, name) for name in sorted(roles)],
    )
    db.add(user)
    db.flush()
    return user


def audit(db, actor_id, action, target):
    db.add(AuditLog(actor_id=actor_id, action=action, target=str(target)))
