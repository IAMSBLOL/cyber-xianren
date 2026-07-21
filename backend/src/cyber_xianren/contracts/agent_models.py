"""Immutable workflow-Agent contract models."""

from dataclasses import dataclass
from enum import StrEnum, unique

from cyber_xianren.contracts.identifiers import (
    AgentRunId,
    ArtifactId,
    CheckpointThreadId,
    KnowledgeBaseId,
    TaskId,
)
from cyber_xianren.contracts.knowledge_models import Evidence


@unique
class AgentRunStatus(StrEnum):
    """Terminal or resumable Agent run outcomes."""

    PAUSED = "paused"
    SUCCEEDED = "succeeded"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class AgentRunRequest:
    """Typed input for a new workflow Agent run."""

    run_id: AgentRunId
    task_id: TaskId
    thread_id: CheckpointThreadId
    knowledge_base_id: KnowledgeBaseId
    prompt: str
    artifact_filename: str
    allowed_tools: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AgentResumeRequest:
    """Typed input for resuming a checkpointed workflow Agent run."""

    run_id: AgentRunId
    task_id: TaskId
    thread_id: CheckpointThreadId
    approval_json: str


@dataclass(frozen=True, slots=True)
class AgentRunResult:
    """Terminal or paused outcome returned by an Agent runtime."""

    run_id: AgentRunId
    task_id: TaskId
    status: AgentRunStatus
    artifact_id: ArtifactId | None
    evidence: tuple[Evidence, ...] = ()
