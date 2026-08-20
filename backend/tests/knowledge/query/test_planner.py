from pathlib import Path

from cyber_xianren.knowledge.domain.models import QuerySpec, RetrievalCandidate, RetrievalMode
from cyber_xianren.knowledge.query.planner import JointQueryPlanner


def item(node_id: str, mode: RetrievalMode) -> RetrievalCandidate:
    return RetrievalCandidate(node_id, "source-1", "revision-1", "text", {}, {mode: 1.0})


class Catalog:
    def resolve_node_ids(self, filters: tuple[object, ...]) -> frozenset[str]:
        return frozenset({"node-1"})

    def get_source_path(self, source_id: str) -> Path:
        return Path("fixture.txt")


class Retriever:
    def __init__(self, mode: RetrievalMode) -> None:
        self.mode = mode
        self.calls = 0

    def retrieve(
        self, query: str, allowed: frozenset[str], top_k: int
    ) -> tuple[RetrievalCandidate, ...]:
        self.calls += 1
        return (item("node-1", self.mode),)


class GraphRetriever(Retriever):
    def retrieve(
        self,
        query: str,
        allowed: frozenset[str],
        entity_hints: tuple[str, ...],
        relation_constraints: tuple[str, ...],
        hops: int,
        top_k: int,
    ) -> tuple[RetrievalCandidate, ...]:
        self.calls += 1
        return (item("node-1", RetrievalMode.GRAPH),)


def test_planner_invokes_only_selected_modes_and_builds_citation() -> None:
    vector = Retriever(RetrievalMode.VECTOR)
    keyword = Retriever(RetrievalMode.KEYWORD)
    graph = GraphRetriever(RetrievalMode.GRAPH)
    planner = JointQueryPlanner(Catalog(), vector, keyword, graph)

    result = planner.query(
        QuerySpec(
            text="find",
            modes=frozenset({RetrievalMode.VECTOR}),
            explain=False,
        )
    )

    assert vector.calls == 1
    assert keyword.calls == 0
    assert graph.calls == 0
    assert result.citations[0].source_path == Path("fixture.txt")
    assert result.explanation is None
