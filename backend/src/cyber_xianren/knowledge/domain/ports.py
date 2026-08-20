"""Ports that isolate domain workflows from retrieval and storage adapters."""

# ruff: noqa: D101, D102

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol

from llama_index.core.schema import BaseNode

from cyber_xianren.knowledge.domain.models import (
    EntityRecord,
    GenerationRecord,
    IngestionRun,
    JsonValue,
    MetadataFilter,
    NodeRecord,
    RelationRecord,
    RetrievalCandidate,
    RevisionRecord,
    SourceSnapshot,
    StoredSource,
)
from cyber_xianren.knowledge.storage.manifest import GenerationManifest


class VectorIndexPort(Protocol):
    def upsert_revision(self, nodes: Sequence[BaseNode], ref_doc_id: str) -> None: ...

    def delete_revision(self, ref_doc_id: str) -> None: ...

    def retrieve(
        self,
        query: str,
        node_ids: frozenset[str],
        top_k: int,
    ) -> tuple[RetrievalCandidate, ...]: ...

    def persist(self, directory: Path) -> None: ...


class PropertyGraphPort(Protocol):
    def upsert_revision(self, nodes: Sequence[BaseNode], ref_doc_id: str) -> None: ...

    def delete_revision(self, ref_doc_id: str) -> None: ...

    def retrieve(  # noqa: PLR0913
        self,
        query: str,
        node_ids: frozenset[str],
        entity_hints: tuple[str, ...],
        relation_constraints: tuple[str, ...],
        hops: int,
        top_k: int,
        seed_node_ids: frozenset[str] | None = None,
    ) -> tuple[RetrievalCandidate, ...]: ...

    def persist(self, directory: Path) -> None: ...


class KeywordRetrieverPort(Protocol):
    def retrieve(
        self,
        query: str,
        node_ids: frozenset[str],
        top_k: int,
    ) -> tuple[RetrievalCandidate, ...]: ...


class CatalogRepositoryPort(Protocol):
    def get_source_by_path(self, canonical_path: Path) -> StoredSource | None: ...

    def list_active_sources(self) -> tuple[StoredSource, ...]: ...

    def register_source(self, snapshot: SourceSnapshot) -> StoredSource: ...

    def begin_run(self, change_count: int) -> IngestionRun: ...

    def stage_revision(self, revision: RevisionRecord) -> None: ...

    def activate_revision(
        self,
        *,
        revision: RevisionRecord,
        nodes: Sequence[NodeRecord],
        entities: Sequence[EntityRecord],
        relations: Sequence[RelationRecord],
        generation: GenerationRecord,
    ) -> None: ...

    def mark_source_deleted(self, source_id: str) -> None: ...

    def mark_run_failed(self, run_id: str, error: Mapping[str, JsonValue]) -> None: ...

    def resolve_node_ids(self, filters: Sequence[MetadataFilter] = ()) -> frozenset[str]: ...

    def get_node(self, node_id: str) -> NodeRecord | None: ...

    def get_source_path(self, source_id: str) -> Path | None: ...


class GenerationStorePort(Protocol):
    def create_staging(self, run_id: str) -> Path: ...

    def current_generation(self) -> Path | None: ...

    def activate(self, staged: Path, manifest: GenerationManifest) -> Path: ...
