from __future__ import annotations

from pathlib import Path

import pytest

from cyber_xianren.knowledge.ingestion.readers import (
    ReaderRegistry,
    UnsupportedKnowledgeFormatError,
)


_FIXTURE_SENTENCE = "Cyber Xianren knowledge fixture."


@pytest.fixture
def knowledge_fixture_dir() -> Path:
    return Path(__file__).parents[2] / "fixtures" / "knowledge"


@pytest.mark.parametrize(
    "filename",
    ("sample.json", "sample.pdf", "sample.docx", "sample.txt", "sample.md"),
)
def test_reader_returns_lineage_complete_canonical_document(
    filename: str,
    knowledge_fixture_dir: Path,
) -> None:
    # Given: a committed knowledge fixture for one registered media format.
    path = knowledge_fixture_dir / filename

    # When: the default registry canonicalizes the source.
    document = ReaderRegistry.default().read(
        source_id="source-1",
        revision_id="revision-1",
        path=path,
    )

    # Then: each canonical segment retains reference and citation lineage.
    assert document.source_id == "source-1"
    assert document.revision_id == "revision-1"
    assert document.ref_doc_id == "source-1"
    assert document.segments
    assert all(segment.text.strip() for segment in document.segments)
    assert all(segment.locator for segment in document.segments)
    assert any(_FIXTURE_SENTENCE in segment.text for segment in document.segments)


def test_json_reader_emits_stable_scalar_leaf_locators(
    knowledge_fixture_dir: Path,
) -> None:
    # Given: the nested committed JSON fixture.
    path = knowledge_fixture_dir / "sample.json"

    # When: it is normalized by the registry.
    document = ReaderRegistry.default().read(
        source_id="source-1", revision_id="revision-1", path=path
    )

    # Then: every scalar leaf has an addressable JSONPath-like citation location.
    assert [segment.locator["json_path"] for segment in document.segments] == [
        "$.items[0].name",
        "$.nested.enabled",
        "$.title",
    ]
    assert document.segments[0].text == _FIXTURE_SENTENCE


def test_text_and_markdown_readers_preserve_line_and_heading_context(
    knowledge_fixture_dir: Path,
) -> None:
    # Given: committed plain-text and heading-based Markdown fixtures.
    registry = ReaderRegistry.default()

    # When: both text formats are read.
    text_document = registry.read(
        source_id="source-1",
        revision_id="revision-1",
        path=knowledge_fixture_dir / "sample.txt",
    )
    markdown_document = registry.read(
        source_id="source-1",
        revision_id="revision-1",
        path=knowledge_fixture_dir / "sample.md",
    )

    # Then: their source locations distinguish a line from its Markdown context.
    assert text_document.segments[0].locator == {"line_start": 1}
    assert markdown_document.segments[0].locator == {
        "heading": "Fixture",
        "line_start": 3,
    }


def test_pdf_and_docx_readers_preserve_page_and_structural_coordinates(
    knowledge_fixture_dir: Path,
) -> None:
    # Given: binary fixtures with a first PDF page and DOCX paragraph/table text.
    registry = ReaderRegistry.default()

    # When: both documents are normalized.
    pdf_document = registry.read(
        source_id="source-1",
        revision_id="revision-1",
        path=knowledge_fixture_dir / "sample.pdf",
    )
    docx_document = registry.read(
        source_id="source-1",
        revision_id="revision-1",
        path=knowledge_fixture_dir / "sample.docx",
    )

    # Then: citation locators distinguish page, paragraph, and table-cell locations.
    assert pdf_document.segments[0].locator == {"page": 1}
    assert [segment.locator for segment in docx_document.segments] == [
        {"paragraph": 1},
        {"table": 1, "row": 1, "column": 1},
    ]


def test_reader_rejects_unsupported_extension_without_leaking_contents(
    tmp_path: Path,
) -> None:
    # Given: an unregistered file whose content must remain private.
    path = tmp_path / "secret.bin"
    path.write_text("do not expose this content", encoding="utf-8")

    # When: the default registry is asked to read it.
    with pytest.raises(UnsupportedKnowledgeFormatError) as error_info:
        ReaderRegistry.default().read(
            source_id="source-1", revision_id="revision-1", path=path
        )

    # Then: the typed error reports only the path and extension boundary.
    assert error_info.value.path == path
    assert error_info.value.extension == ".bin"
    assert "do not expose this content" not in str(error_info.value)
