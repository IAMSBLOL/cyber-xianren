"""Server-owned local path generation and filename validation."""

from hashlib import sha256
from pathlib import Path

from cyber_xianren.contracts import AppError, ErrorCode

_WINDOWS_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{number}" for number in range(1, 10)}
    | {f"LPT{number}" for number in range(1, 10)}
)
_MAX_FILENAME_BYTES = 255
_CONTROL_CHARACTER_LIMIT = 32
_WINDOWS_ILLEGAL_CHARACTERS = frozenset('<>:"|?*')


def validate_client_filename(filename: str) -> None:
    """Reject filenames that are unsafe on supported local filesystems."""
    reserved_stem = filename.split(".", maxsplit=1)[0].rstrip(" .").upper()
    invalid = (
        not filename
        or filename in {".", ".."}
        or "/" in filename
        or "\\" in filename
        or filename.endswith((" ", "."))
        or len(filename.encode("utf-8")) > _MAX_FILENAME_BYTES
        or any(ord(character) < _CONTROL_CHARACTER_LIMIT for character in filename)
        or any(character in _WINDOWS_ILLEGAL_CHARACTERS for character in filename)
        or reserved_stem in _WINDOWS_RESERVED_NAMES
    )
    if invalid:
        raise AppError(
            code=ErrorCode.STORAGE_FAILURE,
            message="Filename is not valid for local storage",
        )


def generated_blob_path(root: Path, namespace: str, identifier: str) -> Path:
    """Map an opaque identifier to a contained, server-generated blob path."""
    root_path = root.resolve(strict=False)
    digest = sha256(f"{namespace}\0{identifier}".encode()).hexdigest()
    candidate = root_path / digest[:2] / digest[2:4] / f"{digest}.blob"
    resolved_candidate = candidate.resolve(strict=False)
    if not resolved_candidate.is_relative_to(root_path):
        raise AppError(
            code=ErrorCode.STORAGE_FAILURE,
            message="Generated storage path escaped its configured root",
        )
    return resolved_candidate
