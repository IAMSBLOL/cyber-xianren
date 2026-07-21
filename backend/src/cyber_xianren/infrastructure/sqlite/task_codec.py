"""Typed conversion between task contract values and ORM rows."""

from datetime import UTC, datetime, timedelta

from cyber_xianren.contracts import (
    AppError,
    ErrorCode,
    RetryPolicy,
    TaskFailure,
    TaskId,
    TaskKind,
    TaskLease,
    TaskRecord,
    TaskStatus,
    WorkerId,
)
from cyber_xianren.infrastructure.sqlite.models import TaskRow

_INVALID_DATETIME = "invalid datetime"
_NAIVE_DATETIME = "naive datetime"
_UNKNOWN_TASK_VARIANT = "unknown task variant"
_PARTIAL_FAILURE = "partial failure"
_UNKNOWN_FAILURE_CODE = "unknown failure code"
_PARTIAL_LEASE = "partial lease"


def datetime_to_storage(value: datetime) -> str:
    """Encode an aware datetime as a stable UTC text value."""
    if value.tzinfo is None:
        raise AppError(
            code=ErrorCode.PERSISTENCE_FAILURE,
            message="Persistence datetime must include a timezone",
        )
    return value.astimezone(UTC).isoformat(timespec="microseconds")


def datetime_from_storage(value: str) -> datetime:
    """Decode a stored UTC datetime and reject corrupt naive values."""
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as error:
        raise _corrupt_task_error(_INVALID_DATETIME) from error
    if parsed.tzinfo is None:
        raise _corrupt_task_error(_NAIVE_DATETIME)
    return parsed.astimezone(UTC)


def duration_to_microseconds(value: timedelta) -> int:
    """Encode a timedelta without floating-point unit ambiguity."""
    return (
        (value.days * 24 * 60 * 60) + value.seconds
    ) * 1_000_000 + value.microseconds


def task_row_to_record(row: TaskRow) -> TaskRecord:
    """Convert one ORM task row into the frozen public contract model."""
    failure = _failure_from_row(row)
    lease = _lease_from_row(row)
    try:
        kind = TaskKind(row.kind)
        status = TaskStatus(row.status)
    except ValueError as error:
        raise _corrupt_task_error(_UNKNOWN_TASK_VARIANT) from error
    return TaskRecord(
        task_id=TaskId(row.task_id),
        kind=kind,
        status=status,
        input_json=row.input_json,
        retry_policy=RetryPolicy(
            max_attempts=row.max_attempts,
            initial_backoff=timedelta(microseconds=row.initial_backoff_us),
            maximum_backoff=timedelta(microseconds=row.maximum_backoff_us),
        ),
        attempt=row.attempt,
        created_at=datetime_from_storage(row.created_at),
        updated_at=datetime_from_storage(row.updated_at),
        lease=lease,
        cancellation_requested_at=(
            datetime_from_storage(row.cancellation_requested_at)
            if row.cancellation_requested_at is not None
            else None
        ),
        result_json=row.result_json,
        failure=failure,
    )


def _failure_from_row(row: TaskRow) -> TaskFailure | None:
    code_value = row.failure_code
    message = row.failure_message
    retryable = row.failure_retryable
    if (code_value, message, retryable) == (None, None, None):
        return None
    if code_value is None or message is None or retryable is None:
        raise _corrupt_task_error(_PARTIAL_FAILURE)
    try:
        code = ErrorCode(code_value)
    except ValueError as error:
        raise _corrupt_task_error(_UNKNOWN_FAILURE_CODE) from error
    return TaskFailure(code=code, message=message, retryable=retryable)


def _lease_from_row(row: TaskRow) -> TaskLease | None:
    worker_id = row.worker_id
    expires_at = row.lease_expires_at
    if worker_id is None and expires_at is None:
        return None
    if worker_id is None or expires_at is None:
        raise _corrupt_task_error(_PARTIAL_LEASE)
    return TaskLease(
        worker_id=WorkerId(worker_id),
        expires_at=datetime_from_storage(expires_at),
    )


def _corrupt_task_error(reason: str) -> AppError:
    return AppError(
        code=ErrorCode.PERSISTENCE_FAILURE,
        message=f"Corrupt task row: {reason}",
    )
