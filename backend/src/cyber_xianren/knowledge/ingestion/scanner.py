"""Deterministic discovery of supported local knowledge sources."""

import hashlib
from collections.abc import Iterable
from pathlib import Path
from typing import Final

from cyber_xianren.knowledge.domain.models import SourceSnapshot

_HASH_BLOCK_SIZE: Final = 1024 * 1024
_MEDIA_TYPES: Final[dict[str, str]] = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".json": "application/json",
    ".md": "text/markdown",
    ".pdf": "application/pdf",
    ".txt": "text/plain",
}


def _normalized_path(path: Path) -> str:
    return path.as_posix().casefold()


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _content_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source_file:
        while block := source_file.read(_HASH_BLOCK_SIZE):
            digest.update(block)
    return digest.hexdigest()


class SourceScanner:
    """Discover immutable source snapshots beneath configured local roots."""

    def scan(self, roots: Iterable[Path]) -> tuple[SourceSnapshot, ...]:
        """Return supported files within roots in normalized canonical-path order."""
        snapshots: list[SourceSnapshot] = []
        for root in roots:
            resolved_root = root.resolve(strict=True)
            candidates = (
                (resolved_root,)
                if resolved_root.is_file()
                else tuple(resolved_root.rglob("*"))
            )
            for candidate in candidates:
                if not candidate.is_file():
                    continue
                resolved_path = candidate.resolve(strict=True)
                if not _is_within(resolved_path, resolved_root):
                    continue
                extension = resolved_path.suffix.casefold()
                media_type = _MEDIA_TYPES.get(extension)
                if media_type is None:
                    continue
                stat = resolved_path.stat()
                snapshots.append(
                    SourceSnapshot(
                        canonical_path=resolved_path,
                        media_type=media_type,
                        extension=extension,
                        size_bytes=stat.st_size,
                        mtime_ns=stat.st_mtime_ns,
                        content_hash=_content_hash(resolved_path),
                    )
                )
        return tuple(sorted(snapshots, key=lambda snapshot: _normalized_path(snapshot.canonical_path)))
