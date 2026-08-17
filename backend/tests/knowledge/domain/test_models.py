# ruff: noqa: INP001

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from cyber_xianren.knowledge.domain.models import (
    ChangeKind,
    Citation,
    DocumentSegment,
    InvalidQuerySpecError,
    QueryResult,
    QuerySpec,
    RetrievalCandidate,
    RetrievalMode,
    SourceSnapshot,
    SourceStatus,
)


def test_domain_models_are_frozen_value_objects() -> None:
    # Given: representative immutable domain records.
    snapshot = SourceSnapshot(
        canonical_path=Path("notes/guide.md"),
        media_type="text/markdown",
        extension=".md",
        size_bytes=12,
        mtime_ns=42,
        content_hash="content-sha",
    )
    segment = DocumentSegment(
        text="hello",
        locator={"line": 1},
        metadata={"language": "en"},
    )

    # When: mutation of a declared field is attempted.
    with pytest.raises(FrozenInstanceError):
        snapshot.__setattr__("content_hash", "different-sha")

    # Then: every record keeps its constructed state.
    assert snapshot.content_hash == "content-sha"
    assert segment.text == "hello"


def test_query_spec_defaults_enable_all_modes() -> None:
    # Given: a minimal query.
    # When: the query specification is constructed.
    query = QuerySpec(text="how does retrieval work?")

    # Then: it uses safe, explicit retrieval defaults.
    assert query.filters == ()
    assert query.modes == frozenset(RetrievalMode)
    assert query.entity_hints == ()
    assert query.relation_constraints == ()
    assert query.top_k == 8
    assert query.graph_hops == 1
    assert query.explain is False


@pytest.mark.parametrize(
    ("top_k", "graph_hops"),
    [(0, 1), (1, -1), (1, 4)],
)
def test_query_spec_rejects_invalid_boundaries(top_k: int, graph_hops: int) -> None:
    # Given: a query with a retrieval limit outside the supported boundaries.
    # When: the query specification is constructed.
    with pytest.raises(InvalidQuerySpecError):
        _ = QuerySpec(text="find", top_k=top_k, graph_hops=graph_hops)

    # Then: invalid retrieval requests cannot enter the domain.


def test_domain_enums_serialize_to_stable_strings() -> None:
    # Given: the public lifecycle, change, and retrieval enumerations.
    # When: their values are read for persistence or transport.
    values = (
        SourceStatus.ACTIVE,
        ChangeKind.REPROCESS,
        RetrievalMode.GRAPH,
    )

    # Then: the string values are stable domain vocabulary.
    assert values == ("active", "reprocess", "graph")


def test_query_result_preserves_nested_domain_values() -> None:
    # Given: a retrieved candidate and its supporting citation.
    candidate = RetrievalCandidate(
        node_id="node-1",
        source_id="source-1",
        revision_id="revision-1",
        text="retrieved text",
        locator={"page": 1},
        scores={RetrievalMode.VECTOR: 0.9},
    )
    citation = Citation(
        source_id="source-1",
        revision_id="revision-1",
        node_id="node-1",
        source_path=Path("notes/guide.md"),
        locator={"page": 1},
    )

    # When: those values are assembled into a result.
    result = QueryResult(candidates=(candidate,), citations=(citation,))

    # Then: the result retains the domain provenance without a default explanation.
    assert result.candidates == (candidate,)
    assert result.citations == (citation,)
    assert result.explanation is None
