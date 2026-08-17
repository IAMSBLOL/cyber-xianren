"""Typed failures raised by the knowledge catalog repository."""

from pathlib import Path

from typing_extensions import override


class SourcePathConflictError(ValueError):
    """A canonical source path is already registered."""

    canonical_path: Path

    def __init__(self, canonical_path: Path) -> None:
        """Store the conflicting normalized path."""
        super().__init__(canonical_path)
        self.canonical_path = canonical_path

    @override
    def __str__(self) -> str:
        return f"knowledge source already registered: {self.canonical_path}"


class CatalogSourceNotFoundError(LookupError):
    """A source identity does not exist in the catalog."""

    source_id: str

    def __init__(self, source_id: str) -> None:
        """Store the missing source identity."""
        super().__init__(source_id)
        self.source_id = source_id

    @override
    def __str__(self) -> str:
        return f"knowledge source not found: {self.source_id}"


class IngestionRunNotFoundError(LookupError):
    """An ingestion run identity does not exist in the catalog."""

    run_id: str

    def __init__(self, run_id: str) -> None:
        """Store the missing run identity."""
        super().__init__(run_id)
        self.run_id = run_id

    @override
    def __str__(self) -> str:
        return f"ingestion run not found: {self.run_id}"


class CatalogProjectionLineageError(ValueError):
    """A node or relation does not belong to its activated revision."""

    projection_id: str
    expected_revision_id: str

    def __init__(self, projection_id: str, expected_revision_id: str) -> None:
        """Store the invalid projection and expected revision."""
        super().__init__(projection_id, expected_revision_id)
        self.projection_id = projection_id
        self.expected_revision_id = expected_revision_id

    @override
    def __str__(self) -> str:
        return f"invalid projection lineage: {self.projection_id}"


class GenerationConflictError(ValueError):
    """A generation identity was reused with different immutable metadata."""

    generation_id: str

    def __init__(self, generation_id: str) -> None:
        """Store the conflicting generation identity."""
        super().__init__(generation_id)
        self.generation_id = generation_id

    @override
    def __str__(self) -> str:
        return f"index generation metadata conflict: {self.generation_id}"
