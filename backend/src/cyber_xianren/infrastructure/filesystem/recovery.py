"""Recovery helpers for interrupted local blob publication."""

from datetime import UTC, datetime
from pathlib import Path

from cyber_xianren.contracts import AppError, ErrorCode


def recover_orphaned_temporary_files(root: Path, older_than: datetime) -> int:
    """Remove contained atomic-write temporary files older than a cutoff."""
    if older_than.tzinfo is None:
        raise AppError(
            code=ErrorCode.STORAGE_FAILURE,
            message="Temporary-file recovery cutoff must include a timezone",
        )
    root_path = root.resolve(strict=False)
    if not root_path.exists():
        return 0
    removed = 0
    try:
        for candidate in root_path.rglob("*.tmp"):
            resolved_candidate = candidate.resolve(strict=False)
            if not resolved_candidate.is_relative_to(root_path):
                continue
            modified_at = datetime.fromtimestamp(candidate.stat().st_mtime, tz=UTC)
            if modified_at <= older_than.astimezone(UTC):
                candidate.unlink()
                removed += 1
    except OSError as error:
        raise AppError(
            code=ErrorCode.STORAGE_FAILURE,
            message="Unable to recover orphaned temporary files",
        ) from error
    return removed
