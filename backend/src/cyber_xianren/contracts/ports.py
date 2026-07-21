"""Framework-neutral service and persistence Protocols."""

from contextlib import AbstractAsyncContextManager
from typing import Protocol, TypeVar, runtime_checkable

from cyber_xianren.contracts.events import AgentEvent
from cyber_xianren.contracts.identifiers import (
    AgentRunId,
    ArtifactId,
    DocumentId,
    TaskId,
)
from cyber_xianren.contracts.models import (
    AgentResumeRequest,
    AgentRunRequest,
    AgentRunResult,
    ArtifactBlob,
    ArtifactWriteRequest,
    DocumentBlob,
    DocumentDeleteRequest,
    DocumentWriteRequest,
    EventCursor,
    Evidence,
    IngestionRequest,
    IngestionResult,
    KnowledgeSearchRequest,
    RecoverableTaskQuery,
    StoredArtifact,
    StoredDocument,
    TaskClaimRequest,
    TaskCreateRequest,
    TaskLeaseRenewal,
    TaskRecord,
    TaskTransition,
)

CheckpointT_co = TypeVar("CheckpointT_co", covariant=True)


@runtime_checkable
class KnowledgeService(Protocol):
    """Knowledge ingestion and retrieval boundary."""

    async def ingest(self, request: IngestionRequest) -> IngestionResult:
        """Ingest one stored document with copy-on-write publication."""
        ...

    async def delete_document(
        self,
        request: DocumentDeleteRequest,
    ) -> IngestionResult:
        """Delete one document through a new index generation."""
        ...

    async def search(
        self,
        request: KnowledgeSearchRequest,
    ) -> tuple[Evidence, ...]:
        """Return ranked evidence for one typed search request."""
        ...


@runtime_checkable
class DocumentStorage(Protocol):
    """Durable source-document storage boundary."""

    async def write(self, request: DocumentWriteRequest) -> StoredDocument:
        """Atomically store or replace one source document."""
        ...

    async def read(self, document_id: DocumentId) -> DocumentBlob:
        """Read one stored source document."""
        ...

    async def delete(self, document_id: DocumentId) -> bool:
        """Delete one source document and report whether it existed."""
        ...


@runtime_checkable
class ArtifactStorage(Protocol):
    """Durable generated-artifact storage boundary."""

    async def write(self, request: ArtifactWriteRequest) -> StoredArtifact:
        """Atomically store or replace one generated artifact."""
        ...

    async def read(self, artifact_id: ArtifactId) -> ArtifactBlob:
        """Read one generated artifact."""
        ...

    async def delete(self, artifact_id: ArtifactId) -> bool:
        """Delete one generated artifact and report whether it existed."""
        ...


@runtime_checkable
class TaskRepository(Protocol):
    """Authoritative durable task state boundary."""

    async def create(self, request: TaskCreateRequest) -> TaskRecord:
        """Create one durable task in the pending state."""
        ...

    async def get(self, task_id: TaskId) -> TaskRecord | None:
        """Return one task or None when it does not exist."""
        ...

    async def claim_next(self, request: TaskClaimRequest) -> TaskRecord | None:
        """Atomically lease the next runnable task to one worker."""
        ...

    async def renew_lease(self, request: TaskLeaseRenewal) -> TaskRecord:
        """Extend a lease only for its current worker owner."""
        ...

    async def transition(self, request: TaskTransition) -> TaskRecord:
        """Apply one compare-and-set task state transition."""
        ...

    async def request_cancellation(self, task_id: TaskId) -> TaskRecord:
        """Persist a cancellation request without relying on memory state."""
        ...

    async def list_recoverable(
        self,
        query: RecoverableTaskQuery,
    ) -> tuple[TaskRecord, ...]:
        """List bounded tasks eligible for restart recovery."""
        ...


@runtime_checkable
class EventRepository(Protocol):
    """Append-only Agent event log boundary."""

    async def append(self, event: AgentEvent) -> AgentEvent:
        """Append one monotonically sequenced Agent event."""
        ...

    async def list_after(self, cursor: EventCursor) -> tuple[AgentEvent, ...]:
        """Replay bounded events strictly after one task cursor."""
        ...


class CheckpointFactory(Protocol[CheckpointT_co]):
    """Factory for a managed framework-specific checkpoint resource."""

    def open(self) -> AbstractAsyncContextManager[CheckpointT_co]:
        """Open a managed checkpoint resource."""
        ...


@runtime_checkable
class AgentRuntime(Protocol):
    """Workflow Agent execution boundary."""

    async def run(self, request: AgentRunRequest) -> AgentRunResult:
        """Execute one new workflow Agent run."""
        ...

    async def resume(self, request: AgentResumeRequest) -> AgentRunResult:
        """Resume one checkpointed workflow Agent run."""
        ...

    async def cancel(self, run_id: AgentRunId) -> None:
        """Request cancellation of one active Agent run."""
        ...
