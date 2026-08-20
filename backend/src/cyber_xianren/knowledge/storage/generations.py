"""Atomic local storage and activation for staged index generations."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import uuid4

from typing_extensions import override

from .artifacts import ArtifactCountValidationError, read_persisted_artifact_counts
from .manifest import GenerationManifest, ManifestParseError, validate_path_component

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class InvalidGenerationError(ValueError):
    """A generation path or its safe metadata fails lifecycle validation."""

    safe_path: Path
    reason: str

    @override
    def __str__(self) -> str:
        return f"invalid index generation at {self.safe_path}: {self.reason}"


@dataclass(frozen=True, slots=True)
class GenerationConflictError(ValueError):
    """An existing generation has different immutable manifest metadata."""

    generation_id: str

    @override
    def __str__(self) -> str:
        return f"index generation conflict: {self.generation_id}"


@dataclass(frozen=True, slots=True)
class LocalGenerationStore:
    """Filesystem-backed staged generations beneath one configured data root."""

    root: Path

    def __post_init__(self) -> None:
        """Normalize the configured root without creating it eagerly."""
        object.__setattr__(self, "root", self.root.resolve(strict=False))

    def create_staging(self, run_id: str) -> Path:
        """Create a unique direct staging child for one safe ingestion run."""
        safe_run_id = validate_path_component(run_id)
        staging_root = self._managed_directory("staging")
        staged = staging_root / f"{safe_run_id}-{uuid4()}"
        staged.mkdir()
        return staged

    def activate(self, staged: Path, manifest: GenerationManifest) -> Path:
        """Validate, durably persist, move, and atomically select a generation."""
        staged_path = self._validated_staging_path(staged)
        self._validate_required_files(staged_path, manifest)
        self._validate_artifact_counts(staged_path, manifest)
        indexes_root = self._managed_directory("indexes")
        target = indexes_root / manifest.generation_id
        if target.exists() or target.is_symlink():
            _, existing = self._read_generation(target, manifest.generation_id)
            if existing.manifest_hash() != manifest.manifest_hash():
                raise GenerationConflictError(manifest.generation_id)
            self._write_current(manifest.generation_id)
            return target
        self._write_durably(staged_path / "manifest.json", manifest.canonical_json())
        _ = staged_path.replace(target)
        self._write_current(manifest.generation_id)
        return target

    def current_generation(self) -> Path | None:
        """Return the selected valid generation or no generation when unset."""
        pointer = self.root / "CURRENT"
        if not pointer.exists():
            return None
        if pointer.is_symlink() or not pointer.is_file():
            raise InvalidGenerationError(pointer, "CURRENT is not a regular file")
        try:
            raw_pointer = pointer.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise InvalidGenerationError(pointer, "CURRENT cannot be read") from error
        generation_id = self._parse_current(raw_pointer, pointer)
        generation, _ = self._read_generation(
            self._managed_directory("indexes") / generation_id,
            generation_id,
        )
        return generation

    def recover(self) -> Path | None:
        return self.current_generation()

    def recover_latest_valid(self) -> Path | None:
        try:
            return self.current_generation()
        except InvalidGenerationError:
            indexes_root = self._managed_directory("indexes")
            candidates = sorted(
                (path for path in indexes_root.iterdir() if path.is_dir()),
                key=lambda path: path.stat().st_mtime_ns,
                reverse=True,
            )
            for candidate in candidates:
                try:
                    resolved, manifest = self._read_generation(candidate, candidate.name)
                except InvalidGenerationError:
                    continue
                self._write_current(manifest.generation_id)
                return resolved
            return None

    def _managed_directory(self, name: str) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        directory = self.root / name
        directory.mkdir(exist_ok=True)
        if directory.is_symlink() or not directory.is_dir():
            raise InvalidGenerationError(directory, "managed path is not a directory")
        return directory.resolve(strict=True)

    def _validated_staging_path(self, staged: Path) -> Path:
        try:
            resolved = staged.resolve(strict=True)
        except OSError as error:
            raise InvalidGenerationError(
                staged, "staging path does not exist"
            ) from error
        staging_root = self._managed_directory("staging")
        if (
            staged.is_symlink()
            or resolved.parent != staging_root
            or not resolved.is_dir()
        ):
            raise InvalidGenerationError(staged, "staging path is not a direct child")
        return resolved

    def _validate_required_files(
        self, staged: Path, manifest: GenerationManifest
    ) -> None:
        for filename in manifest.required_files:
            candidate = staged / filename
            if candidate.is_symlink() or not candidate.is_file():
                raise InvalidGenerationError(candidate, "required file is missing")

    def _read_generation(
        self, generation_path: Path, expected_generation_id: str
    ) -> tuple[Path, GenerationManifest]:
        indexes_root = self._managed_directory("indexes")
        try:
            resolved = generation_path.resolve(strict=True)
        except OSError as error:
            raise InvalidGenerationError(
                generation_path, "generation directory is missing"
            ) from error
        if (
            generation_path.is_symlink()
            or resolved.parent != indexes_root
            or not resolved.is_dir()
        ):
            raise InvalidGenerationError(generation_path, "generation path is unsafe")
        manifest_path = resolved / "manifest.json"
        if manifest_path.is_symlink() or not manifest_path.is_file():
            raise InvalidGenerationError(manifest_path, "manifest is missing")
        try:
            raw_manifest = manifest_path.read_bytes()
            manifest = GenerationManifest.from_json(raw_manifest)
        except (OSError, ManifestParseError) as error:
            raise InvalidGenerationError(
                manifest_path, "manifest is invalid"
            ) from error
        if manifest.canonical_json().encode("utf-8") != raw_manifest:
            raise InvalidGenerationError(manifest_path, "manifest is not canonical")
        if manifest.generation_id != expected_generation_id:
            raise InvalidGenerationError(
                manifest_path, "generation identity does not match path"
            )
        self._validate_required_files(resolved, manifest)
        self._validate_artifact_counts(resolved, manifest)
        return resolved, manifest

    @staticmethod
    def _validate_artifact_counts(
        generation_path: Path, manifest: GenerationManifest
    ) -> None:
        try:
            counts = read_persisted_artifact_counts(generation_path)
        except ArtifactCountValidationError as error:
            raise InvalidGenerationError(error.safe_path, error.reason) from error
        if counts.node_count != manifest.node_count:
            raise InvalidGenerationError(
                generation_path, "persisted node count mismatch"
            )
        if counts.triplet_count != manifest.triplet_count:
            raise InvalidGenerationError(
                generation_path, "persisted triplet count mismatch"
            )

    def _write_current(self, generation_id: str) -> None:
        current = self.root / "CURRENT"
        temporary = self.root / "CURRENT.tmp"
        self._write_durably(temporary, f"{generation_id}\n")
        _ = temporary.replace(current)

    @staticmethod
    def _parse_current(raw_pointer: str, pointer: Path) -> str:
        if not raw_pointer.endswith("\n") or raw_pointer.count("\n") != 1:
            raise InvalidGenerationError(pointer, "CURRENT has invalid content")
        try:
            return validate_path_component(raw_pointer[:-1])
        except ValueError as error:
            raise InvalidGenerationError(
                pointer, "CURRENT has unsafe identity"
            ) from error

    @staticmethod
    def _write_durably(path: Path, content: str) -> None:
        with path.open("w", encoding="utf-8", newline="\n") as output:
            _ = output.write(content)
            output.flush()
            os.fsync(output.fileno())
