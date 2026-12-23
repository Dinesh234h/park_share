from fastapi import APIRouter
from sqlalchemy import select, func
from app.core.dependencies import AdminUser
from app.database import DB
from app.models import User
from app.schemas.configuration import MarketplaceConfig
from app.services.accounts import audit
from app.services.configuration import read_marketplace_config, save_marketplace_config

router = APIRouter(tags=["Configuration"])


@router.get("/configuration", response_model=MarketplaceConfig)
def configuration(db: DB):
    return read_marketplace_config(db)


@router.put("/admin/configuration", response_model=MarketplaceConfig)
def update_configuration(body: MarketplaceConfig, admin: AdminUser, db: DB):
    save_marketplace_config(db, body, admin.id)
    audit(db, admin.id, "configuration.updated", "marketplace")
    db.commit()
    return body


@router.get("/admin/overview")
def admin_overview(admin: AdminUser, db: DB):
    return {
        "total_users": db.scalar(select(func.count()).select_from(User)),
        "deletion_requests": db.scalar(select(func.count()).select_from(User).where(User.deletion_requested_at.is_not(None))),
    }
