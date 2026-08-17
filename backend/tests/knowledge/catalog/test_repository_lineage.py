from pathlib import Path

import pytest
from sqlalchemy import func, select

from cyber_xianren.knowledge.catalog.models import (
    IndexGenerationModel,
    KnowledgeNodeModel,
    KnowledgeRevisionModel,
)
from cyber_xianren.knowledge.catalog.repository import CatalogProjectionLineageError
from cyber_xianren.knowledge.domain.models import (
    GenerationRecord,
    NodeRecord,
    RelationRecord,
)

from .repository_support import (
    CatalogFixture,
    make_node,
    make_revision,
    make_snapshot,
)


@pytest.mark.parametrize(
    ("nodes", "relations"),
    [
        ((make_node("foreign-revision", "lineage"),), ()),
        (
            (make_node("revision-lineage", "lineage"),),
            (
                RelationRecord(
                    "relation-lineage",
                    "entity-a",
                    "references",
                    "entity-b",
                    1.0,
                    "node-lineage",
                    "foreign-revision",
                ),
            ),
        ),
        (
            (make_node("revision-lineage", "lineage"),),
            (
                RelationRecord(
                    "relation-lineage",
                    "entity-a",
                    "references",
                    "entity-b",
                    1.0,
                    "missing-node",
                    "revision-lineage",
                ),
            ),
        ),
    ],
)
def test_invalid_projection_lineage_has_no_active_state_mutation(
    catalog: CatalogFixture,
    nodes: tuple[NodeRecord, ...],
    relations: tuple[RelationRecord, ...],
) -> None:
    # Given: a source/run and projections that do not belong to the revision.
    source = catalog.repository.register_source(
        make_snapshot(catalog.database_path.parent / "lineage.txt")
    )
    run = catalog.repository.begin_run(change_count=1)
    revision = make_revision(source.source_id, "lineage")

    # When: activation receives invalid node or relation lineage.
    with pytest.raises(CatalogProjectionLineageError):
        catalog.repository.activate_revision(
            revision=revision,
            nodes=nodes,
            entities=(),
            relations=relations,
            generation=GenerationRecord(
                "generation-lineage",
                Path("indexes/lineage"),
                "manifest-lineage",
                run.run_id,
            ),
        )

    # Then: validation leaves revision, nodes, and generation unpersisted.
    loaded = catalog.repository.get_source_by_path(source.canonical_path)
    assert loaded is not None
    assert loaded.current_revision_id is None
    with catalog.sessions() as session:
        assert session.get(KnowledgeRevisionModel, revision.revision_id) is None
        assert session.scalar(select(func.count()).select_from(KnowledgeNodeModel)) == 0
        assert session.get(IndexGenerationModel, "generation-lineage") is None
