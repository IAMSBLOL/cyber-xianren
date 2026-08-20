"""Transactional SQLAlchemy implementation of the catalog repository port."""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, sessionmaker

from cyber_xianren.knowledge.catalog.errors import (
    CatalogProjectionLineageError,
    CatalogSourceNotFoundError,
    GenerationConflictError,
    IngestionRunNotFoundError,
    SourcePathConflictError,
)
from cyber_xianren.knowledge.catalog.models import (
    IndexGenerationModel,
    IngestionRunModel,
    KnowledgeEntityModel,
    KnowledgeNodeModel,
    KnowledgeRelationModel,
    KnowledgeRevisionModel,
    KnowledgeSourceModel,
)
from cyber_xianren.knowledge.domain.models import (
    EntityRecord,
    GenerationRecord,
    IngestionRun,
    JsonValue,
    MetadataFilter,
    NodeRecord,
    RelationRecord,
    RevisionRecord,
    RevisionStatus,
    SourceSnapshot,
    SourceStatus,
    StoredSource,
    to_json_compatible,
)

__all__ = [
    "CatalogProjectionLineageError",
    "CatalogRepository",
    "CatalogSourceNotFoundError",
    "GenerationConflictError",
    "IngestionRunNotFoundError",
    "SourcePathConflictError",
]


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _validate_lineage(
    revision_id: str,
    nodes: Sequence[NodeRecord],
    relations: Sequence[RelationRecord],
) -> None:
    node_ids = {node.node_id for node in nodes}
    for node in nodes:
        if node.revision_id != revision_id:
            raise CatalogProjectionLineageError(node.node_id, revision_id)
    for relation in relations:
        if (
            relation.revision_id != revision_id
            or relation.source_node_id not in node_ids
        ):
            raise CatalogProjectionLineageError(relation.relation_id, revision_id)


def _metadata_filter_matches(
    filter_item: MetadataFilter,
    node: KnowledgeNodeModel,
    revision: KnowledgeRevisionModel,
    source: KnowledgeSourceModel,
) -> bool:
    reserved = {
        "media_type": source.media_type,
        "extension": source.extension,
        "source_status": source.status,
        "source_id": source.source_id,
        "revision_id": revision.revision_id,
    }
    if filter_item.key in reserved:
        return reserved[filter_item.key] == filter_item.value
    metadata = node.metadata_json
    if not isinstance(metadata, Mapping):
        return False
    return metadata.get(filter_item.key) == to_json_compatible(filter_item.value)


class CatalogRepository:
    """Persist knowledge lineage through short synchronous transactions."""

    def __init__(self, sessions: sessionmaker[Session]) -> None:
        """Bind the repository to an injected session factory."""
        self._sessions: sessionmaker[Session] = sessions

    def _stored_source(
        self, session: Session, model: KnowledgeSourceModel
    ) -> StoredSource:
        pipeline_fingerprint = None
        if model.current_revision_id is not None:
            revision = session.get(KnowledgeRevisionModel, model.current_revision_id)
            if revision is not None:
                pipeline_fingerprint = revision.pipeline_fingerprint
        return StoredSource(
            source_id=model.source_id,
            canonical_path=Path(model.canonical_path),
            status=SourceStatus(model.status),
            content_hash=model.content_hash,
            current_revision_id=model.current_revision_id,
            current_pipeline_fingerprint=pipeline_fingerprint,
        )

    def get_source_by_path(self, canonical_path: Path) -> StoredSource | None:
        """Return the source stored for a normalized canonical path."""
        normalized = canonical_path.resolve()
        with self._sessions() as session:
            model = session.scalar(
                select(KnowledgeSourceModel).where(
                    KnowledgeSourceModel.canonical_path == normalized.as_posix()
                )
            )
            return None if model is None else self._stored_source(session, model)

    def list_active_sources(self) -> tuple[StoredSource, ...]:
        """Return active sources in stable canonical-path order."""
        with self._sessions() as session:
            models = session.scalars(
                select(KnowledgeSourceModel)
                .where(KnowledgeSourceModel.status == SourceStatus.ACTIVE.value)
                .order_by(KnowledgeSourceModel.canonical_path)
            ).all()
            return tuple(self._stored_source(session, model) for model in models)

    def resolve_node_ids(
        self, filters: Sequence[MetadataFilter] = ()
    ) -> frozenset[str]:
        with self._sessions() as session:
            rows = session.execute(
                select(KnowledgeNodeModel, KnowledgeRevisionModel, KnowledgeSourceModel)
                .join(
                    KnowledgeRevisionModel,
                    KnowledgeRevisionModel.revision_id
                    == KnowledgeNodeModel.revision_id,
                )
                .join(
                    KnowledgeSourceModel,
                    KnowledgeSourceModel.source_id == KnowledgeRevisionModel.source_id,
                )
                .where(
                    KnowledgeNodeModel.active.is_(True),
                    KnowledgeRevisionModel.status == RevisionStatus.ACTIVE.value,
                    KnowledgeSourceModel.status == SourceStatus.ACTIVE.value,
                )
            ).all()
            allowed: set[str] = set()
            for node, revision, source in rows:
                if all(
                    _metadata_filter_matches(filter_item, node, revision, source)
                    for filter_item in filters
                ):
                    allowed.add(node.node_id)
            return frozenset(allowed)

    def get_node(self, node_id: str) -> NodeRecord | None:
        with self._sessions() as session:
            row = session.get(KnowledgeNodeModel, node_id)
            if row is None:
                return None
            return NodeRecord(
                node_id=row.node_id,
                revision_id=row.revision_id,
                ordinal=row.ordinal,
                locator=row.locator_json,
                text_hash=row.text_hash,
                metadata=row.metadata_json,
            )

    def get_source_path(self, source_id: str) -> Path | None:
        with self._sessions() as session:
            source = session.get(KnowledgeSourceModel, source_id)
            return None if source is None else Path(source.canonical_path)

    def register_source(self, snapshot: SourceSnapshot) -> StoredSource:
        """Persist a new source identity or raise a typed path conflict."""
        normalized = snapshot.canonical_path.resolve()
        with self._sessions.begin() as session:
            if (
                session.scalar(
                    select(KnowledgeSourceModel).where(
                        KnowledgeSourceModel.canonical_path == normalized.as_posix()
                    )
                )
                is not None
            ):
                raise SourcePathConflictError(normalized)
            model = KnowledgeSourceModel(
                source_id=str(uuid4()),
                canonical_path=normalized.as_posix(),
                display_name=normalized.name,
                media_type=snapshot.media_type,
                extension=snapshot.extension,
                status=SourceStatus.ACTIVE.value,
                size_bytes=snapshot.size_bytes,
                mtime_ns=snapshot.mtime_ns,
                content_hash=snapshot.content_hash,
            )
            session.add(model)
            return self._stored_source(session, model)

    def begin_run(self, change_count: int) -> IngestionRun:
        """Create a running ingestion record with stable counters."""
        with self._sessions.begin() as session:
            model = IngestionRunModel(
                run_id=str(uuid4()),
                status="running",
                changed_count=change_count,
            )
            session.add(model)
            return IngestionRun(
                run_id=model.run_id,
                status=model.status,
                changed_count=model.changed_count,
                failed_count=model.failed_count,
            )

    def stage_revision(self, revision: RevisionRecord) -> None:
        """Persist a revision without changing active catalog pointers."""
        with self._sessions.begin() as session:
            if session.get(KnowledgeRevisionModel, revision.revision_id) is None:
                session.add(KnowledgeRevisionModel.from_record(revision))

    def activate_revision(
        self,
        *,
        revision: RevisionRecord,
        nodes: Sequence[NodeRecord],
        entities: Sequence[EntityRecord],
        relations: Sequence[RelationRecord],
        generation: GenerationRecord,
    ) -> None:
        """Atomically activate revision projections and an index generation."""
        _validate_lineage(revision.revision_id, nodes, relations)
        activated_at = _utc_now()
        with self._sessions.begin() as session:
            source = session.get(KnowledgeSourceModel, revision.source_id)
            if source is None:
                raise CatalogSourceNotFoundError(revision.source_id)
            stored_generation = session.get(
                IndexGenerationModel, generation.generation_id
            )
            if stored_generation is not None and (
                stored_generation.directory != generation.directory.as_posix()
                or stored_generation.manifest_hash != generation.manifest_hash
                or stored_generation.run_id != generation.run_id
            ):
                raise GenerationConflictError(generation.generation_id)
            run = session.get(IngestionRunModel, generation.run_id)
            if run is None:
                raise IngestionRunNotFoundError(generation.run_id)
            target = session.get(KnowledgeRevisionModel, revision.revision_id)
            if target is None:
                target = KnowledgeRevisionModel.from_record(revision)
                session.add(target)
            previous_revision_id = source.current_revision_id
            if previous_revision_id is not None:
                previous = session.get(KnowledgeRevisionModel, previous_revision_id)
                if previous is not None:
                    previous.status = RevisionStatus.SUPERSEDED.value
                    _ = session.execute(
                        update(KnowledgeNodeModel)
                        .where(KnowledgeNodeModel.revision_id == previous_revision_id)
                        .values(active=False)
                    )
            _ = session.execute(
                delete(KnowledgeRelationModel).where(
                    KnowledgeRelationModel.revision_id == revision.revision_id
                )
            )
            _ = session.execute(
                delete(KnowledgeNodeModel).where(
                    KnowledgeNodeModel.revision_id == revision.revision_id
                )
            )
            session.add_all(KnowledgeNodeModel.from_record(node) for node in nodes)
            for entity in entities:
                _ = session.merge(KnowledgeEntityModel.from_record(entity))
            session.add_all(
                KnowledgeRelationModel.from_record(relation) for relation in relations
            )
            _ = session.execute(update(IndexGenerationModel).values(active=False))
            if stored_generation is None:
                session.add(IndexGenerationModel.from_record(generation, activated_at))
            else:
                stored_generation.active = True
                stored_generation.activated_at = activated_at
            target.status = RevisionStatus.ACTIVE.value
            target.node_count = len(nodes)
            target.triplet_count = len(relations)
            target.activated_at = activated_at
            source.current_revision_id = revision.revision_id
            source.content_hash = revision.content_hash
            source.status = SourceStatus.ACTIVE.value
            source.updated_at = activated_at
            run.status = "completed"
            run.finished_at = activated_at
            session.flush()

    def mark_source_deleted(self, source_id: str) -> None:
        """Mark a source deleted and deactivate its current node projection."""
        with self._sessions.begin() as session:
            source = session.get(KnowledgeSourceModel, source_id)
            if source is None:
                raise CatalogSourceNotFoundError(source_id)
            if source.current_revision_id is not None:
                _ = session.execute(
                    update(KnowledgeNodeModel)
                    .where(KnowledgeNodeModel.revision_id == source.current_revision_id)
                    .values(active=False)
                )
            source.status = SourceStatus.DELETED.value
            source.current_revision_id = None
            source.updated_at = _utc_now()

    def mark_run_failed(self, run_id: str, error: Mapping[str, JsonValue]) -> None:
        """Record a JSON-compatible ingestion failure payload."""
        with self._sessions.begin() as session:
            run = session.get(IngestionRunModel, run_id)
            if run is None:
                raise IngestionRunNotFoundError(run_id)
            run.status = "failed"
            run.failed_count += 1
            run.error_json = to_json_compatible(error)
            run.finished_at = _utc_now()
