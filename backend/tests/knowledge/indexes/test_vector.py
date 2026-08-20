from pathlib import Path

from llama_index.core.schema import TextNode

from cyber_xianren.knowledge.domain.models import RetrievalMode
from cyber_xianren.knowledge.indexes.providers import build_test_providers
from cyber_xianren.knowledge.indexes.vector import LocalVectorIndex


def node(node_id: str, text: str, source_id: str, revision_id: str) -> TextNode:
    return TextNode(
        id_=node_id,
        text=text,
        metadata={
            "source_id": source_id,
            "revision_id": revision_id,
            "locator": {"paragraph": 2},
        },
    )


def test_vector_index_persists_reloads_and_maps_lineage(tmp_path: Path) -> None:
    providers = build_test_providers()
    index = LocalVectorIndex.create_empty(providers.embed_model)
    index.upsert_revision((node("n1", "alpha knowledge", "s1", "r1"),), "s1")

    index.persist(tmp_path)
    loaded = LocalVectorIndex.load(tmp_path, providers.embed_model)
    candidates = loaded.retrieve("alpha", frozenset({"n1"}), 3)

    assert len(candidates) == 1
    assert candidates[0].node_id == "n1"
    assert candidates[0].source_id == "s1"
    assert candidates[0].revision_id == "r1"
    assert candidates[0].locator == {"paragraph": 2}
    assert RetrievalMode.VECTOR in candidates[0].scores


def test_vector_deletion_removes_docstore_and_results(tmp_path: Path) -> None:
    providers = build_test_providers()
    index = LocalVectorIndex.create_empty(providers.embed_model)
    index.upsert_revision((node("n1", "alpha knowledge", "s1", "r1"),), "s1")

    index.delete_revision("s1")
    index.persist(tmp_path)
    loaded = LocalVectorIndex.load(tmp_path, providers.embed_model)

    assert loaded.retrieve("alpha", frozenset({"n1"}), 3) == ()
    assert loaded.docstore.get_node("n1", raise_error=False) is None


def test_vector_allow_list_is_a_hard_postcondition() -> None:
    providers = build_test_providers()
    index = LocalVectorIndex.create_empty(providers.embed_model)
    index.upsert_revision(
        (
            node("allowed", "shared text", "s1", "r1"),
            node("blocked", "shared text", "s2", "r2"),
        ),
        "s1",
    )

    candidates = index.retrieve("shared", frozenset({"allowed"}), 10)

    assert [item.node_id for item in candidates] == ["allowed"]
