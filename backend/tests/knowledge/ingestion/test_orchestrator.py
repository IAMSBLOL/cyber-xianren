from pathlib import Path

from llama_index.core.schema import TextNode

from cyber_xianren.knowledge.domain.models import (
    CanonicalDocument,
    ChangeItem,
    ChangeKind,
    ChangeSet,
    IngestionRun,
    SourceStatus,
    StoredSource,
    SourceSnapshot,
)
from cyber_xianren.knowledge.ingestion.orchestrator import (
    KnowledgeIngestionOrchestrator,
)


class FakeCatalog:
    def __init__(self) -> None:
        self.run = IngestionRun("run-1", "running", 0, 0)
        self.deleted: list[str] = []
        self.failed: list[str] = []

    def begin_run(self, change_count: int) -> IngestionRun:
        return self.run

    def mark_source_deleted(self, source_id: str) -> None:
        self.deleted.append(source_id)

    def mark_run_failed(self, run_id: str, error: dict[str, str]) -> None:
        self.failed.append(run_id)


class FakeGenerations:
    def create_staging(self, run_id: str) -> Path:
        return Path("staging")

    def activate(self, staged: Path, manifest: object) -> Path:
        return staged / "active"


class FakeIndex:
    def __init__(self) -> None:
        self.deleted: list[str] = []
        self.upserted: list[str] = []

    def delete_revision(self, ref_doc_id: str) -> None:
        self.deleted.append(ref_doc_id)

    def upsert_revision(self, nodes: tuple[TextNode, ...], ref_doc_id: str) -> None:
        self.upserted.append(ref_doc_id)

    def persist(self, directory: Path) -> None:
        _ = directory


class FailingGraph(FakeIndex):
    def upsert_revision(self, nodes: tuple[TextNode, ...], ref_doc_id: str) -> None:
        _ = (nodes, ref_doc_id)
        raise RuntimeError("graph staging failed")


class AddedCatalog(FakeCatalog):
    def __init__(self) -> None:
        super().__init__()
        self.source = StoredSource(
            "source-1",
            Path("fixture.txt"),
            SourceStatus.ACTIVE,
            None,
            None,
            None,
        )
        self.activated: list[str] = []

    def register_source(self, snapshot: SourceSnapshot) -> StoredSource:
        _ = snapshot
        return self.source

    def stage_revision(self, revision: object) -> None:
        _ = revision

    def activate_revision(self, *, revision: object, nodes: tuple[object, ...], entities: tuple[object, ...], relations: tuple[object, ...], generation: object) -> None:
        _ = (nodes, entities, relations, generation)
        self.activated.append(revision.revision_id)


class AddedReader:
    def __init__(self) -> None:
        self.calls = 0

    def read(self, *, source_id: str, revision_id: str, path: Path) -> CanonicalDocument:
        self.calls += 1
        return CanonicalDocument(source_id, revision_id, source_id, "text/plain", path, (), {})


class AddedPipeline:
    def run(self, document: CanonicalDocument) -> tuple[TextNode, ...]:
        return (TextNode(text=document.revision_id, id_=f"node-{document.revision_id}"),)


def make_orchestrator(
    catalog: FakeCatalog, vector: FakeIndex, graph: FakeIndex
) -> KnowledgeIngestionOrchestrator:
    return KnowledgeIngestionOrchestrator(
        catalog=catalog,
        generations=FakeGenerations(),
        reader=object(),
        pipeline=object(),
        vector=vector,
        graph=graph,
        parser_fingerprint="parser",
        embedding_fingerprint="embedding",
        extractor_fingerprint="extractor",
        pipeline_fingerprint="pipeline",
    )


def test_incremental_added_unchanged_changed_deleted_flow() -> None:
    catalog = AddedCatalog()
    vector = FakeIndex()
    graph = FakeIndex()
    reader = AddedReader()
    pipeline = AddedPipeline()
    orchestrator = KnowledgeIngestionOrchestrator(
        catalog=catalog,
        generations=FakeGenerations(),
        reader=reader,
        pipeline=pipeline,
        vector=vector,
        graph=graph,
        parser_fingerprint="parser",
        embedding_fingerprint="embedding",
        extractor_fingerprint="extractor",
        pipeline_fingerprint="pipeline",
    )
    snapshot_a = SourceSnapshot(Path("fixture.txt"), "text/plain", ".txt", 1, 1, "hash-a")
    added = orchestrator.ingest(ChangeSet((ChangeItem(ChangeKind.ADDED, snapshot_a, None),)))
    assert added.added == 1
    assert reader.calls == 1
    assert vector.upserted == ["source-1"]
    assert graph.upserted == ["source-1"]

    unchanged = orchestrator.ingest(ChangeSet((ChangeItem(ChangeKind.UNCHANGED, None, catalog.source),)))
    assert unchanged.unchanged == 1
    assert reader.calls == 1

    snapshot_b = SourceSnapshot(Path("fixture.txt"), "text/plain", ".txt", 2, 2, "hash-b")
    changed = orchestrator.ingest(ChangeSet((ChangeItem(ChangeKind.CHANGED, snapshot_b, catalog.source),)))
    assert changed.changed == 1
    assert reader.calls == 2
    assert vector.deleted == ["source-1"]
    assert graph.deleted == ["source-1"]

    deleted = orchestrator.ingest(ChangeSet((ChangeItem(ChangeKind.DELETED, None, catalog.source),)))
    assert deleted.deleted == 1
    assert vector.deleted == ["source-1", "source-1"]
    assert graph.deleted == ["source-1", "source-1"]


def test_graph_failure_marks_run_failed_without_catalog_activation() -> None:
    catalog = AddedCatalog()
    vector = FakeIndex()
    graph = FailingGraph()
    orchestrator = KnowledgeIngestionOrchestrator(
        catalog=catalog,
        generations=FakeGenerations(),
        reader=AddedReader(),
        pipeline=AddedPipeline(),
        vector=vector,
        graph=graph,
        parser_fingerprint="parser",
        embedding_fingerprint="embedding",
        extractor_fingerprint="extractor",
        pipeline_fingerprint="pipeline",
    )

    try:
        orchestrator.ingest(
            ChangeSet(
                (
                    ChangeItem(
                        ChangeKind.ADDED,
                        SourceSnapshot(Path("fixture.txt"), "text/plain", ".txt", 1, 1, "hash"),
                        None,
                    ),
                )
            )
        )
    except RuntimeError:
        pass
    else:
        raise AssertionError("graph failure must propagate")

    assert catalog.failed == ["run-1"]
    assert catalog.activated == []


def test_unchanged_sources_skip_all_index_and_reader_work() -> None:
    catalog = FakeCatalog()
    vector = FakeIndex()
    graph = FakeIndex()

    result = make_orchestrator(catalog, vector, graph).ingest(
        ChangeSet((ChangeItem(ChangeKind.UNCHANGED, None, None),))
    )

    assert result.unchanged == 1
    assert vector.deleted == []
    assert graph.deleted == []
    assert catalog.failed == []


def test_deleted_sources_remove_both_indexes_and_mark_catalog() -> None:
    source = StoredSource(
        source_id="source-1",
        canonical_path=Path("fixture.txt"),
        status=SourceStatus.ACTIVE,
        content_hash="hash",
        current_revision_id="revision-1",
        current_pipeline_fingerprint="pipeline",
    )
    catalog = FakeCatalog()
    vector = FakeIndex()
    graph = FakeIndex()

    result = make_orchestrator(catalog, vector, graph).ingest(
        ChangeSet((ChangeItem(ChangeKind.DELETED, None, source),))
    )

    assert result.deleted == 1
    assert vector.deleted == ["source-1"]
    assert graph.deleted == ["source-1"]
    assert catalog.deleted == ["source-1"]
