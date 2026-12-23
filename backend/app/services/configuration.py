from app.models import Configuration, Role
from app.models.accounts import ROLE_NAMES
from app.schemas.configuration import MarketplaceConfig


def initialize_database(engine, session_factory):
    from app.database import Base
    Base.metadata.create_all(engine)
    if engine.dialect.name == "postgresql":
        from pathlib import Path
        sql=(Path(__file__).resolve().parents[2] / "migrations" / "001_postgres_reservations.sql").read_text()
        with engine.begin() as conn:
            conn.exec_driver_sql(sql)
    with session_factory() as db:
        for role in ROLE_NAMES:
            if not db.get(Role, role):
                db.add(Role(name=role))
        if not db.get(Configuration, "marketplace"):
            db.add(Configuration(key="marketplace", value=MarketplaceConfig().model_dump()))
        db.commit()


def read_marketplace_config(db):
    return MarketplaceConfig.model_validate(db.get(Configuration, "marketplace").value)


def save_marketplace_config(db, value, actor_id):
    row = db.get(Configuration, "marketplace")
    row.value = value.model_dump()
    row.updated_by = actor_id
