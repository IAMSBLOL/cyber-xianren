# ruff: noqa: INP001

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from cyber_xianren.knowledge.catalog.database import create_catalog_engine

KNOWLEDGE_TABLES = {
    "index_generation",
    "ingestion_run",
    "knowledge_entity",
    "knowledge_node",
    "knowledge_relation",
    "knowledge_revision",
    "knowledge_source",
}
MIGRATED_TABLES = KNOWLEDGE_TABLES | {"alembic_version"}


def _config(database_path: Path) -> Config:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path.as_posix()}")
    return config


def _table_names(database_path: Path) -> set[str]:
    engine = create_catalog_engine(database_path)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_catalog_migration_creates_required_tables(tmp_path: Path) -> None:
    # Given: an empty temporary SQLite database.
    database_path = tmp_path / "catalog.sqlite"

    # When: Alembic upgrades the database to head.
    command.upgrade(_config(database_path), "head")

    # Then: the schema contains exactly the catalog and Alembic tables.
    assert _table_names(database_path) == MIGRATED_TABLES


def test_catalog_migration_round_trips_down_and_up(tmp_path: Path) -> None:
    # Given: a catalog upgraded to the current migration head.
    database_path = tmp_path / "catalog.sqlite"
    config = _config(database_path)
    command.upgrade(config, "head")

    # When: the catalog is downgraded to base and upgraded again.
    command.downgrade(config, "base")
    downgraded_tables = _table_names(database_path)
    command.upgrade(config, "head")

    # Then: all knowledge tables were removed and the exact schema is restored.
    assert downgraded_tables.isdisjoint(KNOWLEDGE_TABLES)
    assert _table_names(database_path) == MIGRATED_TABLES
