"""Typed Agent event payloads used for persistence and SSE replay."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum, unique
from typing import ClassVar, TypeAlias

from cyber_xianren.contracts.errors import ErrorCode
from cyber_xianren.contracts.identifiers import (
    AgentRunId,
    ArtifactId,
    EventId,
    EventSequence,
    TaskId,
)
from cyber_xianren.contracts.models import Evidence


@unique
class AgentEventType(StrEnum):
    """Stable event discriminators persisted with an Agent run."""

    RUN_STARTED = "run_started"
    STEP_STARTED = "step_started"
    CONTENT_DELTA = "content_delta"
    EVIDENCE_OBSERVED = "evidence_observed"
    RUN_PAUSED = "run_paused"
    RUN_COMPLETED = "run_completed"
    RUN_FAILED = "run_failed"
    RUN_CANCELLED = "run_cancelled"


@dataclass(frozen=True, slots=True)
class RunStarted:
    """Payload emitted when execution begins."""

    event_type: ClassVar[AgentEventType] = AgentEventType.RUN_STARTED


@dataclass(frozen=True, slots=True)
class StepStarted:
    """Payload emitted before one workflow step executes."""

    step_name: str
    event_type: ClassVar[AgentEventType] = AgentEventType.STEP_STARTED


@dataclass(frozen=True, slots=True)
class ContentDelta:
    """Incremental generated content payload."""

    text: str
    event_type: ClassVar[AgentEventType] = AgentEventType.CONTENT_DELTA


@dataclass(frozen=True, slots=True)
class EvidenceObserved:
    """Evidence payload emitted when a citation is selected."""

    evidence: Evidence
    event_type: ClassVar[AgentEventType] = AgentEventType.EVIDENCE_OBSERVED


@dataclass(frozen=True, slots=True)
class RunPaused:
    """Payload emitted when execution waits for approval."""

    reason: str
    event_type: ClassVar[AgentEventType] = AgentEventType.RUN_PAUSED


@dataclass(frozen=True, slots=True)
class RunCompleted:
    """Payload emitted after an artifact is stored."""

    artifact_id: ArtifactId
    event_type: ClassVar[AgentEventType] = AgentEventType.RUN_COMPLETED


@dataclass(frozen=True, slots=True)
class RunFailed:
    """Payload emitted when execution terminates with an error."""

    code: ErrorCode
    message: str
    retryable: bool
    event_type: ClassVar[AgentEventType] = AgentEventType.RUN_FAILED


@dataclass(frozen=True, slots=True)
class RunCancelled:
    """Payload emitted when cancellation terminates execution."""

    reason: str
    event_type: ClassVar[AgentEventType] = AgentEventType.RUN_CANCELLED


AgentEventPayload: TypeAlias = (
    RunStarted
    | StepStarted
    | ContentDelta
    | EvidenceObserved
    | RunPaused
    | RunCompleted
    | RunFailed
    | RunCancelled
)


@dataclass(frozen=True, slots=True)
class AgentEvent:
    """Monotonically sequenced event persisted before SSE delivery."""

    event_id: EventId
    task_id: TaskId
    run_id: AgentRunId
    sequence: EventSequence
    created_at: datetime
    payload: AgentEventPayload
