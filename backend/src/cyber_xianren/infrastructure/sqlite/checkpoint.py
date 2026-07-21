"""Managed LangGraph checkpoint persistence backed by local SQLite."""

from collections.abc import AsyncGenerator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path
from sqlite3 import Error as SqliteError

from aiosqlite import Connection
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from cyber_xianren.contracts import AppError, ErrorCode
from cyber_xianren.infrastructure.sqlite.database import SQLITE_BUSY_TIMEOUT_MS


class SqliteCheckpointFactory:
    """Open configured, initialized LangGraph SQLite checkpoint savers."""

    def __init__(self, database_path: Path) -> None:
        """Configure the server-owned checkpoint database path."""
        self._database_path: Path = database_path.resolve(strict=False)

    def open(self) -> AbstractAsyncContextManager[AsyncSqliteSaver]:
        """Open a saver whose connection closes at context exit."""
        return self._open()

    @asynccontextmanager
    async def _open(self) -> AsyncGenerator[AsyncSqliteSaver]:
        try:
            self._database_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise AppError(
                code=ErrorCode.CHECKPOINT_FAILURE,
                message=f"Checkpoint database operation failed: {error}",
            ) from error
        async with AsyncSqliteSaver.from_conn_string(str(self._database_path)) as saver:
            try:
                await _configure_checkpoint_connection(saver.conn)
                await saver.setup()
            except (OSError, SqliteError, ValueError) as error:
                raise AppError(
                    code=ErrorCode.CHECKPOINT_FAILURE,
                    message=f"Checkpoint database operation failed: {error}",
                ) from error
            yield saver


async def _configure_checkpoint_connection(connection: Connection) -> None:
    statements = (
        f"PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS}",
        "PRAGMA foreign_keys=ON",
        "PRAGMA synchronous=NORMAL",
    )
    for statement in statements:
        cursor = await connection.execute(statement)
        await cursor.close()
