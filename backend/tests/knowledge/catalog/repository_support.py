from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from cyber_xianren.knowledge.catalog.repository import CatalogRepository
from cyber_xianren.knowledge.domain.models import (
    EntityRecord,
    NodeRecord,
    RevisionRecord,
    RevisionStatus,
    SourceSnapshot,
)


@dataclass(frozen=True, slots=True)
class CatalogFixture:
    database_path: Path
    engine: Engine
    sessions: sessionmaker[Session]
    repository: CatalogRepository


def make_snapshot(path: Path, content_hash: str = "source-hash") -> SourceSnapshot:
    return SourceSnapshot(
        canonical_path=path,
        media_type="text/plain",
        extension=".txt",
        size_bytes=12,
        mtime_ns=123,
        content_hash=content_hash,
    )


def make_revision(source_id: str, suffix: str) -> RevisionRecord:
    return RevisionRecord(
        revision_id=f"revision-{suffix}",
        source_id=source_id,
        content_hash=f"hash-{suffix}",
        parser_fingerprint="parser:1",
        pipeline_fingerprint=f"pipeline:{suffix}",
        embedding_fingerprint="embedding:1",
        extractor_fingerprint="extractor:1",
        status=RevisionStatus.STAGING,
    )


def make_node(revision_id: str, suffix: str) -> NodeRecord:
    return NodeRecord(
        node_id=f"node-{suffix}",
        revision_id=revision_id,
        ordinal=0,
        locator={"page": 1, "path": ("sections", 0)},
        text_hash=f"text-{suffix}",
        metadata={"tags": ("alpha", "beta"), "nested": {"valid": True}},
    )


def make_entity(suffix: str) -> EntityRecord:
    return EntityRecord(
        entity_id=f"entity-{suffix}",
        canonical_name=f"Entity {suffix}",
        entity_type="concept",
        properties={"aliases": (suffix, suffix.upper())},
    )
