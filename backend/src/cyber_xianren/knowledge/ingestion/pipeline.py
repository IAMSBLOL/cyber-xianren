"""Deterministic LlamaIndex node construction with citation lineage."""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass

from llama_index.core.base.embeddings.base import BaseEmbedding
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import (
    BaseNode,
    Document,
    MetadataMode,
    NodeRelationship,
    RelatedNodeInfo,
    TransformComponent,
)

from cyber_xianren.knowledge.domain.identity import build_node_id
from cyber_xianren.knowledge.domain.models import (
    CanonicalDocument,
    DocumentSegment,
    to_json_compatible,
)


def _locator_key(segment: DocumentSegment) -> str:
    return json.dumps(
        to_json_compatible(segment.locator),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _node_text_hash(node: BaseNode) -> str:
    return hashlib.sha256(
        node.get_content(metadata_mode=MetadataMode.NONE).encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True, slots=True)
class KnowledgeIngestionPipeline:
    """Build stable nodes from canonical segments before optional semantic enrichment."""

    chunk_size: int
    chunk_overlap: int
    embed_model: BaseEmbedding
    metadata_extractors: Sequence[TransformComponent]

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata_extractors", tuple(self.metadata_extractors))

    def _segment_nodes(
        self,
        document: CanonicalDocument,
        segment: DocumentSegment,
        first_ordinal: int,
    ) -> tuple[BaseNode, ...]:
        metadata = {
            **document.metadata,
            **segment.metadata,
            "source_id": document.source_id,
            "revision_id": document.revision_id,
            "locator": to_json_compatible(segment.locator),
        }
        source_document = Document(
            text=segment.text,
            id_=document.source_id,
            metadata=metadata,
        )
        splitter = SentenceSplitter(
            chunk_size=self.chunk_size, chunk_overlap=self.chunk_overlap
        )
        parsed_nodes = splitter.get_nodes_from_documents((source_document,))
        locator_key = _locator_key(segment)
        return tuple(
            node.model_copy(
                update={
                    "id_": build_node_id(
                        document.revision_id,
                        first_ordinal + ordinal,
                        _node_text_hash(node),
                        locator_key,
                    ),
                    "relationships": {
                        NodeRelationship.SOURCE: RelatedNodeInfo(node_id=document.source_id)
                    },
                }
            )
            for ordinal, node in enumerate(parsed_nodes)
        )

    def run(self, document: CanonicalDocument) -> tuple[BaseNode, ...]:
        """Split each segment, enrich nodes, and embed only as the final transform."""
        nodes: list[BaseNode] = []
        for segment in document.segments:
            nodes.extend(self._segment_nodes(document, segment, len(nodes)))
        transformed_nodes: Sequence[BaseNode] = nodes
        for extractor in self.metadata_extractors:
            transformed_nodes = extractor(transformed_nodes)
        return tuple(self.embed_model(list(transformed_nodes)))
