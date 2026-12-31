"""Shared migration entry point for the API and local setup scripts."""
from pathlib import Path

from alembic import command
from alembic.config import Config

BACKEND_DIR = Path(__file__).resolve().parents[2]


def migration_config():
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    # Resolve independently of the process's current working directory.
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations").replace("%", "%%"))
    return config


def upgrade_database(engine):
    """Upgrade in place; legacy adoption is validated by revision 0001."""
    with engine.connect() as connection:
        config = migration_config()
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
