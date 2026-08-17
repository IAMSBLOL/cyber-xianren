# ruff: noqa: D100, D101, D105

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final, TypeAlias

from typing_extensions import override

JsonValue: TypeAlias = (
    str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]
)
_TOP_K_FIELD: Final = "top_k"
_GRAPH_HOPS_FIELD: Final = "graph_hops"
_MIN_TOP_K: Final = 1
_MIN_GRAPH_HOPS: Final = 0
_MAX_GRAPH_HOPS: Final = 3


class SourceStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"
    DELETED = "deleted"
    ERROR = "error"


class RevisionStatus(StrEnum):
    STAGING = "staging"
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    FAILED = "failed"


class ChangeKind(StrEnum):
    ADDED = "added"
    CHANGED = "changed"
    REPROCESS = "reprocess"
    DELETED = "deleted"
    UNCHANGED = "unchanged"


class RetrievalMode(StrEnum):
    METADATA = "metadata"
    VECTOR = "vector"
    KEYWORD = "keyword"
    GRAPH = "graph"


@dataclass(frozen=True, slots=True)
class InvalidQuerySpecError(ValueError):
    field: str
    value: int
    minimum: int
    maximum: int | None

    @override
    def __str__(self) -> str:
        if self.maximum is None:
            return f"{self.field} must be at least {self.minimum}, got {self.value}"
        return (
            f"{self.field} must be between {self.minimum} and {self.maximum}, "
            f"got {self.value}"
        )


@dataclass(frozen=True, slots=True)
class SourceSnapshot:
    canonical_path: Path
    media_type: str
    extension: str
    size_bytes: int
    mtime_ns: int
    content_hash: str


@dataclass(frozen=True, slots=True)
class StoredSource:
    source_id: str
    canonical_path: Path
    status: SourceStatus
    content_hash: str | None
    current_revision_id: str | None
    current_pipeline_fingerprint: str | None


@dataclass(frozen=True, slots=True)
class RevisionRecord:
    revision_id: str
    source_id: str
    content_hash: str
    parser_fingerprint: str
    pipeline_fingerprint: str
    embedding_fingerprint: str
    extractor_fingerprint: str
    status: RevisionStatus


@dataclass(frozen=True, slots=True)
class NodeRecord:
    node_id: str
    revision_id: str
    ordinal: int
    locator: Mapping[str, JsonValue]
    text_hash: str
    metadata: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True)
class EntityRecord:
    entity_id: str
    canonical_name: str
    entity_type: str
    properties: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True)
class RelationRecord:
    relation_id: str
    subject_entity_id: str
    predicate: str
    object_entity_id: str
    confidence: float
    source_node_id: str
    revision_id: str


@dataclass(frozen=True, slots=True)
class GenerationRecord:
    generation_id: str
    directory: Path
    manifest_hash: str
    run_id: str


@dataclass(frozen=True, slots=True)
class IngestionRun:
    run_id: str
    status: str
    changed_count: int
    failed_count: int


@dataclass(frozen=True, slots=True)
class ChangeItem:
    kind: ChangeKind
    snapshot: SourceSnapshot | None
    stored_source: StoredSource | None


@dataclass(frozen=True, slots=True)
class ChangeSet:
    items: tuple[ChangeItem, ...]


@dataclass(frozen=True, slots=True)
class DocumentSegment:
    text: str
    locator: Mapping[str, JsonValue]
    metadata: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True)
class CanonicalDocument:
    source_id: str
    revision_id: str
    ref_doc_id: str
    media_type: str
    source_path: Path
    segments: tuple[DocumentSegment, ...]
    metadata: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True)
class MetadataFilter:
    key: str
    value: JsonValue


@dataclass(frozen=True, slots=True)
class QuerySpec:
    text: str
    filters: tuple[MetadataFilter, ...] = ()
    modes: frozenset[RetrievalMode] = frozenset(RetrievalMode)
    entity_hints: tuple[str, ...] = ()
    relation_constraints: tuple[str, ...] = ()
    top_k: int = 8
    graph_hops: int = 1
    explain: bool = False

    def __post_init__(self) -> None:
        if self.top_k < _MIN_TOP_K:
            raise InvalidQuerySpecError(_TOP_K_FIELD, self.top_k, _MIN_TOP_K, None)
        if self.graph_hops < _MIN_GRAPH_HOPS or self.graph_hops > _MAX_GRAPH_HOPS:
            raise InvalidQuerySpecError(
                _GRAPH_HOPS_FIELD,
                self.graph_hops,
                _MIN_GRAPH_HOPS,
                _MAX_GRAPH_HOPS,
            )


@dataclass(frozen=True, slots=True)
class RetrievalCandidate:
    node_id: str
    source_id: str
    revision_id: str
    text: str
    locator: Mapping[str, JsonValue]
    scores: Mapping[RetrievalMode, float]
    matched_entities: tuple[str, ...] = ()
    matched_relations: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Citation:
    source_id: str
    revision_id: str
    node_id: str
    source_path: Path
    locator: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True)
class QueryResult:
    candidates: tuple[RetrievalCandidate, ...]
    citations: tuple[Citation, ...]
    explanation: Mapping[str, JsonValue] | None = None


@dataclass(frozen=True, slots=True)
class IngestionSummary:
    run_id: str
    added: int
    changed: int
    reprocessed: int
    deleted: int
    unchanged: int
    failed: int


@dataclass(frozen=True, slots=True)
class KnowledgeStatus:
    active_sources: int
    active_revisions: int
    active_generation_id: str | None
