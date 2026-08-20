from collections.abc import Callable, Iterable
from pathlib import Path

from cyber_xianren.knowledge.domain.models import Citation, QueryResult, RetrievalCandidate


def build_query_result(
    candidates: Iterable[RetrievalCandidate],
    *,
    source_path_for: Callable[[str], Path | None],
    explain: bool,
) -> QueryResult:
    ranked = tuple(candidates)
    citations = tuple(
        Citation(
            source_id=item.source_id,
            revision_id=item.revision_id,
            node_id=item.node_id,
            source_path=source_path,
            locator=item.locator,
        )
        for item in ranked
        if (source_path := source_path_for(item.source_id)) is not None
    )
    trace = {"candidate_count": len(ranked)} if explain else None
    return QueryResult(ranked, citations, trace)
