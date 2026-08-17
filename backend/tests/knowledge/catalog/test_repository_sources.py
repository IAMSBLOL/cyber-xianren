from pathlib import Path

import pytest

from cyber_xianren.knowledge.catalog.models import KnowledgeNodeModel
from cyber_xianren.knowledge.catalog.repository import SourcePathConflictError
from cyber_xianren.knowledge.domain.models import GenerationRecord, SourceStatus

from .repository_support import CatalogFixture, make_node, make_revision, make_snapshot


def test_register_list_and_get_source_round_trip(catalog: CatalogFixture) -> None:
    # Given: a canonical source snapshot whose parent path contains dot segments.
    source_path = catalog.database_path.parent / "notes" / ".." / "guide.txt"

    # When: the source is registered and queried through both repository views.
    registered = catalog.repository.register_source(make_snapshot(source_path))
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


def test_register_source_rejects_duplicate_canonical_path(
    catalog: CatalogFixture,
) -> None:
    # Given: a source path is already registered.
    source_path = catalog.database_path.parent / "duplicate.txt"
    _ = catalog.repository.register_source(make_snapshot(source_path))

    # When: an equivalent canonical path is registered again.
    with pytest.raises(SourcePathConflictError) as raised:
        _ = catalog.repository.register_source(
            make_snapshot(source_path.parent / "." / source_path.name)
        )

    # Then: the typed conflict exposes the normalized path.
    assert raised.value.canonical_path == source_path.resolve()


def test_mark_source_deleted_deactivates_current_nodes(
    catalog: CatalogFixture,
) -> None:
    # Given: a source has one active revision and node.
    source = catalog.repository.register_source(
        make_snapshot(catalog.database_path.parent / "deleted.txt")
    )
    run = catalog.repository.begin_run(change_count=1)
    revision = make_revision(source.source_id, "deleted")
    node = make_node(revision.revision_id, "deleted")
    catalog.repository.activate_revision(
        revision=revision,
        nodes=(node,),
        entities=(),
        relations=(),
        generation=GenerationRecord(
            "generation-deleted",
            Path("indexes/deleted"),
            "manifest-deleted",
            run.run_id,
        ),
    )

    # When: the source is marked deleted.
    catalog.repository.mark_source_deleted(source.source_id)

    # Then: the source pointer is cleared and its node is inactive.
    loaded = catalog.repository.get_source_by_path(source.canonical_path)
    assert loaded is not None
    assert loaded.status is SourceStatus.DELETED
    assert loaded.current_revision_id is None
    with catalog.sessions() as session:
        stored_node = session.get(KnowledgeNodeModel, node.node_id)
        assert stored_node is not None
        assert stored_node.active is False
