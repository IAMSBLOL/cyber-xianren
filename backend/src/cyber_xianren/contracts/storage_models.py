"""Immutable local-storage contract models."""

from dataclasses import dataclass

from cyber_xianren.contracts.identifiers import ArtifactId, DocumentId, TaskId


@dataclass(frozen=True, slots=True)
class DocumentWriteRequest:
    """Complete document content accepted by local storage."""

    document_id: DocumentId
    filename: str
    media_type: str
    content: bytes


@dataclass(frozen=True, slots=True)
class StoredDocument:
    """Metadata for a durably stored source document."""

    document_id: DocumentId
    filename: str
    media_type: str
    content_hash: str
    size_bytes: int


@dataclass(frozen=True, slots=True)
class DocumentBlob:
    """Stored document metadata and content."""

    metadata: StoredDocument
    content: bytes


@dataclass(frozen=True, slots=True)
class ArtifactWriteRequest:
    """Generated artifact content accepted by local storage."""

    artifact_id: ArtifactId
    task_id: TaskId
    filename: str
    media_type: str
    content: bytes


@dataclass(frozen=True, slots=True)
class StoredArtifact:
    """Metadata for a durably stored generated artifact."""

    artifact_id: ArtifactId
    task_id: TaskId
    filename: str
    media_type: str
    content_hash: str
    size_bytes: int


@dataclass(frozen=True, slots=True)
class ArtifactBlob:
    """Stored artifact metadata and content."""

    metadata: StoredArtifact
    content: bytes
