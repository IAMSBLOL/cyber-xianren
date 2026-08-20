from __future__ import annotations

from pathlib import Path

from llama_index.core.embeddings import MockEmbedding
from llama_index.core.schema import BaseNode, NodeRelationship, TransformComponent

from cyber_xianren.knowledge.domain.identity import (
    build_pipeline_fingerprint,
    build_revision_id,
)
from cyber_xianren.knowledge.domain.models import (
    CanonicalDocument,
    DocumentSegment,
    SourceSnapshot,
)
from cyber_xianren.knowledge.ingestion.pipeline import KnowledgeIngestionPipeline


class SourceMetadataTransform(TransformComponent):
    expected_source_id: str

    def __call__(self, nodes: list[BaseNode], **kwargs: str) -> list[BaseNode]:
        assert all(node.metadata["source_id"] == self.expected_source_id for node in nodes)
        return [
            node.model_copy(
                update={"metadata": {**node.metadata, "semantic": "available"}}
            )
            for node in nodes
        ]


def _document(revision_id: str = "revision-1") -> CanonicalDocument:
    return CanonicalDocument(
        source_id="source-1",
        revision_id=revision_id,
        ref_doc_id="source-1",
        media_type="text/plain",
        source_path=Path("fixture.txt"),
        segments=(
            DocumentSegment(
                text="Cyber Xianren knowledge fixture. First segment.",
                locator={"line_start": 1},
                metadata={},
            ),
            DocumentSegment(
                text="Cyber Xianren knowledge fixture. Second segment.",
                locator={"line_start": 2},
                metadata={},
            ),
        ),
        metadata={"media_type": "text/plain"},
    )


def test_pipeline_preserves_stable_source_revision_locator_and_relationship_lineage() -> None:
    # Given: two canonical segments and a local mock embedding model.
    document = _document()
    pipeline = KnowledgeIngestionPipeline(
        chunk_size=64,
        chunk_overlap=8,
        embed_model=MockEmbedding(embed_dim=8),
        metadata_extractors=(),
    )

    # When: the pipeline builds index nodes.
    nodes = pipeline.run(document)

    # Then: every node has deterministic lineage required for future citations.
    assert nodes
    assert all(node.ref_doc_id == document.source_id for node in nodes)
    assert all(node.metadata["source_id"] == document.source_id for node in nodes)
    assert all(node.metadata["revision_id"] == document.revision_id for node in nodes)
    assert all("locator" in node.metadata for node in nodes)
    assert all(
        node.relationships[NodeRelationship.SOURCE].node_id == document.source_id
        for node in nodes
    )
    assert len({node.node_id for node in nodes}) == len(nodes)


def test_pipeline_applies_file_metadata_before_semantic_transforms_and_embedding_last() -> None:
    # Given: a transform that requires source metadata and a mock embedding model.
    pipeline = KnowledgeIngestionPipeline(
        chunk_size=64,
        chunk_overlap=8,
        embed_model=MockEmbedding(embed_dim=8),
        metadata_extractors=(SourceMetadataTransform(expected_source_id="source-1"),),
    )

    # When: the canonical document passes through its transforms.
    nodes = pipeline.run(_document())

    # Then: semantic metadata survives and the final nodes have local embeddings.
    assert all(node.metadata["semantic"] == "available" for node in nodes)
    assert all(node.embedding == [0.5] * 8 for node in nodes)


def test_pipeline_reruns_are_stable_and_config_not_mtime_drives_revision_identity() -> None:
    # Given: equal content snapshots that differ only in filesystem modification time.
    first_snapshot = SourceSnapshot(
        canonical_path=Path("fixture.txt"),
        media_type="text/plain",
        extension=".txt",
        size_bytes=10,
        mtime_ns=1,
        content_hash="content-hash",
    )
    later_snapshot = SourceSnapshot(
        canonical_path=Path("fixture.txt"),
        media_type="text/plain",
        extension=".txt",
        size_bytes=10,
        mtime_ns=2,
        content_hash="content-hash",
    )
    baseline_fingerprint = build_pipeline_fingerprint(
        pipeline_version="1",
        parser="sentence-splitter",
        chunk_size=64,
        chunk_overlap=8,
        embedding_model="mock",
        embedding_api_base="local",
        embedding_dimensions=8,
        llm_model="none",
        llm_api_base="none",
        extractor="none",
    )
    changed_fingerprint = build_pipeline_fingerprint(
        pipeline_version="1",
        parser="sentence-splitter",
        chunk_size=96,
        chunk_overlap=8,
        embedding_model="mock",
        embedding_api_base="local",
        embedding_dimensions=8,
        llm_model="none",
        llm_api_base="none",
        extractor="none",
    )
    revision_id = build_revision_id("source-1", first_snapshot.content_hash, baseline_fingerprint)
    mtime_only_revision_id = build_revision_id(
        "source-1", later_snapshot.content_hash, baseline_fingerprint
    )
    changed_revision_id = build_revision_id(
        "source-1", first_snapshot.content_hash, changed_fingerprint
    )
    pipeline = KnowledgeIngestionPipeline(
        chunk_size=64,
        chunk_overlap=8,
        embed_model=MockEmbedding(embed_dim=8),
        metadata_extractors=(),
    )
    document = _document(revision_id)

    # When: the same canonical revision is processed twice.
    first_nodes = pipeline.run(document)
    repeated_nodes = pipeline.run(document)

    # Then: reruns are stable, mtime is irrelevant, and chunk config changes identity.
    assert [node.node_id for node in first_nodes] == [node.node_id for node in repeated_nodes]
    assert revision_id == mtime_only_revision_id
    assert baseline_fingerprint != changed_fingerprint
    assert revision_id != changed_revision_id
