"""Programmatic Alembic migration entry point for the application database."""

from pathlib import Path
from typing import Final

from alembic import command
from alembic.config import Config

MIGRATIONS_PATH: Final = Path(__file__).with_name("alembic")


def migrate_app_database(database_path: Path) -> None:
    """Upgrade one application SQLite database to the latest schema revision."""
    resolved_path = database_path.resolve()
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_PATH))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{resolved_path.as_posix()}")
    command.upgrade(config, "head")
