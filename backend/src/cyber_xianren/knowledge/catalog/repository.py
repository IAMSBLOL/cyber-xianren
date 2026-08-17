"""Transactional SQLAlchemy implementation of the catalog repository port."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, sessionmaker
from typing_extensions import override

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
    NodeRecord,
    RelationRecord,
    RevisionRecord,
    RevisionStatus,
    SourceSnapshot,
    SourceStatus,
    StoredSource,
    to_json_compatible,
)


@dataclass(frozen=True, slots=True)
class SourcePathConflictError(ValueError):
    """A canonical source path is already registered."""

    canonical_path: Path

    @override
    def __str__(self) -> str:
        return f"knowledge source already registered: {self.canonical_path}"


@dataclass(frozen=True, slots=True)
class CatalogSourceNotFoundError(LookupError):
    """A source identity does not exist in the catalog."""

    source_id: str

    @override
    def __str__(self) -> str:
        return f"knowledge source not found: {self.source_id}"


@dataclass(frozen=True, slots=True)
class IngestionRunNotFoundError(LookupError):
    """An ingestion run identity does not exist in the catalog."""

    run_id: str

    @override
    def __str__(self) -> str:
        return f"ingestion run not found: {self.run_id}"


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _canonical_path(path: Path) -> Path:
    return path.resolve()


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
        normalized = _canonical_path(canonical_path)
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

    def register_source(self, snapshot: SourceSnapshot) -> StoredSource:
        """Persist a new source identity or raise a typed path conflict."""
        normalized = _canonical_path(snapshot.canonical_path)
        with self._sessions.begin() as session:
            existing = session.scalar(
                select(KnowledgeSourceModel).where(
                    KnowledgeSourceModel.canonical_path == normalized.as_posix()
                )
            )
            if existing is not None:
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
                current_revision_id=None,
            )
            session.add(model)
            session.flush()
            return self._stored_source(session, model)

    def begin_run(self, change_count: int) -> IngestionRun:
        """Create a running ingestion record with stable counters."""
        with self._sessions.begin() as session:
            model = IngestionRunModel(
                run_id=str(uuid4()),
                status="running",
                changed_count=change_count,
                failed_count=0,
                error_json=None,
                finished_at=None,
            )
            session.add(model)
            session.flush()
            return IngestionRun(
                run_id=model.run_id,
                status=model.status,
                changed_count=model.changed_count,
                failed_count=model.failed_count,
            )

    def stage_revision(self, revision: RevisionRecord) -> None:
        """Persist a revision without changing active catalog pointers."""
        with self._sessions.begin() as session:
            existing = session.get(KnowledgeRevisionModel, revision.revision_id)
            if existing is None:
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
        activated_at = _utc_now()
        with self._sessions.begin() as session:
            source = session.get(KnowledgeSourceModel, revision.source_id)
            if source is None:
                raise CatalogSourceNotFoundError(revision.source_id)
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
            for node in nodes:
                session.add(KnowledgeNodeModel.from_record(node))
            for entity in entities:
                _ = session.merge(KnowledgeEntityModel.from_record(entity))
            for relation in relations:
                session.add(KnowledgeRelationModel.from_record(relation))
            _ = session.execute(update(IndexGenerationModel).values(active=False))
            session.add(IndexGenerationModel.from_record(generation, activated_at))
            target.status = RevisionStatus.ACTIVE.value
            target.node_count = len(nodes)
            target.triplet_count = len(relations)
            target.activated_at = activated_at
            source.current_revision_id = revision.revision_id
            source.content_hash = revision.content_hash
            source.status = SourceStatus.ACTIVE.value
            source.updated_at = activated_at
            run = session.get(IngestionRunModel, generation.run_id)
            if run is None:
                raise IngestionRunNotFoundError(generation.run_id)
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
