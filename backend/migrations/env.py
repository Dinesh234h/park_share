"""Alembic uses the same database settings as the FastAPI application."""
from alembic import context
from app.core.settings import Settings
from app.database import Base, UTCDateTime, make_database
from app import models  # noqa: F401 -- registers all ORM tables


def include_object(obj, name, type_, reflected, compare_to):
    # This PostgreSQL partial unique index is managed explicitly by revision 0002.
    return not (
        type_ == "index" and reflected and name == "parkshare_one_active_bay"
        and obj.table.name == "bookings"
    )


def render_item(type_, obj, autogen_context):
    # The application normalizes UTC at runtime. The stored DDL type is DateTime.
    if type_ == "type" and isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    return False


def run_migrations(connection):
    # A single transaction also protects adoption of older unversioned schemas.
    with connection.begin():
        if connection.dialect.name == "sqlite":
            # sqlite3 otherwise does not start a transaction for DDL statements.
            connection.exec_driver_sql("BEGIN IMMEDIATE")
        elif connection.dialect.name == "postgresql":
            # Serialize migration runs for ParkShare within this database.
            connection.exec_driver_sql("SELECT pg_advisory_xact_lock(731503619)")
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            compare_type=True,
            render_as_batch=connection.dialect.name == "sqlite",
            include_object=include_object,
            render_item=render_item,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("ParkShare migrations require a live database to validate legacy schemas.")
else:
    supplied = context.config.attributes.get("connection")
    if supplied is not None:
        run_migrations(supplied)
    else:
        engine, _ = make_database(Settings.load().database_url)
        try:
            with engine.connect() as connection:
                run_migrations(connection)
        finally:
            engine.dispose()
