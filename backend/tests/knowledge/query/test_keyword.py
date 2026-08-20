from llama_index.core.schema import TextNode
from llama_index.core.storage.docstore import SimpleDocumentStore

from cyber_xianren.knowledge.domain.models import RetrievalMode
from cyber_xianren.knowledge.query.keyword import LocalKeywordRetriever


def keyword_node(node_id: str, text: str, source_id: str) -> TextNode:
    return TextNode(
        id_=node_id,
        text=text,
        metadata={
            "source_id": source_id,
            "revision_id": f"rev-{source_id}",
            "locator": {"json_path": f"$.{node_id}"},
        },
    )


def test_keyword_retriever_rebuilds_from_docstore_with_stable_scores() -> None:
    docstore = SimpleDocumentStore()
    docstore.add_documents(
        (
            keyword_node("n1", "phoenix phoenix archive", "s1"),
            keyword_node("n2", "ordinary archive", "s2"),
        )
    )
    retriever = LocalKeywordRetriever.from_docstore(docstore)

    first = retriever.retrieve("phoenix", frozenset({"n1", "n2"}), 2)
    repeated = retriever.retrieve("phoenix", frozenset({"n1", "n2"}), 2)

    assert first == repeated
    assert first[0].node_id == "n1"
    assert RetrievalMode.KEYWORD in first[0].scores
    assert first[0].locator == {"json_path": "$.n1"}


def test_keyword_allow_list_is_a_hard_postcondition() -> None:
    docstore = SimpleDocumentStore()
    docstore.add_documents(
        (
            keyword_node("allowed", "phoenix", "s1"),
            keyword_node("blocked", "phoenix phoenix", "s2"),
        )
    )

    results = LocalKeywordRetriever.from_docstore(docstore).retrieve(
        "phoenix", frozenset({"allowed"}), 10
    )

    assert [item.node_id for item in results] == ["allowed"]


def test_keyword_empty_docstore_returns_no_candidates() -> None:
    results = LocalKeywordRetriever.from_docstore(SimpleDocumentStore()).retrieve(
        "phoenix", frozenset(), 10
    )

    assert results == ()


def test_keyword_rejects_nodes_removed_after_retriever_build() -> None:
    docstore = SimpleDocumentStore()
    docstore.add_documents((keyword_node("stale", "phoenix", "s1"),))
    retriever = LocalKeywordRetriever.from_docstore(docstore)
    docstore.delete_document("stale")

    results = retriever.retrieve("phoenix", frozenset({"stale"}), 10)

    assert results == ()
