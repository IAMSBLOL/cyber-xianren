"""Format-specific normalization into citation-ready canonical documents."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import assert_never
from xml.etree import ElementTree
from zipfile import ZipFile

from llama_index.readers.file import PDFReader

from cyber_xianren.knowledge.domain.models import (
    CanonicalDocument,
    DocumentSegment,
    JsonValue,
)

_MEDIA_TYPES: dict[str, str] = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".json": "application/json",
    ".md": "text/markdown",
    ".pdf": "application/pdf",
    ".txt": "text/plain",
}
_WORDPROCESSINGML: str = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_DOCUMENT_XML: str = "word/document.xml"
_PARAGRAPH_TAG: str = f"{_WORDPROCESSINGML}p"
_TABLE_TAG: str = f"{_WORDPROCESSINGML}tbl"
_ROW_TAG: str = f"{_WORDPROCESSINGML}tr"
_CELL_TAG: str = f"{_WORDPROCESSINGML}tc"
_TEXT_TAG: str = f"{_WORDPROCESSINGML}t"


@dataclass(frozen=True, slots=True)
class UnsupportedKnowledgeFormatError(ValueError):
    path: Path
    extension: str

    def __str__(self) -> str:
        return f"unsupported knowledge format {self.extension!r}: {self.path}"


def _json_path(parent: str, key: str) -> str:
    if key.isidentifier():
        return f"{parent}.{key}"
    return f"{parent}[{json.dumps(key, ensure_ascii=False)}]"


def _scalar_text(value: JsonValue) -> str:
    match value:
        case None:
            return "null"
        case bool() as boolean:
            return "true" if boolean else "false"
        case str() as text:
            return text if text.strip() else json.dumps(text, ensure_ascii=False)
        case int() | float():
            return str(value)
        case Mapping() | list() | tuple():
            raise AssertionError("JSON containers must be traversed before scalar text")
        case unreachable:
            assert_never(unreachable)


def _json_segments(value: JsonValue, locator: str) -> tuple[DocumentSegment, ...]:
    match value:
        case Mapping() as mapping:
            return tuple(
                segment
                for key in sorted(mapping)
                for segment in _json_segments(mapping[key], _json_path(locator, key))
            )
        case list() | tuple() as values:
            return tuple(
                segment
                for index, item in enumerate(values)
                for segment in _json_segments(item, f"{locator}[{index}]")
            )
        case scalar:
            return (
                DocumentSegment(
                    text=_scalar_text(scalar),
                    locator={"json_path": locator},
                    metadata={},
                ),
            )


def _line_segments(path: Path, markdown: bool) -> tuple[DocumentSegment, ...]:
    heading: str | None = None
    segments: list[DocumentSegment] = []
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        if markdown and stripped.startswith("#"):
            heading = stripped.lstrip("#").strip()
            continue
        locator: dict[str, JsonValue] = {"line_start": line_number}
        if markdown and heading is not None:
            locator["heading"] = heading
        segments.append(DocumentSegment(text=stripped, locator=locator, metadata={}))
    return tuple(segments)


def _pdf_segments(path: Path) -> tuple[DocumentSegment, ...]:
    documents = PDFReader().load_data(path)
    return tuple(
        DocumentSegment(
            text=document.text.strip(), locator={"page": page}, metadata={}
        )
        for page, document in enumerate(documents, 1)
        if document.text.strip()
    )


def _docx_segments(path: Path) -> tuple[DocumentSegment, ...]:
    with ZipFile(path) as archive:
        document_root = ElementTree.fromstring(archive.read(_DOCUMENT_XML))
    body = document_root.find(f"{_WORDPROCESSINGML}body")
    if body is None:
        return ()
    segments: list[DocumentSegment] = []
    paragraph_number = 0
    table_number = 0
    for child in body:
        match child.tag:
            case tag if tag == _PARAGRAPH_TAG:
                paragraph_number += 1
                text = "".join(child.itertext()).strip()
                if text:
                    segments.append(
                        DocumentSegment(
                            text=text,
                            locator={"paragraph": paragraph_number},
                            metadata={},
                        )
                    )
            case tag if tag == _TABLE_TAG:
                table_number += 1
                for row_number, row in enumerate(child.findall(_ROW_TAG), 1):
                    for column_number, cell in enumerate(row.findall(_CELL_TAG), 1):
                        text = "".join(cell.itertext()).strip()
                        if text:
                            segments.append(
                                DocumentSegment(
                                    text=text,
                                    locator={
                                        "table": table_number,
                                        "row": row_number,
                                        "column": column_number,
                                    },
                                    metadata={},
                                )
                            )
            case _:
                continue
    return tuple(segments)


class ReaderRegistry:
    """Dispatch supported source formats to deterministic canonical readers."""

    @classmethod
    def default(cls) -> "ReaderRegistry":
        """Build the registry containing every Stage 3 file format."""
        return cls()

    def read(
        self,
        *,
        source_id: str,
        revision_id: str,
        path: Path,
    ) -> CanonicalDocument:
        """Normalize one source without discarding source or revision lineage."""
        extension = path.suffix.casefold()
        media_type = _MEDIA_TYPES.get(extension)
        if media_type is None:
            raise UnsupportedKnowledgeFormatError(path, extension)
        match extension:
            case ".json":
                segments = _json_segments(json.loads(path.read_text(encoding="utf-8")), "$")
            case ".txt":
                segments = _line_segments(path, markdown=False)
            case ".md":
                segments = _line_segments(path, markdown=True)
            case ".pdf":
                segments = _pdf_segments(path)
            case ".docx":
                segments = _docx_segments(path)
            case _:
                raise UnsupportedKnowledgeFormatError(path, extension)
        return CanonicalDocument(
            source_id=source_id,
            revision_id=revision_id,
            ref_doc_id=source_id,
            media_type=media_type,
            source_path=path.resolve(),
            segments=segments,
            metadata={"extension": extension, "media_type": media_type},
        )
