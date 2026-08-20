from collections.abc import Mapping
from dataclasses import dataclass

from llama_index.core.schema import BaseNode
from llama_index.core.storage.docstore.types import BaseDocumentStore
from llama_index.retrievers.bm25 import BM25Retriever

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
class LocalKeywordRetriever:
    _docstore: BaseDocumentStore
    _retriever: BM25Retriever | None

    @classmethod
    def from_docstore(cls, docstore: BaseDocumentStore) -> "LocalKeywordRetriever":
        nodes = tuple(docstore.docs.values())
        if not nodes:
            return cls(docstore, None)
        retriever = BM25Retriever.from_defaults(
            nodes=list(nodes),
            similarity_top_k=len(nodes),
            verbose=False,
        )
        return cls(docstore, retriever)

    def retrieve(
        self, query: str, node_ids: frozenset[str], top_k: int
    ) -> tuple[RetrievalCandidate, ...]:
        if not node_ids or top_k <= 0 or self._retriever is None:
            return ()

        candidates: list[RetrievalCandidate] = []
        for item in self._retriever.retrieve(query):
            node_id = item.node.node_id
            if node_id not in node_ids:
                continue
            node = self._docstore.get_node(node_id, raise_error=False)
            if node is None:
                continue
            candidates.append(
                RetrievalCandidate(
                    node_id=node_id,
                    source_id=_metadata_text(node, "source_id"),
                    revision_id=_metadata_text(node, "revision_id"),
                    text=node.get_content(),
                    locator=_locator(node),
                    scores={RetrievalMode.KEYWORD: float(item.score or 0.0)},
                )
            )
            if len(candidates) >= top_k:
                break
        return tuple(candidates)
