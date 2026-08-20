from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from llama_index.core import StorageContext, VectorStoreIndex, load_index_from_storage
from llama_index.core.base.embeddings.base import BaseEmbedding
from llama_index.core.schema import BaseNode, NodeRelationship, RelatedNodeInfo
from llama_index.core.storage.docstore.types import BaseDocumentStore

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
class LocalVectorIndex:
    _index: VectorStoreIndex

    @classmethod
    def create_empty(cls, embed_model: BaseEmbedding) -> "LocalVectorIndex":
        context = StorageContext.from_defaults()
        return cls(
            VectorStoreIndex(
                nodes=(),
                embed_model=embed_model,
                storage_context=context,
                store_nodes_override=True,
            )
        )

    @classmethod
    def load(cls, directory: Path, embed_model: BaseEmbedding) -> "LocalVectorIndex":
        context = StorageContext.from_defaults(persist_dir=str(directory))
        index = load_index_from_storage(context, embed_model=embed_model)
        if not isinstance(index, VectorStoreIndex):
            raise TypeError(type(index).__name__)
        return cls(index)

    @property
    def docstore(self) -> BaseDocumentStore:
        return self._index.docstore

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
        self, query: str, node_ids: frozenset[str], top_k: int
    ) -> tuple[RetrievalCandidate, ...]:
        if not node_ids:
            return ()
        retrieved = self._index.as_retriever(
            similarity_top_k=max(top_k, len(node_ids))
        ).retrieve(query)
        return tuple(
            RetrievalCandidate(
                node_id=item.node.node_id,
                source_id=_metadata_text(item.node, "source_id"),
                revision_id=_metadata_text(item.node, "revision_id"),
                text=item.node.get_content(),
                locator=_locator(item.node),
                scores={RetrievalMode.VECTOR: float(item.score or 0.0)},
            )
            for item in retrieved
            if item.node.node_id in node_ids
        )[:top_k]

    def persist(self, directory: Path) -> None:
        self._index.storage_context.persist(persist_dir=str(directory))
