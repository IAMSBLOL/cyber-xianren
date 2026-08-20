from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

from llama_index.core.schema import BaseNode

from cyber_xianren.knowledge.domain.identity import build_revision_id
from cyber_xianren.knowledge.domain.models import (
    ChangeKind,
    ChangeSet,
    GenerationRecord,
    IngestionSummary,
    JsonValue,
    NodeRecord,
    RevisionRecord,
    RevisionStatus,
)
from cyber_xianren.knowledge.domain.ports import (
    CatalogRepositoryPort,
    GenerationStorePort,
    PropertyGraphPort,
    VectorIndexPort,
)
from cyber_xianren.knowledge.ingestion.pipeline import KnowledgeIngestionPipeline
from cyber_xianren.knowledge.ingestion.readers import ReaderRegistry
from cyber_xianren.knowledge.storage.manifest import GenerationManifest


def _json_value(value: str | int | float | bool | None | Mapping[str, JsonValue] | Sequence[JsonValue]) -> JsonValue:
    if isinstance(value, Mapping):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    return value


def _node_record(node: BaseNode, revision_id: str, ordinal: int) -> NodeRecord:
    locator_value = node.metadata.get("locator", {})
    locator = locator_value if isinstance(locator_value, Mapping) else {}
    metadata = {
        str(key): _json_value(value)
        for key, value in node.metadata.items()
        if isinstance(value, (str, int, float, bool, type(None), Mapping, list, tuple))
    }
    return NodeRecord(
        node_id=node.node_id,
        revision_id=revision_id,
        ordinal=ordinal,
        locator={str(key): _json_value(value) for key, value in locator.items()},
        text_hash=sha256(node.get_content().encode("utf-8")).hexdigest(),
        metadata=metadata,
    )


@dataclass(frozen=True, slots=True)
class KnowledgeIngestionOrchestrator:
    catalog: CatalogRepositoryPort
    generations: GenerationStorePort
    reader: ReaderRegistry
    pipeline: KnowledgeIngestionPipeline
    vector: VectorIndexPort
    graph: PropertyGraphPort
    parser_fingerprint: str
    embedding_fingerprint: str
    extractor_fingerprint: str
    pipeline_fingerprint: str

    def ingest(self, changes: ChangeSet) -> IngestionSummary:
        counts = {kind: 0 for kind in ChangeKind}
        run = self.catalog.begin_run(sum(item.kind != ChangeKind.UNCHANGED for item in changes.items))
        staged = self.generations.create_staging(run.run_id)
        try:
            for item in changes.items:
                counts[item.kind] += 1
                if item.kind is ChangeKind.UNCHANGED:
                    continue
                if item.kind is ChangeKind.DELETED:
                    stored = item.stored_source
                    if stored is None:
                        continue
                    self.vector.delete_revision(stored.source_id)
                    self.graph.delete_revision(stored.source_id)
                    self.catalog.mark_source_deleted(stored.source_id)
                    continue
                snapshot = item.snapshot
                if snapshot is None:
                    continue
                stored = item.stored_source
                source = stored or self.catalog.register_source(snapshot)
                revision_id = build_revision_id(source.source_id, snapshot.content_hash, self.pipeline_fingerprint)
                revision = RevisionRecord(
                    revision_id=revision_id,
                    source_id=source.source_id,
                    content_hash=snapshot.content_hash,
                    parser_fingerprint=self.parser_fingerprint,
                    pipeline_fingerprint=self.pipeline_fingerprint,
                    embedding_fingerprint=self.embedding_fingerprint,
                    extractor_fingerprint=self.extractor_fingerprint,
                    status=RevisionStatus.STAGING,
                )
                self.catalog.stage_revision(revision)
                if stored is not None:
                    self.vector.delete_revision(source.source_id)
                    self.graph.delete_revision(source.source_id)
                document = self.reader.read(source_id=source.source_id, revision_id=revision_id, path=snapshot.canonical_path)
                nodes = self.pipeline.run(document)
                self.vector.upsert_revision(nodes, source.source_id)
                self.graph.upsert_revision(nodes, source.source_id)
                node_records = tuple(_node_record(node, revision_id, ordinal) for ordinal, node in enumerate(nodes))
                manifest = GenerationManifest(
                    generation_id=f"generation-{uuid4()}",
                    run_id=run.run_id,
                    created_at=datetime.now(UTC),
                    pipeline_fingerprint=self.pipeline_fingerprint,
                    source_revision_ids={source.source_id: revision_id},
                    node_count=len(node_records),
                    triplet_count=0,
                )
                self.vector.persist(staged)
                self.graph.persist(staged)
                generation_path = self.generations.activate(staged, manifest)
                generation = GenerationRecord(manifest.generation_id, generation_path, manifest.manifest_hash(), run.run_id)
                self.catalog.activate_revision(revision=revision, nodes=node_records, entities=(), relations=(), generation=generation)
        except (OSError, ValueError, RuntimeError) as error:
            self.catalog.mark_run_failed(run.run_id, {"error": str(error)})
            raise
        return IngestionSummary(run.run_id, counts[ChangeKind.ADDED], counts[ChangeKind.CHANGED], counts[ChangeKind.REPROCESS], counts[ChangeKind.DELETED], counts[ChangeKind.UNCHANGED], counts[ChangeKind.UNCHANGED] * 0)
