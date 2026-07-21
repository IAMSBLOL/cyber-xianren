"""Bounded retry for transient SQLite busy errors."""

from collections.abc import Awaitable, Callable
from typing import Final, TypeVar

import anyio
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from cyber_xianren.contracts import AppError, ErrorCode

T = TypeVar("T")
BUSY_RETRY_DELAYS: Final = (0.01, 0.05, 0.2)


async def run_with_busy_retry(operation: Callable[[], Awaitable[T]]) -> T:
    """Run a database operation with a bounded SQLite busy backoff."""
    for attempt in range(len(BUSY_RETRY_DELAYS) + 1):
        try:
            return await operation()
        except OperationalError as error:
            if not _is_busy_error(error) or attempt == len(BUSY_RETRY_DELAYS):
                raise AppError(
                    code=ErrorCode.PERSISTENCE_FAILURE,
                    message=f"SQLite operation failed: {error}",
                    retryable=_is_busy_error(error),
                ) from error
            await anyio.sleep(BUSY_RETRY_DELAYS[attempt])
        except SQLAlchemyError as error:
            raise AppError(
                code=ErrorCode.PERSISTENCE_FAILURE,
                message=f"Persistence operation failed: {error}",
            ) from error
    raise AppError(
        code=ErrorCode.PERSISTENCE_FAILURE,
        message="SQLite busy retry exhausted",
        retryable=True,
    )


def _is_busy_error(error: OperationalError) -> bool:
    message = str(error).lower()
    return "locked" in message or "busy" in message
