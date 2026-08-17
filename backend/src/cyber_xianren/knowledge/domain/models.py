"""Immutable framework-independent knowledge-domain records."""

# ruff: noqa: D101, D105

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import Final, TypeAlias, TypeVar

from typing_extensions import override

JsonScalar: TypeAlias = str | int | float | bool | None
JsonValue: TypeAlias = (
    JsonScalar
    | list["JsonValue"]
    | tuple["JsonValue", ...]
    | dict[str, "JsonValue"]
    | Mapping[str, "JsonValue"]
)
JsonCompatibleValue: TypeAlias = (
    JsonScalar | list["JsonCompatibleValue"] | dict[str, "JsonCompatibleValue"]
)
_Key = TypeVar("_Key")
_Value = TypeVar("_Value")
_TOP_K_FIELD: Final = "top_k"
_GRAPH_HOPS_FIELD: Final = "graph_hops"
_MIN_TOP_K: Final = 1
_MIN_GRAPH_HOPS: Final = 0
_MAX_GRAPH_HOPS: Final = 3


def _freeze_mapping(mapping: Mapping[_Key, _Value]) -> Mapping[_Key, _Value]:
    return MappingProxyType(dict(mapping))


def _freeze_json_mapping(mapping: Mapping[str, JsonValue]) -> Mapping[str, JsonValue]:
    return _freeze_mapping({key: _freeze_json(value) for key, value in mapping.items()})


def _freeze_json(value: JsonValue) -> JsonValue:
    match value:
        case Mapping() as mapping:
            return _freeze_json_mapping(mapping)
        case (list() | tuple()) as values:
            return tuple(_freeze_json(item) for item in values)
        case scalar:
            return scalar


def to_json_compatible(value: JsonValue) -> JsonCompatibleValue:
    """Copy frozen JSON values into standard-library JSON-compatible containers."""
    match value:
        case Mapping() as mapping:
            return {key: to_json_compatible(item) for key, item in mapping.items()}
        case (list() | tuple()) as values:
            return [to_json_compatible(item) for item in values]
        case scalar:
            return scalar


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

    def __post_init__(self) -> None:
        object.__setattr__(self, "locator", _freeze_json_mapping(self.locator))
        object.__setattr__(self, "metadata", _freeze_json_mapping(self.metadata))


@dataclass(frozen=True, slots=True)
class EntityRecord:
    entity_id: str
    canonical_name: str
    entity_type: str
    properties: Mapping[str, JsonValue]

    def __post_init__(self) -> None:
        object.__setattr__(self, "properties", _freeze_json_mapping(self.properties))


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

    def __post_init__(self) -> None:
        object.__setattr__(self, "locator", _freeze_json_mapping(self.locator))
        object.__setattr__(self, "metadata", _freeze_json_mapping(self.metadata))


@dataclass(frozen=True, slots=True)
class CanonicalDocument:
    source_id: str
    revision_id: str
    ref_doc_id: str
    media_type: str
    source_path: Path
    segments: tuple[DocumentSegment, ...]
    metadata: Mapping[str, JsonValue]

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", _freeze_json_mapping(self.metadata))


@dataclass(frozen=True, slots=True)
class MetadataFilter:
    key: str
    value: JsonValue

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _freeze_json(self.value))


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

    def __post_init__(self) -> None:
        object.__setattr__(self, "locator", _freeze_json_mapping(self.locator))
        object.__setattr__(self, "scores", _freeze_mapping(self.scores))


@dataclass(frozen=True, slots=True)
class Citation:
    source_id: str
    revision_id: str
    node_id: str
    source_path: Path
    locator: Mapping[str, JsonValue]

    def __post_init__(self) -> None:
        object.__setattr__(self, "locator", _freeze_json_mapping(self.locator))


@dataclass(frozen=True, slots=True)
class QueryResult:
    candidates: tuple[RetrievalCandidate, ...]
    citations: tuple[Citation, ...]
    explanation: Mapping[str, JsonValue] | None = None

    def __post_init__(self) -> None:
        if self.explanation is not None:
            object.__setattr__(
                self, "explanation", _freeze_json_mapping(self.explanation)
            )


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
