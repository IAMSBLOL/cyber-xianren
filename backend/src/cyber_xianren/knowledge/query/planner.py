from dataclasses import dataclass
from inspect import signature

from cyber_xianren.knowledge.domain.models import (
    QueryResult,
    QuerySpec,
    RetrievalCandidate,
    RetrievalMode,
)
from cyber_xianren.knowledge.domain.ports import (
    CatalogRepositoryPort,
    KeywordRetrieverPort,
    PropertyGraphPort,
    VectorIndexPort,
)
from cyber_xianren.knowledge.query.context import build_query_result
from cyber_xianren.knowledge.query.fusion import reciprocal_rank_fusion


@dataclass(frozen=True, slots=True)
class JointQueryPlanner:
    catalog: CatalogRepositoryPort
    vector: VectorIndexPort
    keyword: KeywordRetrieverPort
    graph: PropertyGraphPort

    def query(self, spec: QuerySpec) -> QueryResult:
        allowed = self.catalog.resolve_node_ids(spec.filters)
        channels: list[tuple[RetrievalCandidate, ...]] = []
        seeds: list[RetrievalCandidate] = []
        if RetrievalMode.VECTOR in spec.modes:
            vector_candidates = self.vector.retrieve(spec.text, allowed, spec.top_k)
            channels.append(vector_candidates)
            seeds.extend(vector_candidates)
        if RetrievalMode.KEYWORD in spec.modes:
            keyword_candidates = self.keyword.retrieve(spec.text, allowed, spec.top_k)
            channels.append(keyword_candidates)
            seeds.extend(keyword_candidates)
        if RetrievalMode.GRAPH in spec.modes:
            graph_args = (
                spec.text,
                allowed,
                spec.entity_hints,
                spec.relation_constraints,
                spec.graph_hops,
                spec.top_k,
            )
            if "seed_node_ids" in signature(self.graph.retrieve).parameters:
                graph_candidates = self.graph.retrieve(
                    *graph_args, seed_node_ids=frozenset(item.node_id for item in seeds)
                )
            else:
                graph_candidates = self.graph.retrieve(*graph_args)
            channels.append(graph_candidates)
        _ = seeds
        fused = reciprocal_rank_fusion(tuple(channels), top_k=spec.top_k)
        return build_query_result(
            fused,
            source_path_for=self.catalog.get_source_path,
            explain=spec.explain,
        )
