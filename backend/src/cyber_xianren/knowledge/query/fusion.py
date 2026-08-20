from collections.abc import Iterable

from cyber_xianren.knowledge.domain.models import RetrievalCandidate


def reciprocal_rank_fusion(
    channels: Iterable[tuple[RetrievalCandidate, ...]],
    *,
    top_k: int,
    k: int = 60,
) -> tuple[RetrievalCandidate, ...]:
    if top_k <= 0:
        return ()
    merged: dict[str, RetrievalCandidate] = {}
    fused_scores: dict[str, float] = {}
    for candidates in channels:
        for rank, candidate in enumerate(candidates, 1):
            existing = merged.get(candidate.node_id)
            if existing is None:
                merged[candidate.node_id] = candidate
            else:
                merged[candidate.node_id] = RetrievalCandidate(
                    node_id=existing.node_id,
                    source_id=existing.source_id,
                    revision_id=existing.revision_id,
                    text=existing.text,
                    locator=existing.locator,
                    scores={**existing.scores, **candidate.scores},
                    matched_entities=tuple(
                        dict.fromkeys(existing.matched_entities + candidate.matched_entities)
                    ),
                    matched_relations=tuple(
                        dict.fromkeys(existing.matched_relations + candidate.matched_relations)
                    ),
                )
            fused_scores[candidate.node_id] = fused_scores.get(candidate.node_id, 0.0) + (
                1.0 / (k + rank)
            )
    ordered = sorted(
        merged.values(),
        key=lambda candidate: (-fused_scores[candidate.node_id], candidate.node_id),
    )
    return tuple(ordered[:top_k])
