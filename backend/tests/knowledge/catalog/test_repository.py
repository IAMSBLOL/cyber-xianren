# ruff: noqa: INP001

from pathlib import Path
from typing import Protocol

import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from cyber_xianren.knowledge.catalog.models import (
    IndexGenerationModel,
    IngestionRunModel,
    KnowledgeEntityModel,
    KnowledgeNodeModel,
    KnowledgeRelationModel,
    KnowledgeRevisionModel,
)
from cyber_xianren.knowledge.catalog.repository import CatalogRepository
from cyber_xianren.knowledge.domain.models import (
    EntityRecord,
    GenerationRecord,
    NodeRecord,
    RelationRecord,
    RevisionRecord,
    RevisionStatus,
    SourceSnapshot,
    SourceStatus,
)


class CatalogFixture(Protocol):
    database_path: Path
    engine: Engine
    sessions: sessionmaker[Session]
    repository: CatalogRepository


def _snapshot(path: Path, content_hash: str = "source-hash") -> SourceSnapshot:
    return SourceSnapshot(
        canonical_path=path,
        media_type="text/plain",
        extension=".txt",
        size_bytes=12,
        mtime_ns=123,
        content_hash=content_hash,
    )


def _revision(source_id: str, suffix: str) -> RevisionRecord:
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


def _node(revision_id: str, suffix: str) -> NodeRecord:
    return NodeRecord(
        node_id=f"node-{suffix}",
        revision_id=revision_id,
        ordinal=0,
        locator={"page": 1, "path": ("sections", 0)},
        text_hash=f"text-{suffix}",
        metadata={"tags": ("alpha", "beta"), "nested": {"valid": True}},
    )


def _entity(suffix: str) -> EntityRecord:
    return EntityRecord(
        entity_id=f"entity-{suffix}",
        canonical_name=f"Entity {suffix}",
        entity_type="concept",
        properties={"aliases": (suffix, suffix.upper())},
    )


def test_register_list_and_get_source_round_trip(catalog: CatalogFixture) -> None:
    # Given: a canonical source snapshot whose parent path contains dot segments.
    source_path = catalog.database_path.parent / "notes" / ".." / "guide.txt"

    # When: the source is registered and queried through both repository views.
    registered = catalog.repository.register_source(_snapshot(source_path))
    loaded = catalog.repository.get_source_by_path(source_path)
    listed = catalog.repository.list_active_sources()

    # Then: the stable source identity and initial projection round-trip.
    assert loaded == registered
    assert listed == (registered,)
    assert registered.source_id
    assert registered.canonical_path == source_path.resolve()
    assert registered.status is SourceStatus.ACTIVE
    assert registered.content_hash == "source-hash"
    assert registered.current_revision_id is None
    assert registered.current_pipeline_fingerprint is None


def test_activate_revision_persists_json_and_switches_active_state(
    catalog: CatalogFixture,
) -> None:
    # Given: a source, creating run, staged revision, and immutable JSON projections.
    source = catalog.repository.register_source(
        _snapshot(catalog.database_path.parent / "guide.txt")
    )
    run = catalog.repository.begin_run(change_count=1)
    revision = _revision(source.source_id, "a")
    node = _node(revision.revision_id, "a")
    entity = _entity("a")
    relation = RelationRecord(
        relation_id="relation-a",
        subject_entity_id=entity.entity_id,
        predicate="references",
        object_entity_id=entity.entity_id,
        confidence=0.9,
        source_node_id=node.node_id,
        revision_id=revision.revision_id,
    )
    generation = GenerationRecord(
        generation_id="generation-a",
        directory=Path("indexes/generation-a"),
        manifest_hash="manifest-a",
        run_id=run.run_id,
    )
    catalog.repository.stage_revision(revision)

    # When: all projections are activated in one catalog transaction.
    catalog.repository.activate_revision(
        revision=revision,
        nodes=(node,),
        entities=(entity,),
        relations=(relation,),
        generation=generation,
    )

    # Then: source, revision, generation, run, lineage, and JSON are active.
    loaded = catalog.repository.get_source_by_path(source.canonical_path)
    assert loaded is not None
    assert loaded.current_revision_id == revision.revision_id
    assert loaded.current_pipeline_fingerprint == revision.pipeline_fingerprint
    with catalog.sessions() as session:
        revision_model = session.get(KnowledgeRevisionModel, revision.revision_id)
        node_model = session.get(KnowledgeNodeModel, node.node_id)
        generation_model = session.get(IndexGenerationModel, generation.generation_id)
        run_model = session.get(IngestionRunModel, run.run_id)
        assert revision_model is not None
        assert revision_model.status == RevisionStatus.ACTIVE.value
        assert revision_model.node_count == 1
        assert revision_model.triplet_count == 1
        assert node_model is not None
        assert node_model.active is True
        assert node_model.locator_json == {"page": 1, "path": ["sections", 0]}
        assert node_model.metadata_json == {
            "tags": ["alpha", "beta"],
            "nested": {"valid": True},
        }
        assert session.get(KnowledgeEntityModel, entity.entity_id) is not None
        assert session.get(KnowledgeRelationModel, relation.relation_id) is not None
        assert generation_model is not None
        assert generation_model.active is True
        assert run_model is not None
        assert run_model.status == "completed"


def test_failed_activation_rolls_back_prior_active_catalog(
    catalog: CatalogFixture,
) -> None:
    # Given: revision A and its generation are already active.
    source = catalog.repository.register_source(
        _snapshot(catalog.database_path.parent / "guide.txt")
    )
    run_a = catalog.repository.begin_run(change_count=1)
    revision_a = _revision(source.source_id, "a")
    node_a = _node(revision_a.revision_id, "a")
    entity_a = _entity("a")
    catalog.repository.activate_revision(
        revision=revision_a,
        nodes=(node_a,),
        entities=(entity_a,),
        relations=(),
        generation=GenerationRecord(
            "generation-a", Path("indexes/a"), "manifest-a", run_a.run_id
        ),
    )
    run_b = catalog.repository.begin_run(change_count=1)
    revision_b = _revision(source.source_id, "b")
    node_b = _node(revision_b.revision_id, "b")
    catalog.repository.stage_revision(revision_b)
    invalid_relation = RelationRecord(
        relation_id="relation-b",
        subject_entity_id="missing-subject",
        predicate="breaks-fk",
        object_entity_id="missing-object",
        confidence=1.0,
        source_node_id=node_b.node_id,
        revision_id=revision_b.revision_id,
    )

    # When: revision B activation hits a real foreign-key failure at commit.
    with pytest.raises(IntegrityError):
        catalog.repository.activate_revision(
            revision=revision_b,
            nodes=(node_b,),
            entities=(),
            relations=(invalid_relation,),
            generation=GenerationRecord(
                "generation-b", Path("indexes/b"), "manifest-b", run_b.run_id
            ),
        )

    # Then: every active A projection remains active and B is not active.
    with catalog.sessions() as session:
        stored_a = session.get(KnowledgeRevisionModel, revision_a.revision_id)
        stored_b = session.get(KnowledgeRevisionModel, revision_b.revision_id)
        active_generations = session.scalar(
            select(func.count())
            .select_from(IndexGenerationModel)
            .where(IndexGenerationModel.active.is_(True))
        )
        assert stored_a is not None
        assert stored_a.status == RevisionStatus.ACTIVE.value
        assert stored_b is not None
        assert stored_b.status == RevisionStatus.STAGING.value
        stored_node_a = session.get(KnowledgeNodeModel, node_a.node_id)
        assert stored_node_a is not None
        assert stored_node_a.active is True
        assert session.get(KnowledgeNodeModel, node_b.node_id) is None
        stored_generation_a = session.get(IndexGenerationModel, "generation-a")
        assert stored_generation_a is not None
        assert stored_generation_a.active is True
        assert session.get(IndexGenerationModel, "generation-b") is None
        assert active_generations == 1
