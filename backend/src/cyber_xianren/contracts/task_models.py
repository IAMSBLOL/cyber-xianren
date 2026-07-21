"""Immutable durable-task contract models."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum, unique

from cyber_xianren.contracts.errors import ErrorCode
from cyber_xianren.contracts.identifiers import EventSequence, TaskId, WorkerId


@unique
class TaskKind(StrEnum):
    """Kinds of durable background work."""

    INGEST_DOCUMENT = "ingest_document"
    DELETE_DOCUMENT = "delete_document"
    RUN_AGENT = "run_agent"


@unique
class TaskStatus(StrEnum):
    """Durable task lifecycle states."""

    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """Retry limits persisted with a task."""

    max_attempts: int
    initial_backoff: timedelta
    maximum_backoff: timedelta


@dataclass(frozen=True, slots=True)
class TaskFailure:
    """Persistable task failure information."""

    code: ErrorCode
    message: str
    retryable: bool


@dataclass(frozen=True, slots=True)
class TaskLease:
    """Exclusive task ownership lease."""

    worker_id: WorkerId
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class TaskCreateRequest:
    """Input required to create a durable task."""

    task_id: TaskId
    kind: TaskKind
    input_json: str
    retry_policy: RetryPolicy
    created_at: datetime


@dataclass(frozen=True, slots=True)
class TaskClaimRequest:
    """Worker request to atomically claim the next runnable task."""

    worker_id: WorkerId
    lease_duration: timedelta
    claimed_at: datetime


@dataclass(frozen=True, slots=True)
class TaskLeaseRenewal:
    """Worker request to extend an existing task lease."""

    task_id: TaskId
    worker_id: WorkerId
    lease_duration: timedelta
    renewed_at: datetime


@dataclass(frozen=True, slots=True)
class TaskTransition:
    """Compare-and-set task lifecycle transition."""

    task_id: TaskId
    worker_id: WorkerId
    expected_status: TaskStatus
    target_status: TaskStatus
    transitioned_at: datetime
    result_json: str | None = None
    failure: TaskFailure | None = None


@dataclass(frozen=True, slots=True)
class RecoverableTaskQuery:
    """Bounded query for tasks recoverable after process restart."""

    observed_at: datetime
    limit: int


@dataclass(frozen=True, slots=True)
class TaskRecord:
    """Authoritative durable task state."""

    task_id: TaskId
    kind: TaskKind
    status: TaskStatus
    input_json: str
    retry_policy: RetryPolicy
    attempt: int
    created_at: datetime
    updated_at: datetime
    lease: TaskLease | None = None
    cancellation_requested_at: datetime | None = None
    result_json: str | None = None
    failure: TaskFailure | None = None


@dataclass(frozen=True, slots=True)
class EventCursor:
    """SSE replay cursor scoped to one task."""

    task_id: TaskId
    after_sequence: EventSequence
    limit: int
