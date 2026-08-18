"""Immutable and canonical metadata for one index generation."""

from __future__ import annotations

import json
from collections.abc import (
    Mapping,  # noqa: TC003 - Pydantic resolves model fields at runtime.
)
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import PurePath
from types import MappingProxyType
from typing import ClassVar, Final, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from typing_extensions import override

DEFAULT_REQUIRED_FILES: Final[tuple[str, ...]] = (
    "docstore.json",
    "index_store.json",
    "graph_store.json",
    "default__vector_store.json",
    "property_graph_store.json",
)
CREATED_AT_FIELD: Final = "created_at"
REQUIRED_FILES_FIELD: Final = "required_files"


@dataclass(frozen=True, slots=True)
class ManifestParseError(ValueError):
    """Manifest data cannot be parsed into a strict generation manifest."""

    @override
    def __str__(self) -> str:
        return "invalid generation manifest"


@dataclass(frozen=True, slots=True)
class UnsafePathComponentError(ValueError):
    """An identity or filename cannot safely form one local path component."""

    value: str

    @override
    def __str__(self) -> str:
        return f"unsafe path component: {self.value!r}"


@dataclass(frozen=True, slots=True)
class InvalidManifestFieldError(ValueError):
    """A manifest field violates its immutable storage contract."""

    field: str

    @override
    def __str__(self) -> str:
        return f"invalid generation manifest field: {self.field}"


def validate_path_component(value: str) -> str:
    """Return one non-empty, portable path component or raise a typed error."""
    path = PurePath(value)
    if (
        not value
        or value in {".", ".."}
        or "/" in value
        or "\\" in value
        or path.is_absolute()
        or len(path.parts) != 1
    ):
        raise UnsafePathComponentError(value)
    return value


class GenerationManifest(BaseModel):
    """Frozen metadata that identifies and verifies a complete generation."""

    model_config: ClassVar[ConfigDict] = ConfigDict(
        extra="forbid", frozen=True, validate_default=True
    )

    generation_id: str
    run_id: str
    created_at: datetime
    pipeline_fingerprint: str
    source_revision_ids: Mapping[str, str]
    node_count: int = Field(ge=0)
    triplet_count: int = Field(ge=0)
    required_files: tuple[str, ...] = DEFAULT_REQUIRED_FILES

    @field_validator("generation_id", "run_id")
    @classmethod
    def _validate_identity(cls, value: str) -> str:
        """Parse identity fields as safe directory components."""
        return validate_path_component(value)

    @field_validator("created_at")
    @classmethod
    def _normalize_created_at(cls, value: datetime) -> datetime:
        """Require an aware time and normalize it to UTC."""
        if value.tzinfo is None or value.utcoffset() is None:
            raise InvalidManifestFieldError(CREATED_AT_FIELD)
        return value.astimezone(UTC)

    @field_validator("source_revision_ids", mode="after")
    @classmethod
    def _freeze_source_revisions(cls, value: Mapping[str, str]) -> Mapping[str, str]:
        """Copy mutable caller data into an immutable, serializable mapping."""
        return MappingProxyType(dict(value))

    @field_validator("required_files", mode="after")
    @classmethod
    def _validate_required_files(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Require an immutable, non-empty set of safe storage filenames."""
        if not value:
            raise InvalidManifestFieldError(REQUIRED_FILES_FIELD)
        return tuple(validate_path_component(name) for name in value)

    def canonical_json(self) -> str:
        """Serialize stable UTF-8-compatible JSON without secret-bearing fields."""
        payload = {
            "created_at": self.created_at.isoformat().replace("+00:00", "Z"),
            "generation_id": self.generation_id,
            "node_count": self.node_count,
            "pipeline_fingerprint": self.pipeline_fingerprint,
            "required_files": self.required_files,
            "run_id": self.run_id,
            "source_revision_ids": dict(self.source_revision_ids),
            "triplet_count": self.triplet_count,
        }
        return json.dumps(
            payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True
        )

    def manifest_hash(self) -> str:
        """Return the SHA-256 digest of this manifest's canonical JSON."""
        return sha256(self.canonical_json().encode("utf-8")).hexdigest()

    @classmethod
    def from_json(cls, payload: str | bytes) -> Self:
        """Parse strict external JSON into a frozen manifest value."""
        try:
            return cls.model_validate_json(payload)
        except ValidationError as error:
            raise ManifestParseError from error
