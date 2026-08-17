"""Typed mutable ORM models for the SQLite knowledge catalog."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Self, final

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator
from typing_extensions import override

from cyber_xianren.knowledge.domain.models import (
    EntityRecord,
    GenerationRecord,
    JsonCompatibleValue,
    NodeRecord,
    RelationRecord,
    RevisionRecord,
    to_json_compatible,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class NaiveCatalogDateTimeError(ValueError):
    """A catalog datetime crossed persistence without timezone information."""

    value: datetime

    @override
    def __str__(self) -> str:
        return f"catalog datetime must be timezone-aware: {self.value!r}"


@final
class UtcDateTime(TypeDecorator[datetime]):
    """Normalize storage to UTC and expose only timezone-aware UTC values."""

    impl = DateTime
    cache_ok = True

    @override
    def process_bind_param(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        """Normalize an aware value to naive UTC for SQLite storage."""
        _ = dialect
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise NaiveCatalogDateTimeError(value)
        return value.astimezone(UTC).replace(tzinfo=None)

    @override
    def process_result_value(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        """Attach or normalize UTC when loading a stored value."""
        _ = dialect
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class CatalogBase(DeclarativeBase):
    """Declarative metadata for the mutable catalog persistence layer."""


class KnowledgeSourceModel(CatalogBase):
    """Mutable persistence state for a tracked knowledge source."""

    __tablename__: str = "knowledge_source"

    source_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    canonical_path: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String, nullable=False)
    media_type: Mapped[str] = mapped_column(String, nullable=False)
    extension: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    mtime_ns: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    current_revision_id: Mapped[str | None] = mapped_column(
        ForeignKey("knowledge_revision.revision_id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime(), default=_utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime(), default=_utc_now, onupdate=_utc_now, nullable=False
    )


class KnowledgeRevisionModel(CatalogBase):
    """Mutable persistence state for one indexable source revision."""

    __tablename__: str = "knowledge_revision"
    __table_args__: tuple[UniqueConstraint] = (
        UniqueConstraint(
            "source_id",
            "content_hash",
            "pipeline_fingerprint",
            name="uq_revision_source_content_pipeline",
        ),
    )

    revision_id: Mapped[str] = mapped_column(String, primary_key=True)
    source_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_source.source_id"), nullable=False
    )
    content_hash: Mapped[str] = mapped_column(String, nullable=False)
    parser_fingerprint: Mapped[str] = mapped_column(String, nullable=False)
    pipeline_fingerprint: Mapped[str] = mapped_column(String, nullable=False)
    embedding_fingerprint: Mapped[str] = mapped_column(String, nullable=False)
    extractor_fingerprint: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    node_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    triplet_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_json: Mapped[JsonCompatibleValue | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime(), default=_utc_now, nullable=False
    )
    activated_at: Mapped[datetime | None] = mapped_column(UtcDateTime(), nullable=True)

    @classmethod
    def from_record(cls, revision: RevisionRecord) -> Self:
        """Create a mutable persistence row from a revision record."""
        return cls(
            revision_id=revision.revision_id,
            source_id=revision.source_id,
            content_hash=revision.content_hash,
            parser_fingerprint=revision.parser_fingerprint,
            pipeline_fingerprint=revision.pipeline_fingerprint,
            embedding_fingerprint=revision.embedding_fingerprint,
            extractor_fingerprint=revision.extractor_fingerprint,
            status=revision.status.value,
        )


class KnowledgeNodeModel(CatalogBase):
    """Mutable query projection for revision node lineage."""

    __tablename__: str = "knowledge_node"
    __table_args__: tuple[UniqueConstraint] = (
        UniqueConstraint("revision_id", "ordinal", name="uq_node_revision_ordinal"),
    )

    node_id: Mapped[str] = mapped_column(String, primary_key=True)
    revision_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_revision.revision_id"), nullable=False
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    locator_json: Mapped[JsonCompatibleValue] = mapped_column(JSON, nullable=False)
    text_hash: Mapped[str] = mapped_column(String, nullable=False)
    metadata_json: Mapped[JsonCompatibleValue] = mapped_column(JSON, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    @classmethod
    def from_record(cls, node: NodeRecord) -> Self:
        """Create an active persistence row at the JSON boundary."""
        return cls(
            node_id=node.node_id,
            revision_id=node.revision_id,
            ordinal=node.ordinal,
            locator_json=to_json_compatible(node.locator),
            text_hash=node.text_hash,
            metadata_json=to_json_compatible(node.metadata),
            active=True,
        )


class KnowledgeEntityModel(CatalogBase):
    """Mutable diagnostic projection for a graph entity."""

    __tablename__: str = "knowledge_entity"

    entity_id: Mapped[str] = mapped_column(String, primary_key=True)
    canonical_name: Mapped[str] = mapped_column(String, nullable=False)
    entity_type: Mapped[str] = mapped_column(String, nullable=False)
    properties_json: Mapped[JsonCompatibleValue] = mapped_column(JSON, nullable=False)

    @classmethod
    def from_record(cls, entity: EntityRecord) -> Self:
        """Create a persistence row at the JSON boundary."""
        return cls(
            entity_id=entity.entity_id,
            canonical_name=entity.canonical_name,
            entity_type=entity.entity_type,
            properties_json=to_json_compatible(entity.properties),
        )


class KnowledgeRelationModel(CatalogBase):
    """Mutable diagnostic projection for a graph relation."""

    __tablename__: str = "knowledge_relation"

    relation_id: Mapped[str] = mapped_column(String, primary_key=True)
    subject_entity_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_entity.entity_id"), nullable=False
    )
    predicate: Mapped[str] = mapped_column(String, nullable=False)
    object_entity_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_entity.entity_id"), nullable=False
    )
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    source_node_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_node.node_id"), nullable=False
    )
    revision_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_revision.revision_id"), nullable=False
    )

    @classmethod
    def from_record(cls, relation: RelationRecord) -> Self:
        """Create a persistence row from a relation record."""
        return cls(
            relation_id=relation.relation_id,
            subject_entity_id=relation.subject_entity_id,
            predicate=relation.predicate,
            object_entity_id=relation.object_entity_id,
            confidence=relation.confidence,
            source_node_id=relation.source_node_id,
            revision_id=relation.revision_id,
        )


class IngestionRunModel(CatalogBase):
    """Mutable counters and state for one ingestion run."""

    __tablename__: str = "ingestion_run"

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    changed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_json: Mapped[JsonCompatibleValue | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        UtcDateTime(), default=_utc_now, nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime(), nullable=True)


class IndexGenerationModel(CatalogBase):
    """Mutable activation state for one complete index generation."""

    __tablename__: str = "index_generation"

    generation_id: Mapped[str] = mapped_column(String, primary_key=True)
    directory: Mapped[str] = mapped_column(String, nullable=False)
    manifest_hash: Mapped[str] = mapped_column(String, nullable=False)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("ingestion_run.run_id"), nullable=False
    )
    active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime(), default=_utc_now, nullable=False
    )
    activated_at: Mapped[datetime | None] = mapped_column(UtcDateTime(), nullable=True)

    @classmethod
    def from_record(cls, generation: GenerationRecord, activated_at: datetime) -> Self:
        """Create an active persistence row from a generation record."""
        return cls(
            generation_id=generation.generation_id,
            directory=generation.directory.as_posix(),
            manifest_hash=generation.manifest_hash,
            run_id=generation.run_id,
            active=True,
            activated_at=activated_at,
        )
