# ruff: noqa: INP001

import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from cyber_xianren.knowledge.domain.models import (
    ChangeKind,
    Citation,
    DocumentSegment,
    InvalidQuerySpecError,
    JsonValue,
    MetadataFilter,
    NodeRecord,
    QueryResult,
    QuerySpec,
    RetrievalCandidate,
    RetrievalMode,
    SourceSnapshot,
    SourceStatus,
    to_json_compatible,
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


def test_json_bearing_records_deeply_freeze_caller_owned_values() -> None:
    # Given: nested JSON and score mappings owned by the caller.
    locator_items: list[JsonValue] = ["page-1"]
    metadata_items: list[JsonValue] = ["draft"]
    filter_items: list[JsonValue] = ["restricted"]
    explanation_items: list[JsonValue] = ["match"]
    locator: dict[str, JsonValue] = {"pages": locator_items}
    metadata: dict[str, JsonValue] = {"labels": metadata_items}
    filter_value: dict[str, JsonValue] = {"access": filter_items}
    explanation: dict[str, JsonValue] = {"reasons": explanation_items}
    scores = {RetrievalMode.VECTOR: 0.9}
    node = NodeRecord(
        node_id="node-1",
        revision_id="revision-1",
        ordinal=0,
        locator=locator,
        text_hash="text-sha",
        metadata=metadata,
    )
    segment = DocumentSegment(text="text", locator=locator, metadata=metadata)
    metadata_filter = MetadataFilter(key="access", value=filter_value)
    candidate = RetrievalCandidate(
        node_id="node-1",
        source_id="source-1",
        revision_id="revision-1",
        text="text",
        locator=locator,
        scores=scores,
    )
    result = QueryResult(candidates=(candidate,), citations=(), explanation=explanation)

    # When: the caller mutates every original mapping and nested list.
    locator_items.append("page-2")
    metadata_items.append("published")
    filter_items.append("public")
    explanation_items.append("reranked")
    scores[RetrievalMode.KEYWORD] = 0.1

    # Then: records retain deep immutable snapshots and expose read-only mappings.
    assert node.locator == {"pages": ("page-1",)}
    assert node.metadata == {"labels": ("draft",)}
    assert segment.locator == {"pages": ("page-1",)}
    assert segment.metadata == {"labels": ("draft",)}
    assert metadata_filter.value == {"access": ("restricted",)}
    assert result.explanation == {"reasons": ("match",)}
    assert candidate.scores == {RetrievalMode.VECTOR: 0.9}


def test_json_compatible_boundary_serializes_fresh_record_copies() -> None:
    # Given: records with deeply frozen nested JSON values.
    locator_items: list[JsonValue] = ["page-1"]
    metadata_items: list[JsonValue] = ["draft"]
    filter_items: list[JsonValue] = ["restricted"]
    explanation_items: list[JsonValue] = ["match"]
    segment = DocumentSegment(
        text="text",
        locator={"pages": locator_items},
        metadata={"labels": metadata_items},
    )
    metadata_filter = MetadataFilter(key="access", value={"access": filter_items})
    result = QueryResult(
        candidates=(),
        citations=(),
        explanation={"reasons": explanation_items},
    )
    assert result.explanation is not None
    values: dict[str, JsonValue] = {
        "explanation": result.explanation,
        "filter": metadata_filter.value,
        "locator": segment.locator,
        "metadata": segment.metadata,
    }

    # When: the values cross the JSON-compatible persistence boundary.
    converted = to_json_compatible(values)

    # Then: serialization succeeds and mutating the copy cannot alter its records.
    assert json.loads(json.dumps(converted, ensure_ascii=False)) == {
        "explanation": {"reasons": ["match"]},
        "filter": {"access": ["restricted"]},
        "locator": {"pages": ["page-1"]},
        "metadata": {"labels": ["draft"]},
    }
    match converted:
        case {"metadata": {"labels": list() as labels}}:
            labels.append("copy-only")
        case _:
            pytest.fail("converted metadata must contain a mutable JSON list")
    assert segment.metadata == {"labels": ("draft",)}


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
