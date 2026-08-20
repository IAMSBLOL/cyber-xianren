from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from llama_index.core import StorageContext, load_index_from_storage
from llama_index.core.base.embeddings.base import BaseEmbedding
from llama_index.core.indices.property_graph import PropertyGraphIndex
from llama_index.core.llms import LLM
from llama_index.core.schema import BaseNode, NodeRelationship, RelatedNodeInfo, TransformComponent

from cyber_xianren.knowledge.domain.models import (
    JsonValue,
    RetrievalCandidate,
    RetrievalMode,
)


def _locator(node: BaseNode) -> Mapping[str, JsonValue]:
    value = node.metadata.get("locator")
    return value if isinstance(value, dict) else {}


def _metadata_text(node: BaseNode, name: str) -> str:
    value = node.metadata.get(name)
    return value if isinstance(value, str) else ""


@dataclass(frozen=True, slots=True)
class LocalPropertyGraphIndex:
    _index: PropertyGraphIndex

    @classmethod
    def create_empty(
        cls,
        *,
        embed_model: BaseEmbedding,
        llm: LLM,
        graph_extractors: Sequence[TransformComponent] = (),
    ) -> "LocalPropertyGraphIndex":
        context = StorageContext.from_defaults()
        return cls(
            PropertyGraphIndex(
                nodes=(),
                kg_extractors=list(graph_extractors),
                embed_model=embed_model,
                llm=llm,
                embed_kg_nodes=True,
                storage_context=context,
                use_async=False,
                show_progress=False,
            )
        )

    @classmethod
    def load(
        cls,
        directory: Path,
        *,
        embed_model: BaseEmbedding,
        llm: LLM,
    ) -> "LocalPropertyGraphIndex":
        context = StorageContext.from_defaults(persist_dir=str(directory))
        loaded = load_index_from_storage(
            context,
            embed_model=embed_model,
            llm=llm,
        )
        if not isinstance(loaded, PropertyGraphIndex):
            raise TypeError(type(loaded).__name__)
        return cls(loaded)

    def upsert_revision(self, nodes: Sequence[BaseNode], ref_doc_id: str) -> None:
        revision_nodes = tuple(
            node.model_copy(
                update={
                    "relationships": {
                        **node.relationships,
                        NodeRelationship.SOURCE: RelatedNodeInfo(node_id=ref_doc_id),
                    }
                }
            )
            for node in nodes
        )
        self._index.insert_nodes(revision_nodes)

    def delete_revision(self, ref_doc_id: str) -> None:
        self._index.delete_ref_doc(ref_doc_id, delete_from_docstore=True)

    def retrieve(
        self,
        query: str,
        node_ids: frozenset[str],
        entity_hints: tuple[str, ...],
        relation_constraints: tuple[str, ...],
        hops: int,
        top_k: int,
        seed_node_ids: frozenset[str] | None = None,
    ) -> tuple[RetrievalCandidate, ...]:
        if seed_node_ids is not None:
            query = f"{query} {' '.join(sorted(seed_node_ids))}".strip()
        if not node_ids or top_k <= 0 or hops < 0:
            return ()
        retriever = self._index.as_retriever(
            include_text=True,
            similarity_top_k=max(top_k, len(node_ids)),
            include_metadata=True,
            entity_names=list(entity_hints),
            relation_names=list(relation_constraints),
            path_depth=hops,
        )
        results = retriever.retrieve(query)
        candidates: list[RetrievalCandidate] = []
        for item in results:
            node_id = item.node.node_id
            if node_id not in node_ids:
                continue
            candidates.append(
                RetrievalCandidate(
                    node_id=node_id,
                    source_id=_metadata_text(item.node, "source_id"),
                    revision_id=_metadata_text(item.node, "revision_id"),
                    text=item.node.get_content(),
                    locator=_locator(item.node),
                    scores={RetrievalMode.GRAPH: float(item.score or 0.0)},
                )
            )
            if len(candidates) >= top_k:
                break
        return tuple(candidates)

    def persist(self, directory: Path) -> None:
        self._index.storage_context.persist(persist_dir=str(directory))
