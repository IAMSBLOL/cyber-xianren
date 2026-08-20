from pathlib import Path

from cyber_xianren.knowledge.domain.models import GenerationRecord, MetadataFilter

from .repository_support import make_node, make_revision, make_snapshot


def test_resolve_node_ids_composes_identity_and_json_filters(catalog) -> None:
    source = catalog.repository.register_source(
        make_snapshot(catalog.database_path.parent / "filter.txt")
    )
    run = catalog.repository.begin_run(change_count=1)
    revision = make_revision(source.source_id, "filter")
    node = make_node(revision.revision_id, "filter")
    catalog.repository.activate_revision(
        revision=revision,
        nodes=(node,),
        entities=(),
        relations=(),
        generation=GenerationRecord(
            "generation-filter", Path("indexes/filter"), "hash", run.run_id
        ),
    )

    assert catalog.repository.resolve_node_ids() == frozenset({node.node_id})
    assert catalog.repository.resolve_node_ids(
        (MetadataFilter("source_id", source.source_id),)
    ) == frozenset({node.node_id})
    assert catalog.repository.resolve_node_ids(
        (MetadataFilter("tags", ("alpha", "beta")),)
    ) == frozenset({node.node_id})
    assert catalog.repository.resolve_node_ids(
        (MetadataFilter("tags", ("other",)),)
    ) == frozenset()
