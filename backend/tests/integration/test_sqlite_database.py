from __future__ import annotations

from typing import TYPE_CHECKING, final

import anyio
from alembic.migration import MigrationContext
from sqlalchemy import Integer, String, column, create_engine, inspect, select, table
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from cyber_xianren.infrastructure.sqlite import (
    backup_database,
    create_sqlite_engine,
    migrate_app_database,
    restore_database,
)

if TYPE_CHECKING:
    from pathlib import Path


class _Base(DeclarativeBase):
    pass


@final
class RestartMarker(_Base):
    __tablename__: str = "restart_marker"

    value: Mapped[str] = mapped_column(String, primary_key=True)


@final
class BackupMarker(_Base):
    __tablename__: str = "backup_marker"

    value: Mapped[str] = mapped_column(String, primary_key=True)


def test_empty_database_migrates_and_repeated_upgrade_preserves_data(
    tmp_path: Path,
) -> None:
    # Given: an empty application database path.
    database_path = tmp_path / "app.db"

    # When: migrations run, application data is added, and migrations run again.
    migrate_app_database(database_path)
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    _Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(RestartMarker(value="kept"))
        session.commit()
    migrate_app_database(database_path)

    # Then: the schema is current and existing data remains readable.
    with engine.connect() as connection:
        revision = MigrationContext.configure(connection).get_current_revision()
        marker = connection.execute(select(RestartMarker.value)).scalar_one()
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert revision == "0001_initial"
    assert marker == "kept"
    assert {"tasks", "agent_events"} <= tables


def test_async_engine_enables_required_sqlite_pragmas(tmp_path: Path) -> None:
    # Given: a migrated application database.
    database_path = tmp_path / "app.db"
    migrate_app_database(database_path)

    async def inspect_pragmas() -> tuple[str, int, int, int]:
        # When: a connection is opened through the infrastructure engine.
        engine = create_sqlite_engine(database_path)
        journal_mode_column = column("journal_mode", String)
        timeout_column = column("timeout", Integer)
        foreign_keys_column = column("foreign_keys", Integer)
        synchronous_column = column("synchronous", Integer)
        async with engine.connect() as connection:
            journal_mode = (
                await connection.execute(
                    select(journal_mode_column).select_from(
                        table("pragma_journal_mode")
                    )
                )
            ).scalar_one()
            busy_timeout = (
                await connection.execute(
                    select(timeout_column).select_from(table("pragma_busy_timeout"))
                )
            ).scalar_one()
            foreign_keys = (
                await connection.execute(
                    select(foreign_keys_column).select_from(
                        table("pragma_foreign_keys")
                    )
                )
            ).scalar_one()
            synchronous = (
                await connection.execute(
                    select(synchronous_column).select_from(table("pragma_synchronous"))
                )
            ).scalar_one()
        await engine.dispose()
        return journal_mode, busy_timeout, foreign_keys, synchronous

    # Then: every required connection setting is active.
    assert anyio.run(inspect_pragmas) == ("wal", 5000, 1, 1)


def test_backup_api_creates_a_restorable_consistent_copy(tmp_path: Path) -> None:
    # Given: a migrated database containing committed application data.
    database_path = tmp_path / "app.db"
    backup_path = tmp_path / "backups" / "app.db"
    restored_path = tmp_path / "restored" / "app.db"
    migrate_app_database(database_path)
    source_engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    _Base.metadata.create_all(source_engine)
    with Session(source_engine) as session:
        session.add(BackupMarker(value="restored"))
        session.commit()
    source_engine.dispose()

    # When: the SQLite Backup API snapshot is restored into a new database.
    backup_database(database_path, backup_path)
    restore_database(backup_path, restored_path)

    # Then: the restored database contains a consistent readable copy.
    restored_engine = create_engine(f"sqlite:///{restored_path.as_posix()}")
    integrity_column = column("integrity_check", String)
    with restored_engine.connect() as connection:
        marker = connection.execute(select(BackupMarker.value)).scalar_one()
        integrity = connection.execute(
            select(integrity_column).select_from(table("pragma_integrity_check"))
        ).scalar_one()
    restored_engine.dispose()
    assert marker == "restored"
    assert integrity == "ok"
