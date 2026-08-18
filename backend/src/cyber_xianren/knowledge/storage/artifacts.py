"""Typed count validation for pinned LlamaIndex persistence artifacts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    ValidationError,
    model_validator,
)
from typing_extensions import override

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class PersistedArtifactCounts:
    """Node and graph-triplet totals read from persisted index artifacts."""

    node_count: int
    triplet_count: int


@dataclass(frozen=True, slots=True)
class ArtifactCountValidationError(ValueError):
    """A persisted count artifact is unreadable or not LlamaIndex-shaped JSON."""

    safe_path: Path
    reason: str

    @override
    def __str__(self) -> str:
        return f"invalid persisted index artifact at {self.safe_path}: {self.reason}"


class _IncompleteDocstoreError(ValueError):
    @override
    def __str__(self) -> str:
        return "nonempty docstore is missing a required collection"


class _DocstoreFile(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid")

    nodes: dict[str, JsonValue] = Field(default_factory=dict, alias="docstore/data")
    metadata: dict[str, JsonValue] = Field(
        default_factory=dict, alias="docstore/metadata"
    )
    ref_doc_info: dict[str, JsonValue] | None = Field(
        default=None, alias="docstore/ref_doc_info"
    )

    @model_validator(mode="after")
    def _validate_collections(self) -> Self:
        if (
            self.model_fields_set
            and {
                "nodes",
                "metadata",
            }
            - self.model_fields_set
        ):
            raise _IncompleteDocstoreError
        return self


class _PropertyGraphFile(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid")

    nodes: dict[str, JsonValue]
    relations: dict[str, JsonValue]
    triplets: tuple[tuple[str, str, str], ...]


def read_persisted_artifact_counts(staged: Path) -> PersistedArtifactCounts:
    """Count nodes and triplets in the pinned LlamaIndex storage JSON files."""
    docstore_path = staged / "docstore.json"
    graph_path = staged / "property_graph_store.json"
    docstore = _parse_docstore(docstore_path)
    graph = _parse_graph(graph_path)
    return PersistedArtifactCounts(
        node_count=len(docstore.nodes), triplet_count=len(graph.triplets)
    )


def _parse_docstore(path: Path) -> _DocstoreFile:
    try:
        return _DocstoreFile.model_validate_json(path.read_bytes())
    except OSError as error:
        raise ArtifactCountValidationError(path, "docstore cannot be read") from error
    except ValidationError as error:
        raise ArtifactCountValidationError(path, "docstore is malformed") from error


def _parse_graph(path: Path) -> _PropertyGraphFile:
    try:
        return _PropertyGraphFile.model_validate_json(path.read_bytes())
    except OSError as error:
        raise ArtifactCountValidationError(
            path, "property graph cannot be read"
        ) from error
    except ValidationError as error:
        raise ArtifactCountValidationError(
            path, "property graph is malformed"
        ) from error
