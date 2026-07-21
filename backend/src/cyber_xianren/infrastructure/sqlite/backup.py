"""Consistent SQLite backup and restore operations with atomic publication."""

import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from cyber_xianren.contracts import AppError, ErrorCode


def backup_database(source_path: Path, backup_path: Path) -> None:
    """Create a consistent SQLite Backup API snapshot and publish it atomically."""
    _copy_database(source_path.resolve(), backup_path.resolve())


def restore_database(backup_path: Path, destination_path: Path) -> None:
    """Restore a SQLite backup into a destination database atomically."""
    _copy_database(backup_path.resolve(), destination_path.resolve())


def _copy_database(source_path: Path, destination_path: Path) -> None:
    if not source_path.is_file():
        raise AppError(
            code=ErrorCode.NOT_FOUND,
            message=f"SQLite source does not exist: {source_path.name}",
        )
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = destination_path.with_name(
        f".{destination_path.name}.{uuid4().hex}.tmp"
    )
    try:
        with (
            closing(sqlite3.connect(source_path)) as source_connection,
            closing(sqlite3.connect(temporary_path)) as destination_connection,
        ):
            source_connection.backup(destination_connection)
        _ = temporary_path.replace(destination_path)
    except (OSError, sqlite3.Error) as error:
        temporary_path.unlink(missing_ok=True)
        raise AppError(
            code=ErrorCode.PERSISTENCE_FAILURE,
            message=f"SQLite copy failed: {error}",
            retryable=True,
        ) from error
