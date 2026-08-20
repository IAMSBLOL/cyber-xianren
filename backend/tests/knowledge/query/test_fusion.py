from cyber_xianren.knowledge.domain.models import RetrievalCandidate, RetrievalMode
from cyber_xianren.knowledge.query.fusion import reciprocal_rank_fusion


def candidate(node_id: str, mode: RetrievalMode) -> RetrievalCandidate:
    return RetrievalCandidate(
        node_id=node_id,
        source_id="source-1",
        revision_id="revision-1",
        text=node_id,
        locator={},
        scores={mode: 1.0},
    )


def test_rrf_deduplicates_nodes_and_preserves_channel_scores() -> None:
    fused = reciprocal_rank_fusion(
        (
            (candidate("node-a", RetrievalMode.VECTOR), candidate("node-b", RetrievalMode.VECTOR)),
            (candidate("node-b", RetrievalMode.KEYWORD), candidate("node-c", RetrievalMode.KEYWORD)),
            (candidate("node-b", RetrievalMode.GRAPH),),
        ),
        top_k=3,
    )

    assert fused[0].node_id == "node-b"
    assert set(fused[0].scores) == {
        RetrievalMode.VECTOR,
        RetrievalMode.KEYWORD,
        RetrievalMode.GRAPH,
    }
    assert [item.node_id for item in fused] == ["node-b", "node-a", "node-c"]
