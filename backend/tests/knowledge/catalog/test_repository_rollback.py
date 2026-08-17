from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from cyber_xianren.knowledge.catalog.models import (
    IndexGenerationModel,
    KnowledgeNodeModel,
    KnowledgeRevisionModel,
)
from cyber_xianren.knowledge.catalog.repository import IngestionRunNotFoundError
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


def test_failed_activation_rolls_back_prior_active_catalog(
    catalog: CatalogFixture,
) -> None:
    # Given: revision A and its generation are already active.
    source = catalog.repository.register_source(
        make_snapshot(catalog.database_path.parent / "guide.txt")
    )
    run_a = catalog.repository.begin_run(change_count=1)
    revision_a = make_revision(source.source_id, "a")
    node_a = make_node(revision_a.revision_id, "a")
    entity_a = make_entity("a")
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
    revision_b = make_revision(source.source_id, "b")
    node_b = make_node(revision_b.revision_id, "b")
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


def test_missing_run_activation_preserves_prior_active_catalog(
    catalog: CatalogFixture,
) -> None:
    # Given: revision A is active and revision B references a nonexistent run.
    source = catalog.repository.register_source(
        make_snapshot(catalog.database_path.parent / "missing-run.txt")
    )
    run_a = catalog.repository.begin_run(change_count=1)
    revision_a = make_revision(source.source_id, "a")
    node_a = make_node(revision_a.revision_id, "a")
    catalog.repository.activate_revision(
        revision=revision_a,
        nodes=(node_a,),
        entities=(),
        relations=(),
        generation=GenerationRecord(
            "generation-a", Path("indexes/a"), "manifest-a", run_a.run_id
        ),
    )
    revision_b = make_revision(source.source_id, "b")

    # When: revision B activation references a missing creating run.
    with pytest.raises(IngestionRunNotFoundError):
        catalog.repository.activate_revision(
            revision=revision_b,
            nodes=(make_node(revision_b.revision_id, "b"),),
            entities=(),
            relations=(),
            generation=GenerationRecord(
                "generation-b", Path("indexes/b"), "manifest-b", "missing-run"
            ),
        )

    # Then: revision A, its node, and its generation remain active.
    with catalog.sessions() as session:
        stored_a = session.get(KnowledgeRevisionModel, revision_a.revision_id)
        stored_b = session.get(KnowledgeRevisionModel, revision_b.revision_id)
        node_model = session.get(KnowledgeNodeModel, node_a.node_id)
        generation_a = session.get(IndexGenerationModel, "generation-a")
        assert stored_a is not None
        assert stored_a.status == RevisionStatus.ACTIVE.value
        assert stored_b is None
        assert node_model is not None
        assert node_model.active is True
        assert generation_a is not None
        assert generation_a.active is True
        assert session.get(IndexGenerationModel, "generation-b") is None
