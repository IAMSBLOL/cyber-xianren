from __future__ import annotations

from typing import TYPE_CHECKING

import anyio
import pytest
from sqlalchemy import create_engine, inspect

from cyber_xianren.infrastructure.sqlite import (
    LocalDatabasePaths,
    SqliteCheckpointFactory,
    initialize_sqlite_databases,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_initialization_creates_app_and_checkpoint_databases(tmp_path: Path) -> None:
    # Given: an empty local state root with fixed server-owned database names.
    expected_paths = LocalDatabasePaths.from_root(tmp_path)
    assert expected_paths.app_database == (tmp_path / "app.db").resolve()
    assert expected_paths.checkpoint_database == (tmp_path / "checkpoints.db").resolve()

    async def scenario() -> LocalDatabasePaths:
        # When: local database initialization is safely repeated.
        first = await initialize_sqlite_databases(tmp_path)
        second = await initialize_sqlite_databases(tmp_path)
        assert first == second
        async with SqliteCheckpointFactory(second.checkpoint_database).open() as saver:
            cursor = await saver.conn.execute("SELECT 1")
            await cursor.close()
        return second

    paths = anyio.run(scenario)

    # Then: both durable schemas exist at their fixed local paths.
    app_engine = create_engine(f"sqlite:///{paths.app_database.as_posix()}")
    checkpoint_engine = create_engine(
        f"sqlite:///{paths.checkpoint_database.as_posix()}"
    )
    app_tables = set(inspect(app_engine).get_table_names())
    checkpoint_tables = set(inspect(checkpoint_engine).get_table_names())
    app_engine.dispose()
    checkpoint_engine.dispose()
    assert {"tasks", "agent_events"} <= app_tables
    assert {"checkpoints", "writes"} <= checkpoint_tables


def test_checkpoint_factory_closes_its_managed_connection(tmp_path: Path) -> None:
    # Given: a checkpoint factory backed by a new local SQLite file.
    factory = SqliteCheckpointFactory(tmp_path / "checkpoints.db")

    async def scenario() -> bool:
        # When: the managed saver is opened, initialized, and exited.
        async with factory.open() as saver:
            await saver.setup()
            cursor = await saver.conn.execute("SELECT 1")
            await cursor.close()
        with pytest.raises(ValueError, match="no active connection"):
            _ = await saver.conn.execute("SELECT 1")
        caller_message = "caller failure"
        with pytest.raises(ValueError, match=caller_message):
            async with factory.open():
                raise ValueError(caller_message)
        return True

    # Then: the caller receives a ready saver without leaking its connection.
    assert anyio.run(scenario)
