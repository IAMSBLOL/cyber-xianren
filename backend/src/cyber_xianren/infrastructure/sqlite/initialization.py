"""Fixed local database paths and idempotent startup initialization."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from anyio import to_thread

from cyber_xianren.infrastructure.sqlite.checkpoint import (
    SqliteCheckpointFactory,
)
from cyber_xianren.infrastructure.sqlite.migrations import migrate_app_database

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class LocalDatabasePaths:
    """Server-generated locations for application and checkpoint state."""

    app_database: Path
    checkpoint_database: Path

    @classmethod
    def from_root(cls, root: Path) -> LocalDatabasePaths:
        """Build fixed database paths beneath one configured local root."""
        resolved_root = root.resolve(strict=False)
        return cls(
            app_database=resolved_root / "app.db",
            checkpoint_database=resolved_root / "checkpoints.db",
        )


async def initialize_sqlite_databases(root: Path) -> LocalDatabasePaths:
    """Migrate app state and initialize LangGraph checkpoint tables."""
    paths = LocalDatabasePaths.from_root(root)
    await to_thread.run_sync(migrate_app_database, paths.app_database)
    async with SqliteCheckpointFactory(paths.checkpoint_database).open():
        pass
    return paths
