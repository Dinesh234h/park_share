"""Exercise versioned, legacy and incompatible schemas on both configured engines."""
from pathlib import Path
from importlib import import_module

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory

from app.database import Base, make_database
from app.models import Booking, Configuration, Role
from app.models.accounts import ROLE_NAMES
from app.schemas.configuration import MarketplaceConfig
from app.services.configuration import initialize_database
from app.services.migrations import migration_config, upgrade_database
from scripts.seed_demo import seed


def current_revision(engine):
    with engine.connect() as conn:
        return MigrationContext.configure(conn).get_current_revision()


def snapshot(engine):
    """Full row contents, including identifiers and credentials, stay private in tests."""
    with engine.connect() as conn:
        return {
            table.name: [
                dict(row) for row in conn.execute(
                    sa.select(table).order_by(*table.primary_key.columns)
                ).mappings()
            ]
            for table in Base.metadata.sorted_tables if table.name in sa.inspect(conn).get_table_names()
        }


def test_fresh_database_migration(database_url):
    engine, sessions = make_database(database_url)
    try:
        initialize_database(engine, sessions)
        head = ScriptDirectory.from_config(migration_config()).get_current_head()
        assert current_revision(engine) == head
        assert set(sa.inspect(engine).get_table_names()) == set(Base.metadata.tables) | {"alembic_version"}
        with sessions() as db:
            seed(db)
        before = snapshot(engine)
        initialize_database(engine, sessions)
        assert snapshot(engine) == before
        # Current model metadata and the migration-built schema should agree.
        with engine.connect() as conn:
            config = migration_config()
            config.attributes["connection"] = conn
            command.check(config)
        # Revisions after the baseline can be reversed and reapplied without touching bookings.
        with engine.connect() as conn:
            config = migration_config()
            config.attributes["connection"] = conn
            command.downgrade(config, "0001_initial_schema")
        assert current_revision(engine) == "0001_initial_schema"
        assert snapshot(engine) == {k:v for k,v in before.items() if k not in {"gateway_orders","auth_sessions","used_refresh_tokens","notifications"}}
        upgrade_database(engine)
        assert current_revision(engine) == head
        assert snapshot(engine) == before
        assert len(before["users"]) == 5
        assert before["bookings"] and before["ledger"]
        if engine.dialect.name == "postgresql":
            with engine.connect() as conn:
                assert conn.scalar(sa.text("SELECT count(*) FROM pg_constraint "
                                           "WHERE conrelid='bookings'::regclass "
                                           "AND conname='parkshare_no_overlap' AND contype='x'")) == 1
                assert conn.scalar(sa.text("SELECT count(*) FROM pg_indexes WHERE "
                                           "tablename='bookings' AND indexname='parkshare_one_active_bay'")) == 1
    finally:
        engine.dispose()


@pytest.mark.parametrize("existing_pg_constraints", [False, True])
def test_adopts_legacy_database_without_losing_rows(database_url, existing_pg_constraints):
    engine, sessions = make_database(database_url)
    try:
        if existing_pg_constraints and engine.dialect.name != "postgresql":
            pytest.skip("Legacy PostgreSQL constraints apply only to PostgreSQL")
        # Simulate the exact unversioned schema created by releases before Alembic.
        import_module("migrations.versions.0001_initial_schema").baseline_metadata().create_all(engine)
        if existing_pg_constraints:
            legacy_sql = Path(__file__).resolve().parents[1] / "migrations" / "001_postgres_reservations.sql"
            with engine.begin() as conn:
                conn.exec_driver_sql(legacy_sql.read_text())
        with sessions() as db:
            for role in ROLE_NAMES:
                db.add(Role(name=role))
            db.add(Configuration(key="marketplace", value=MarketplaceConfig(commission_bps=1700).model_dump()))
            db.commit()
            seed(db)
        assert current_revision(engine) is None
        before = snapshot(engine)
        # Migrate as the real API/local launcher will.
        initialize_database(engine, sessions)
        assert current_revision(engine) == ScriptDirectory.from_config(migration_config()).get_current_head()
        assert snapshot(engine) == before | {"gateway_orders": [],"auth_sessions": [],"used_refresh_tokens": [],"notifications": []}
        # Repeated upgrades do not change either existing rows or policy settings.
        initialize_database(engine, sessions)
        assert snapshot(engine) == before | {"gateway_orders": [],"auth_sessions": [],"used_refresh_tokens": [],"notifications": []}
        with sessions() as db:
            assert db.get(Configuration, "marketplace").value["commission_bps"] == 1700
            assert db.scalar(sa.select(sa.func.count()).select_from(Booking)) == 3
    finally:
        engine.dispose()


def test_rejects_partial_legacy_schema_without_changes(database_url):
    engine, _ = make_database(database_url)
    try:
        Role.__table__.create(engine)
        with engine.begin() as conn:
            conn.execute(Role.__table__.insert().values(name="driver"))
        with pytest.raises(RuntimeError, match="does not match the ParkShare baseline"):
            upgrade_database(engine)
        assert set(sa.inspect(engine).get_table_names()) == {"roles"}
        with engine.connect() as conn:
            assert conn.scalar(sa.select(Role.__table__.c.name)) == "driver"
        assert current_revision(engine) is None
    finally:
        engine.dispose()


def test_rejects_drifted_legacy_schema_without_changes(database_url):
    engine, sessions = make_database(database_url)
    try:
        import_module("migrations.versions.0001_initial_schema").baseline_metadata().create_all(engine)
        with sessions() as db:
            for role in ROLE_NAMES:
                db.add(Role(name=role))
            db.commit()
        before = snapshot(engine)
        with engine.begin() as conn:
            conn.exec_driver_sql("DROP INDEX ix_users_email")
        with pytest.raises(RuntimeError, match="schema differs from the ParkShare baseline"):
            upgrade_database(engine)
        assert snapshot(engine) == before
        assert current_revision(engine) is None
        assert "ix_users_email" not in {i["name"] for i in sa.inspect(engine).get_indexes("users")}
    finally:
        engine.dispose()
