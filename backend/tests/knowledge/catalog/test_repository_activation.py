from pathlib import Path

import pytest
from sqlalchemy import func, select

from cyber_xianren.knowledge.catalog.models import (
    IndexGenerationModel,
    IngestionRunModel,
    KnowledgeEntityModel,
    KnowledgeNodeModel,
    KnowledgeRelationModel,
    KnowledgeRevisionModel,
)
from cyber_xianren.knowledge.catalog.repository import GenerationConflictError
from cyber_xianren.knowledge.domain.models import (
    GenerationRecord,
    RelationRecord,
    RevisionStatus,
)

from .repository_support import (
    CatalogFixture,
    make_entity,
    make_node,
    make_revision,
    make_snapshot,
)


def test_activate_revision_persists_json_and_switches_active_state(
    catalog: CatalogFixture,
) -> None:
    # Given: a source, creating run, staged revision, and immutable JSON projections.
    source = catalog.repository.register_source(
        make_snapshot(catalog.database_path.parent / "guide.txt")
    )
    run = catalog.repository.begin_run(change_count=1)
    revision = make_revision(source.source_id, "a")
    node = make_node(revision.revision_id, "a")
    entity = make_entity("a")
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


def test_activate_revision_reuses_generation_on_exact_retry(
    catalog: CatalogFixture,
) -> None:
    # Given: a revision and generation that completed activation once.
    source = catalog.repository.register_source(
        make_snapshot(catalog.database_path.parent / "retry.txt")
    )
    run = catalog.repository.begin_run(change_count=1)
    revision = make_revision(source.source_id, "retry")
    node = make_node(revision.revision_id, "retry")
    generation = GenerationRecord(
        "generation-retry", Path("indexes/retry"), "manifest-retry", run.run_id
    )
    catalog.repository.activate_revision(
        revision=revision,
        nodes=(node,),
        entities=(),
        relations=(),
        generation=generation,
    )
    with catalog.sessions() as session:
        stored = session.get(IndexGenerationModel, generation.generation_id)
        assert stored is not None
        original_created_at = stored.created_at

    # When: the caller retries the exact completed activation.
    catalog.repository.activate_revision(
        revision=revision,
        nodes=(node,),
        entities=(),
        relations=(),
        generation=generation,
    )

    # Then: the existing row is reused and remains the sole active generation.
    with catalog.sessions() as session:
        retried = session.get(IndexGenerationModel, generation.generation_id)
        active_count = session.scalar(
            select(func.count())
            .select_from(IndexGenerationModel)
            .where(IndexGenerationModel.active.is_(True))
        )
        assert retried is not None
        assert retried.created_at == original_created_at
        assert retried.active is True
        assert active_count == 1


@pytest.mark.parametrize(
    ("directory", "manifest_hash", "different_run"),
    [
        (Path("indexes/other"), "manifest-a", False),
        (Path("indexes/a"), "manifest-other", False),
        (Path("indexes/a"), "manifest-a", True),
    ],
)
def test_activate_revision_rejects_generation_metadata_conflict(
    catalog: CatalogFixture,
    directory: Path,
    manifest_hash: str,
    *,
    different_run: bool,
) -> None:
    # Given: an active generation whose identity already owns immutable metadata.
    source = catalog.repository.register_source(
        make_snapshot(catalog.database_path.parent / "conflict.txt")
    )
    run = catalog.repository.begin_run(change_count=1)
    revision = make_revision(source.source_id, "conflict")
    node = make_node(revision.revision_id, "conflict")
    generation = GenerationRecord(
        "generation-conflict", Path("indexes/a"), "manifest-a", run.run_id
    )
    catalog.repository.activate_revision(
        revision=revision,
        nodes=(node,),
        entities=(),
        relations=(),
        generation=generation,
    )
    requested = GenerationRecord(
        generation.generation_id,
        directory,
        manifest_hash,
        "missing-run" if different_run else run.run_id,
    )

    # When: the identity is retried with a different directory, hash, or run.
    with pytest.raises(GenerationConflictError) as raised:
        catalog.repository.activate_revision(
            revision=revision,
            nodes=(node,),
            entities=(),
            relations=(),
            generation=requested,
        )

    # Then: the typed conflict identifies the generation.
    assert raised.value.generation_id == generation.generation_id


def test_activate_revision_supersedes_prior_revision_and_generation(
    catalog: CatalogFixture,
) -> None:
    # Given: revision A is the active projection for a source.
    source = catalog.repository.register_source(
        make_snapshot(catalog.database_path.parent / "supersede.txt")
    )
    run_a = catalog.repository.begin_run(change_count=1)
    revision_a = make_revision(source.source_id, "supersede-a")
    node_a = make_node(revision_a.revision_id, "supersede-a")
    catalog.repository.activate_revision(
        revision=revision_a,
        nodes=(node_a,),
        entities=(),
        relations=(),
        generation=GenerationRecord(
            "generation-supersede-a",
            Path("indexes/supersede-a"),
            "manifest-supersede-a",
            run_a.run_id,
        ),
    )
    run_b = catalog.repository.begin_run(change_count=1)
    revision_b = make_revision(source.source_id, "supersede-b")
    node_b = make_node(revision_b.revision_id, "supersede-b")

    # When: revision B is activated for the same source.
    catalog.repository.activate_revision(
        revision=revision_b,
        nodes=(node_b,),
        entities=(),
        relations=(),
        generation=GenerationRecord(
            "generation-supersede-b",
            Path("indexes/supersede-b"),
            "manifest-supersede-b",
            run_b.run_id,
        ),
    )

    # Then: A is superseded and inactive while B owns active state.
    with catalog.sessions() as session:
        stored_a = session.get(KnowledgeRevisionModel, revision_a.revision_id)
        stored_b = session.get(KnowledgeRevisionModel, revision_b.revision_id)
        stored_node_a = session.get(KnowledgeNodeModel, node_a.node_id)
        stored_node_b = session.get(KnowledgeNodeModel, node_b.node_id)
        generation_a = session.get(IndexGenerationModel, "generation-supersede-a")
        generation_b = session.get(IndexGenerationModel, "generation-supersede-b")
        assert stored_a is not None
        assert stored_a.status == RevisionStatus.SUPERSEDED.value
        assert stored_b is not None
        assert stored_b.status == RevisionStatus.ACTIVE.value
        assert stored_node_a is not None
        assert stored_node_a.active is False
        assert stored_node_b is not None
        assert stored_node_b.active is True
        assert generation_a is not None
        assert generation_a.active is False
        assert generation_b is not None
        assert generation_b.active is True
