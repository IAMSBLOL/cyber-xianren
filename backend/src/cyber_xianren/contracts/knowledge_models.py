"""Immutable knowledge-service contract models."""

from dataclasses import dataclass
from enum import StrEnum, unique

from cyber_xianren.contracts.identifiers import (
    DocumentId,
    GenerationId,
    KnowledgeBaseId,
)


@unique
class IngestionStatus(StrEnum):
    """Outcomes of an ingestion mutation."""

    INDEXED = "indexed"
    UNCHANGED = "unchanged"
    DELETED = "deleted"


@dataclass(frozen=True, slots=True)
class Evidence:
    """One cited knowledge chunk returned by retrieval."""

    document_id: DocumentId
    chunk_id: str
    title: str
    source_uri: str
    text: str
    score: float


@dataclass(frozen=True, slots=True)
class KnowledgeSearchRequest:
    """Typed request for knowledge retrieval."""

    knowledge_base_id: KnowledgeBaseId
    query: str
    top_k: int
    document_ids: tuple[DocumentId, ...] = ()
    minimum_score: float | None = None


@dataclass(frozen=True, slots=True)
class IngestionRequest:
    """Typed request to ingest one stored document."""

    knowledge_base_id: KnowledgeBaseId
    document_id: DocumentId


@dataclass(frozen=True, slots=True)
class DocumentDeleteRequest:
    """Typed request to remove one document from an index generation."""

    knowledge_base_id: KnowledgeBaseId
    document_id: DocumentId


@dataclass(frozen=True, slots=True)
class IngestionResult:
    """Result of a copy-on-write index mutation."""

    knowledge_base_id: KnowledgeBaseId
    document_id: DocumentId
    generation_id: GenerationId
    status: IngestionStatus
    chunk_count: int
    content_hash: str
