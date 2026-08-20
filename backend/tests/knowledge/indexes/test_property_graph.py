from pathlib import Path

from llama_index.core.embeddings import MockEmbedding
from llama_index.core.llms import MockLLM
from llama_index.core.schema import TextNode

from cyber_xianren.knowledge.indexes.property_graph import LocalPropertyGraphIndex


def graph_node(node_id: str, text: str) -> TextNode:
    return TextNode(
        id_=node_id,
        text=text,
        metadata={
            "source_id": "source-1",
            "revision_id": "revision-1",
            "locator": {"paragraph": 1},
        },
    )


def test_property_graph_persists_and_reloads_lineage(tmp_path: Path) -> None:
    index = LocalPropertyGraphIndex.create_empty(
        embed_model=MockEmbedding(embed_dim=8),
        llm=MockLLM(),
    )
    index.upsert_revision((graph_node("node-1", "phoenix archive"),), "source-1")
    index.persist(tmp_path)

    reloaded = LocalPropertyGraphIndex.load(
        tmp_path,
        embed_model=MockEmbedding(embed_dim=8),
        llm=MockLLM(),
    )
    results = reloaded.retrieve("phoenix", frozenset({"node-1"}), (), (), 1, 3)

    assert results
    assert results[0].node_id == "node-1"
    assert results[0].source_id == "source-1"
    assert results[0].revision_id == "revision-1"


def test_property_graph_deletes_ref_doc(tmp_path: Path) -> None:
    index = LocalPropertyGraphIndex.create_empty(
        embed_model=MockEmbedding(embed_dim=8),
        llm=MockLLM(),
    )
    index.upsert_revision((graph_node("node-1", "phoenix archive"),), "source-1")
    index.delete_revision("source-1")

    assert index.retrieve("phoenix", frozenset({"node-1"}), (), (), 1, 3) == ()
