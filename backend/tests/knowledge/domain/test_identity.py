# ruff: noqa: INP001

import inspect

from cyber_xianren.knowledge.domain.identity import (
    SHA256_HEX_LENGTH,
    build_node_id,
    build_pipeline_fingerprint,
    build_revision_id,
)


def test_stable_ids_are_deterministic_sha256_hex_values() -> None:
    # Given: the same canonical pipeline and content inputs on repeated calls.
    fingerprint = build_pipeline_fingerprint(
        pipeline_version="1",
        parser="markdown",
        chunk_size=512,
        chunk_overlap=64,
        embedding_model="text-embedding-3-small",
        embedding_api_base="https://embeddings.example.test/v1",
        embedding_dimensions=1536,
        llm_model="gpt-4o-mini",
        llm_api_base="https://llm.example.test/v1",
        extractor="property-graph",
    )

    # When: revision and node identities are derived repeatedly.
    revision_id = build_revision_id("source-1", "content-sha", fingerprint)
    repeated_revision_id = build_revision_id("source-1", "content-sha", fingerprint)
    node_id = build_node_id(revision_id, 0, "text-sha", "page:1")
    repeated_node_id = build_node_id(revision_id, 0, "text-sha", "page:1")

    # Then: each identity is stable, fixed-size lowercase SHA-256 hex.
    for value, repeated_value in (
        (fingerprint, fingerprint),
        (revision_id, repeated_revision_id),
        (node_id, repeated_node_id),
    ):
        assert value == repeated_value
        assert len(value) == SHA256_HEX_LENGTH
        assert all(character in "0123456789abcdef" for character in value)


def test_pipeline_fingerprint_changes_for_each_relevant_input() -> None:
    # Given: a complete baseline pipeline configuration.
    expected = build_pipeline_fingerprint(
        pipeline_version="1",
        parser="markdown",
        chunk_size=512,
        chunk_overlap=64,
        embedding_model="text-embedding-3-small",
        embedding_api_base="https://embeddings.example.test/v1",
        embedding_dimensions=1536,
        llm_model="gpt-4o-mini",
        llm_api_base="https://llm.example.test/v1",
        extractor="property-graph",
    )

    # When: each fingerprint-relevant value changes independently.
    variants = (
        build_pipeline_fingerprint(
            pipeline_version="2",
            parser="markdown",
            chunk_size=512,
            chunk_overlap=64,
            embedding_model="text-embedding-3-small",
            embedding_api_base="https://embeddings.example.test/v1",
            embedding_dimensions=1536,
            llm_model="gpt-4o-mini",
            llm_api_base="https://llm.example.test/v1",
            extractor="property-graph",
        ),
        build_pipeline_fingerprint(
            pipeline_version="1",
            parser="pdf",
            chunk_size=512,
            chunk_overlap=64,
            embedding_model="text-embedding-3-small",
            embedding_api_base="https://embeddings.example.test/v1",
            embedding_dimensions=1536,
            llm_model="gpt-4o-mini",
            llm_api_base="https://llm.example.test/v1",
            extractor="property-graph",
        ),
        build_pipeline_fingerprint(
            pipeline_version="1",
            parser="markdown",
            chunk_size=768,
            chunk_overlap=64,
            embedding_model="text-embedding-3-small",
            embedding_api_base="https://embeddings.example.test/v1",
            embedding_dimensions=1536,
            llm_model="gpt-4o-mini",
            llm_api_base="https://llm.example.test/v1",
            extractor="property-graph",
        ),
        build_pipeline_fingerprint(
            pipeline_version="1",
            parser="markdown",
            chunk_size=512,
            chunk_overlap=80,
            embedding_model="text-embedding-3-small",
            embedding_api_base="https://embeddings.example.test/v1",
            embedding_dimensions=1536,
            llm_model="gpt-4o-mini",
            llm_api_base="https://llm.example.test/v1",
            extractor="property-graph",
        ),
        build_pipeline_fingerprint(
            pipeline_version="1",
            parser="markdown",
            chunk_size=512,
            chunk_overlap=64,
            embedding_model="text-embedding-3-large",
            embedding_api_base="https://embeddings.example.test/v1",
            embedding_dimensions=1536,
            llm_model="gpt-4o-mini",
            llm_api_base="https://llm.example.test/v1",
            extractor="property-graph",
        ),
        build_pipeline_fingerprint(
            pipeline_version="1",
            parser="markdown",
            chunk_size=512,
            chunk_overlap=64,
            embedding_model="text-embedding-3-small",
            embedding_api_base="https://other.example.test/v1",
            embedding_dimensions=1536,
            llm_model="gpt-4o-mini",
            llm_api_base="https://llm.example.test/v1",
            extractor="property-graph",
        ),
        build_pipeline_fingerprint(
            pipeline_version="1",
            parser="markdown",
            chunk_size=512,
            chunk_overlap=64,
            embedding_model="text-embedding-3-small",
            embedding_api_base="https://embeddings.example.test/v1",
            embedding_dimensions=None,
            llm_model="gpt-4o-mini",
            llm_api_base="https://llm.example.test/v1",
            extractor="property-graph",
        ),
        build_pipeline_fingerprint(
            pipeline_version="1",
            parser="markdown",
            chunk_size=512,
            chunk_overlap=64,
            embedding_model="text-embedding-3-small",
            embedding_api_base="https://embeddings.example.test/v1",
            embedding_dimensions=1536,
            llm_model="gpt-4.1-mini",
            llm_api_base="https://llm.example.test/v1",
            extractor="property-graph",
        ),
        build_pipeline_fingerprint(
            pipeline_version="1",
            parser="markdown",
            chunk_size=512,
            chunk_overlap=64,
            embedding_model="text-embedding-3-small",
            embedding_api_base="https://embeddings.example.test/v1",
            embedding_dimensions=1536,
            llm_model="gpt-4o-mini",
            llm_api_base="https://other-llm.example.test/v1",
            extractor="property-graph",
        ),
        build_pipeline_fingerprint(
            pipeline_version="1",
            parser="markdown",
            chunk_size=512,
            chunk_overlap=64,
            embedding_model="text-embedding-3-small",
            embedding_api_base="https://embeddings.example.test/v1",
            embedding_dimensions=1536,
            llm_model="gpt-4o-mini",
            llm_api_base="https://llm.example.test/v1",
            extractor="alternate-extractor",
        ),
    )

    # Then: every relevant configuration change produces a new fingerprint.
    assert all(variant != expected for variant in variants)


def test_pipeline_fingerprint_does_not_accept_api_keys() -> None:
    # Given: the public fingerprint builder signature.
    parameters = inspect.signature(build_pipeline_fingerprint).parameters

    # When: its accepted fields are inspected without supplying a secret.
    parameter_names = frozenset(parameters)

    # Then: no API-key field can influence stable identity.
    assert not any("api_key" in parameter_name for parameter_name in parameter_names)
    assert all(
        parameter.kind is not inspect.Parameter.VAR_KEYWORD
        for parameter in parameters.values()
    )
