"""SQLAlchemy implementation of the frozen durable task repository."""

from datetime import UTC, datetime

from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from cyber_xianren.contracts import (
    AppError,
    ErrorCode,
    RecoverableTaskQuery,
    TaskClaimRequest,
    TaskCreateRequest,
    TaskId,
    TaskLeaseRenewal,
    TaskRecord,
    TaskStatus,
    TaskTransition,
)
from cyber_xianren.infrastructure.sqlite.models import TaskRow
from cyber_xianren.infrastructure.sqlite.retry import run_with_busy_retry
from cyber_xianren.infrastructure.sqlite.task_codec import (
    datetime_to_storage,
    duration_to_microseconds,
    task_row_to_record,
)
from cyber_xianren.infrastructure.sqlite.task_rules import (
    raise_mutation_error,
    task_not_found,
    validate_transition,
)


class SqliteTaskRepository:
    """Persist task state through short atomic SQLAlchemy transactions."""

    def __init__(self, engine: AsyncEngine) -> None:
        """Configure sessions for one initialized application database."""
        self._sessions: async_sessionmaker[AsyncSession] = async_sessionmaker(
            engine,
            expire_on_commit=False,
        )

    async def create(self, request: TaskCreateRequest) -> TaskRecord:
        """Create one pending durable task."""

        async def operation() -> TaskRecord:
            async with self._sessions.begin() as session:
                row = TaskRow(
                    task_id=request.task_id,
                    kind=request.kind.value,
                    status=TaskStatus.PENDING.value,
                    input_json=request.input_json,
                    max_attempts=request.retry_policy.max_attempts,
                    initial_backoff_us=duration_to_microseconds(
                        request.retry_policy.initial_backoff
                    ),
                    maximum_backoff_us=duration_to_microseconds(
                        request.retry_policy.maximum_backoff
                    ),
                    attempt=0,
                    created_at=datetime_to_storage(request.created_at),
                    updated_at=datetime_to_storage(request.created_at),
                    worker_id=None,
                    lease_expires_at=None,
                    cancellation_requested_at=None,
                    result_json=None,
                    failure_code=None,
                    failure_message=None,
                    failure_retryable=None,
                )
                session.add(row)
                try:
                    await session.flush()
                except IntegrityError as error:
                    raise AppError(
                        code=ErrorCode.CONFLICT,
                        message=f"Task already exists: {request.task_id}",
                    ) from error
                return task_row_to_record(row)

        return await run_with_busy_retry(operation)

    async def get(self, task_id: TaskId) -> TaskRecord | None:
        """Return one durable task when present."""

        async def operation() -> TaskRecord | None:
            async with self._sessions() as session:
                row = await session.get(TaskRow, task_id)
                return task_row_to_record(row) if row is not None else None

        return await run_with_busy_retry(operation)

    async def claim_next(self, request: TaskClaimRequest) -> TaskRecord | None:
        """Atomically claim the oldest runnable task."""
        claimed_at = datetime_to_storage(request.claimed_at)
        expires_at = datetime_to_storage(request.claimed_at + request.lease_duration)
        eligible = or_(
            and_(
                TaskRow.status == TaskStatus.PENDING.value,
                TaskRow.cancellation_requested_at.is_(None),
            ),
            and_(
                TaskRow.status == TaskStatus.RUNNING.value,
                TaskRow.lease_expires_at <= claimed_at,
            ),
        )

        async def operation() -> TaskRecord | None:
            async with self._sessions.begin() as session:
                candidate = (
                    select(TaskRow.task_id)
                    .where(eligible)
                    .order_by(TaskRow.created_at, TaskRow.task_id)
                    .limit(1)
                    .scalar_subquery()
                )
                statement = (
                    update(TaskRow)
                    .where(TaskRow.task_id == candidate, eligible)
                    .values(
                        status=TaskStatus.RUNNING.value,
                        worker_id=request.worker_id,
                        lease_expires_at=expires_at,
                        attempt=TaskRow.attempt + 1,
                        updated_at=claimed_at,
                    )
                    .returning(TaskRow)
                )
                row = (await session.execute(statement)).scalar_one_or_none()
                return task_row_to_record(row) if row is not None else None

        return await run_with_busy_retry(operation)

    async def renew_lease(self, request: TaskLeaseRenewal) -> TaskRecord:
        """Renew a live lease only for its current owner."""
        renewed_at = datetime_to_storage(request.renewed_at)
        expires_at = datetime_to_storage(request.renewed_at + request.lease_duration)

        async def operation() -> TaskRecord:
            async with self._sessions.begin() as session:
                statement = (
                    update(TaskRow)
                    .where(
                        TaskRow.task_id == request.task_id,
                        TaskRow.status == TaskStatus.RUNNING.value,
                        TaskRow.worker_id == request.worker_id,
                        TaskRow.lease_expires_at > renewed_at,
                    )
                    .values(lease_expires_at=expires_at, updated_at=renewed_at)
                    .returning(TaskRow)
                )
                row = (await session.execute(statement)).scalar_one_or_none()
                if row is None:
                    await raise_mutation_error(session, request.task_id)
                return task_row_to_record(row)

        return await run_with_busy_retry(operation)

    async def transition(self, request: TaskTransition) -> TaskRecord:
        """Apply a lease-owned compare-and-set lifecycle transition."""
        transitioned_at = datetime_to_storage(request.transitioned_at)

        async def operation() -> TaskRecord:
            async with self._sessions.begin() as session:
                current = await session.get(TaskRow, request.task_id)
                if current is None:
                    raise task_not_found(request.task_id)
                validate_transition(request, current)
                failure = request.failure
                statement = (
                    update(TaskRow)
                    .where(
                        TaskRow.task_id == request.task_id,
                        TaskRow.status == request.expected_status.value,
                        TaskRow.worker_id == request.worker_id,
                        TaskRow.lease_expires_at > transitioned_at,
                        TaskRow.updated_at == current.updated_at,
                    )
                    .values(
                        status=request.target_status.value,
                        updated_at=transitioned_at,
                        worker_id=None,
                        lease_expires_at=None,
                        result_json=request.result_json,
                        failure_code=failure.code.value
                        if failure is not None
                        else None,
                        failure_message=failure.message
                        if failure is not None
                        else None,
                        failure_retryable=(
                            failure.retryable if failure is not None else None
                        ),
                    )
                    .returning(TaskRow)
                )
                row = (await session.execute(statement)).scalar_one_or_none()
                if row is None:
                    await raise_mutation_error(session, request.task_id)
                return task_row_to_record(row)

        return await run_with_busy_retry(operation)

    async def request_cancellation(self, task_id: TaskId) -> TaskRecord:
        """Persist an idempotent cancellation request."""

        async def operation() -> TaskRecord:
            async with self._sessions.begin() as session:
                current = await session.get(TaskRow, task_id)
                if current is None:
                    raise task_not_found(task_id)
                if current.cancellation_requested_at is not None:
                    return task_row_to_record(current)
                requested_at = datetime_to_storage(datetime.now(UTC))
                match TaskStatus(current.status):
                    case TaskStatus.PENDING | TaskStatus.PAUSED:
                        target_status = TaskStatus.CANCELLED
                    case TaskStatus.RUNNING:
                        target_status = TaskStatus.RUNNING
                    case TaskStatus.CANCELLED:
                        return task_row_to_record(current)
                    case TaskStatus.SUCCEEDED | TaskStatus.FAILED:
                        raise AppError(
                            code=ErrorCode.INVALID_STATE,
                            message=f"Terminal task cannot be cancelled: {task_id}",
                        )
                statement = (
                    update(TaskRow)
                    .where(
                        TaskRow.task_id == task_id,
                        TaskRow.updated_at == current.updated_at,
                    )
                    .values(
                        status=target_status.value,
                        updated_at=requested_at,
                        cancellation_requested_at=requested_at,
                    )
                    .returning(TaskRow)
                )
                row = (await session.execute(statement)).scalar_one_or_none()
                if row is None:
                    raise AppError(
                        code=ErrorCode.CONFLICT,
                        message=f"Concurrent cancellation conflict: {task_id}",
                        retryable=True,
                    )
                return task_row_to_record(row)

        return await run_with_busy_retry(operation)

    async def list_recoverable(
        self,
        query: RecoverableTaskQuery,
    ) -> tuple[TaskRecord, ...]:
        """List bounded unfinished tasks eligible for restart recovery."""
        observed_at = datetime_to_storage(query.observed_at)

        async def operation() -> tuple[TaskRecord, ...]:
            async with self._sessions() as session:
                statement = (
                    select(TaskRow)
                    .where(
                        or_(
                            TaskRow.status == TaskStatus.PENDING.value,
                            TaskRow.status == TaskStatus.PAUSED.value,
                            and_(
                                TaskRow.status == TaskStatus.RUNNING.value,
                                TaskRow.lease_expires_at <= observed_at,
                            ),
                        )
                    )
                    .order_by(TaskRow.created_at, TaskRow.task_id)
                    .limit(max(query.limit, 0))
                )
                rows = (await session.scalars(statement)).all()
                return tuple(task_row_to_record(row) for row in rows)

        return await run_with_busy_retry(operation)
