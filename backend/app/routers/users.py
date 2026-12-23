from fastapi import APIRouter, HTTPException
from app.core.dependencies import CurrentUser
from app.database import DB, utc_now
from app.models import Role
from app.schemas.accounts import AddRoles, UpdateProfile, UserView
from app.services.accounts import audit, user_view

router = APIRouter(prefix="/users", tags=["Accounts"])


@router.get("/me", response_model=UserView)
def me(user: CurrentUser):
    return user_view(user)


@router.patch("/me", response_model=UserView)
def update_me(body: UpdateProfile, user: CurrentUser, db: DB):
    user.name = body.name
    audit(db, user.id, "account.profile_updated", user.id)
    db.commit()
    return user_view(user)


@router.post("/me/roles", response_model=UserView)
def add_roles(body: AddRoles, user: CurrentUser, db: DB):
    # Gate staff and system admins must not turn their restricted accounts into marketplace accounts.
    existing = {role.name for role in user.roles}
    if existing.intersection({"guard", "admin"}):
        raise HTTPException(403, "Staff accounts cannot add marketplace roles.")
    for name in sorted(body.roles - existing):
        user.roles.append(db.get(Role, name))
    audit(db, user.id, "account.roles_added", user.id)
    db.commit()
    return user_view(user)


@router.post("/me/deletion-request", response_model=UserView)
def request_deletion(user: CurrentUser, db: DB):
    if user.deletion_requested_at is None:
        user.deletion_requested_at = utc_now()
        audit(db, user.id, "account.deletion_requested", user.id)
        db.commit()
    return user_view(user)
