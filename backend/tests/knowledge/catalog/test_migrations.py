from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text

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


def test_populated_catalog_downgrades_with_foreign_keys_enabled(
    tmp_path: Path,
) -> None:
    # Given: a populated source/revision cycle on an FK-enforcing SQLite connection.
    database_path = tmp_path / "catalog.sqlite"
    command.upgrade(_config(database_path), "head")
    engine = create_catalog_engine(database_path)
    with engine.begin() as connection:
        _ = connection.execute(
            text(
                """INSERT INTO knowledge_source (
                source_id, canonical_path, display_name, media_type, extension,
                status, size_bytes, mtime_ns, content_hash, current_revision_id,
                created_at, updated_at
                ) VALUES (
                'source-a', '/guide.txt', 'guide.txt', 'text/plain', '.txt',
                'active', 1, 1, 'hash-a', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )"""
            )
        )
        _ = connection.execute(
            text(
                """INSERT INTO knowledge_revision (
                revision_id, source_id, content_hash, parser_fingerprint,
                pipeline_fingerprint, embedding_fingerprint, extractor_fingerprint,
                status, node_count, triplet_count, created_at
                ) VALUES (
                'revision-a', 'source-a', 'hash-a', 'parser:1', 'pipeline:a',
                'embedding:1', 'extractor:1', 'active', 0, 0, CURRENT_TIMESTAMP
                )"""
            )
        )
        _ = connection.execute(
            text(
                """UPDATE knowledge_source
                SET current_revision_id = 'revision-a'
                WHERE source_id = 'source-a'"""
            )
        )
    config = _config(tmp_path / "unused.sqlite")

    # When: Alembic downgrades and upgrades on that exact connection.
    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        config.attributes["connection"] = connection
        command.downgrade(config, "base")
        downgraded_tables = set(inspect(connection).get_table_names())
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        command.upgrade(config, "head")
        upgraded_tables = set(inspect(connection).get_table_names())

    # Then: tables round-trip and FK enforcement remains enabled.
    engine.dispose()
    assert downgraded_tables.isdisjoint(KNOWLEDGE_TABLES)
    assert upgraded_tables == MIGRATED_TABLES
