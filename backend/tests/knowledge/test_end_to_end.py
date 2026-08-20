from pathlib import Path

from cyber_xianren.knowledge.domain.models import RetrievalMode
from cyber_xianren.knowledge.indexes.property_graph import LocalPropertyGraphIndex
from cyber_xianren.knowledge.indexes.providers import build_test_providers
from cyber_xianren.knowledge.indexes.vector import LocalVectorIndex
from cyber_xianren.knowledge.ingestion.pipeline import KnowledgeIngestionPipeline
from cyber_xianren.knowledge.ingestion.readers import ReaderRegistry
from cyber_xianren.knowledge.query.context import build_query_result
from cyber_xianren.knowledge.query.fusion import reciprocal_rank_fusion
from cyber_xianren.knowledge.query.keyword import LocalKeywordRetriever


def test_four_format_offline_ingestion_and_joint_citations(tmp_path: Path) -> None:
    root = Path(__file__).parent.parent / "fixtures" / "knowledge"
    providers = build_test_providers()
    reader = ReaderRegistry.default()
    pipeline = KnowledgeIngestionPipeline(128, 0, providers.embed_model, ())
    vector = LocalVectorIndex.create_empty(providers.embed_model)
    graph = LocalPropertyGraphIndex.create_empty(
        embed_model=providers.embed_model,
        llm=providers.llm,
    )
    source_paths = {
        f"source-{name.replace('.', '-')}": root / name
        for name in ("sample.json", "sample.pdf", "sample.docx", "sample.txt")
    }
    all_nodes = []
    for name, path in source_paths.items():
        source_id = next(key for key, value in source_paths.items() if value == path)
        revision_id = f"revision-{path.name.replace('.', '-')}"
        document = reader.read(source_id=source_id, revision_id=revision_id, path=path)
        nodes = pipeline.run(document)
        vector.upsert_revision(nodes, source_id)
        graph.upsert_revision(nodes, source_id)
        all_nodes.extend(nodes)

    vector.persist(tmp_path / "vector")
    graph.persist(tmp_path / "graph")
    vector = LocalVectorIndex.load(tmp_path / "vector", providers.embed_model)
    graph = LocalPropertyGraphIndex.load(
        tmp_path / "graph",
        embed_model=providers.embed_model,
        llm=providers.llm,
    )
    allowed = frozenset(node.node_id for node in all_nodes)
    keyword = LocalKeywordRetriever.from_docstore(vector.docstore)
    channels = (
        vector.retrieve("Cyber Xianren", allowed, 8),
        keyword.retrieve("Cyber Xianren", allowed, 8),
        graph.retrieve("Cyber Xianren", allowed, (), (), 1, 8),
    )
    fused = reciprocal_rank_fusion(channels, top_k=8)
    result = build_query_result(
        fused,
        source_path_for=lambda source_id: source_paths.get(source_id),
        explain=True,
    )

    assert all(channels)
    assert result.citations
    assert result.explanation == {"candidate_count": len(result.candidates)}
    assert all(RetrievalMode.GRAPH in candidate.scores for candidate in channels[2])
    assert {key for node in all_nodes for key in node.metadata["locator"]} >= {
        "json_path",
        "page",
        "paragraph",
        "line_start",
    }
