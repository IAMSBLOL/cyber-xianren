"""SQLite persistence, migration, backup, and checkpoint adapters."""

from cyber_xianren.infrastructure.sqlite.backup import (
    backup_database,
    restore_database,
)
from cyber_xianren.infrastructure.sqlite.checkpoint import SqliteCheckpointFactory
from cyber_xianren.infrastructure.sqlite.database import create_sqlite_engine
from cyber_xianren.infrastructure.sqlite.event_repository import SqliteEventRepository
from cyber_xianren.infrastructure.sqlite.initialization import (
    LocalDatabasePaths,
    initialize_sqlite_databases,
)
from cyber_xianren.infrastructure.sqlite.migrations import migrate_app_database
from cyber_xianren.infrastructure.sqlite.task_repository import SqliteTaskRepository

__all__ = [
    "LocalDatabasePaths",
    "SqliteCheckpointFactory",
    "SqliteEventRepository",
    "SqliteTaskRepository",
    "backup_database",
    "create_sqlite_engine",
    "initialize_sqlite_databases",
    "migrate_app_database",
    "restore_database",
]
