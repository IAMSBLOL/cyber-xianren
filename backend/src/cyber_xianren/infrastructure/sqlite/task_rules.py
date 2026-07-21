"""Task transition validation and mutation error mapping."""

from typing import Never

from sqlalchemy.ext.asyncio import AsyncSession

from cyber_xianren.contracts import (
    AppError,
    ErrorCode,
    TaskId,
    TaskStatus,
    TaskTransition,
)
from cyber_xianren.infrastructure.sqlite.models import TaskRow


def validate_transition(request: TaskTransition, current: TaskRow) -> None:
    """Validate one worker-owned transition against the persisted row."""
    if current.status != request.expected_status.value:
        raise AppError(
            code=ErrorCode.INVALID_STATE,
            message=f"Task status changed before transition: {request.task_id}",
        )
    if request.expected_status is not TaskStatus.RUNNING:
        raise AppError(
            code=ErrorCode.INVALID_STATE,
            message="Only running tasks support worker transitions",
        )
    if current.worker_id != request.worker_id:
        raise lease_lost(request.task_id)
    match request.target_status:
        case TaskStatus.PENDING:
            if (
                request.failure is None
                or not request.failure.retryable
                or current.attempt >= current.max_attempts
            ):
                raise AppError(
                    code=ErrorCode.INVALID_STATE,
                    message="Task retry is not allowed",
                )
        case TaskStatus.FAILED:
            if request.failure is None:
                raise AppError(
                    code=ErrorCode.INVALID_STATE,
                    message="Failed task requires failure details",
                )
        case TaskStatus.PAUSED | TaskStatus.SUCCEEDED | TaskStatus.CANCELLED:
            pass
        case TaskStatus.RUNNING:
            raise AppError(
                code=ErrorCode.INVALID_STATE,
                message="Transition target must change task state",
            )


async def raise_mutation_error(session: AsyncSession, task_id: TaskId) -> Never:
    """Raise the stable missing-task or lost-lease mutation error."""
    row = await session.get(TaskRow, task_id)
    if row is None:
        raise task_not_found(task_id)
    raise lease_lost(task_id)


def task_not_found(task_id: TaskId) -> AppError:
    """Create the stable task-not-found error."""
    return AppError(code=ErrorCode.NOT_FOUND, message=f"Task not found: {task_id}")


def lease_lost(task_id: TaskId) -> AppError:
    """Create the stable task-lease-lost error."""
    return AppError(code=ErrorCode.LEASE_LOST, message=f"Task lease lost: {task_id}")
