"""Atomic binary-envelope storage shared by document and artifact adapters."""

import os
from base64 import b64decode, urlsafe_b64encode
from binascii import Error as Base64Error
from contextlib import suppress
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from cyber_xianren.contracts import AppError, ErrorCode
from cyber_xianren.infrastructure.filesystem.paths import (
    generated_blob_path,
    validate_client_filename,
)

_MAGIC = b"CYBER-XIANREN-BLOB-1"
_HEADER_FIELD_COUNT = 8
_PUBLISH_FAILURE = "Unable to publish local blob"
_READ_FAILURE = "Unable to read local blob"
_IDENTIFIER_MISMATCH = "Stored blob identifier does not match its path"
_DELETE_FAILURE = "Unable to delete local blob"
_INVALID_HEADER = "Stored blob header is invalid"
_CORRUPT_HEADER = "Stored blob header is corrupt"
_INVALID_NAMESPACE = "Stored blob namespace is invalid"
_CONTENT_VERIFICATION_FAILURE = "Stored blob content verification failed"


@dataclass(frozen=True, slots=True)
class BlobRecord:
    """Decoded internal storage envelope."""

    identifier: str
    task_id: str | None
    filename: str
    media_type: str
    content_hash: str
    content: bytes


class BlobStore:
    """Publish one complete blob through temporary-write and atomic replace."""

    def __init__(self, root: Path, namespace: str) -> None:
        """Configure one server-owned storage root and namespace."""
        self._root: Path = root.resolve(strict=False)
        self._namespace: str = namespace

    def write(
        self,
        identifier: str,
        task_id: str | None,
        filename: str,
        media_type: str,
        content: bytes,
    ) -> BlobRecord:
        """Durably write a complete binary envelope before publishing it."""
        validate_client_filename(filename)
        record = BlobRecord(
            identifier=identifier,
            task_id=task_id,
            filename=filename,
            media_type=media_type,
            content_hash=sha256(content).hexdigest(),
            content=content,
        )
        destination = generated_blob_path(
            self._root,
            self._namespace,
            identifier,
        )
        temporary = destination.with_name(f".{destination.name}.{uuid4().hex}.tmp")
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with temporary.open("xb") as handle:
                _ = handle.write(_encode_record(self._namespace, record))
                handle.flush()
                os.fsync(handle.fileno())
            _ = temporary.replace(destination)
        except OSError as error:
            with suppress(OSError):
                temporary.unlink(missing_ok=True)
            raise _storage_error(_PUBLISH_FAILURE) from error
        return record

    def read(self, identifier: str) -> BlobRecord:
        """Read and verify one complete binary envelope."""
        source = generated_blob_path(self._root, self._namespace, identifier)
        try:
            encoded = source.read_bytes()
        except FileNotFoundError as error:
            raise AppError(
                code=ErrorCode.NOT_FOUND,
                message=f"Stored blob was not found: {identifier}",
            ) from error
        except OSError as error:
            raise _storage_error(_READ_FAILURE) from error
        record = _decode_record(self._namespace, encoded)
        if record.identifier != identifier:
            raise _storage_error(_IDENTIFIER_MISMATCH)
        return record

    def delete(self, identifier: str) -> bool:
        """Delete one generated blob path and report prior existence."""
        destination = generated_blob_path(
            self._root,
            self._namespace,
            identifier,
        )
        try:
            destination.unlink()
        except FileNotFoundError:
            return False
        except OSError as error:
            raise _storage_error(_DELETE_FAILURE) from error
        return True


def _encode_record(namespace: str, record: BlobRecord) -> bytes:
    task_id = b"-" if record.task_id is None else _encode_text(record.task_id)
    header = b"\n".join(
        (
            _MAGIC,
            _encode_text(namespace),
            _encode_text(record.identifier),
            task_id,
            _encode_text(record.filename),
            _encode_text(record.media_type),
            record.content_hash.encode("ascii"),
            str(len(record.content)).encode("ascii"),
        )
    )
    return header + b"\n\n" + record.content


def _decode_record(namespace: str, encoded: bytes) -> BlobRecord:
    try:
        header, content = encoded.split(b"\n\n", maxsplit=1)
        fields = header.split(b"\n")
        if len(fields) != _HEADER_FIELD_COUNT or fields[0] != _MAGIC:
            raise _storage_error(_INVALID_HEADER)
        stored_namespace = _decode_text(fields[1])
        identifier = _decode_text(fields[2])
        task_id = None if fields[3] == b"-" else _decode_text(fields[3])
        filename = _decode_text(fields[4])
        media_type = _decode_text(fields[5])
        content_hash = fields[6].decode("ascii")
        size_bytes = int(fields[7].decode("ascii"))
    except (Base64Error, UnicodeDecodeError, ValueError) as error:
        raise _storage_error(_CORRUPT_HEADER) from error
    if stored_namespace != namespace:
        raise _storage_error(_INVALID_NAMESPACE)
    if size_bytes != len(content) or sha256(content).hexdigest() != content_hash:
        raise _storage_error(_CONTENT_VERIFICATION_FAILURE)
    return BlobRecord(
        identifier=identifier,
        task_id=task_id,
        filename=filename,
        media_type=media_type,
        content_hash=content_hash,
        content=content,
    )


def _encode_text(value: str) -> bytes:
    return urlsafe_b64encode(value.encode("utf-8"))


def _decode_text(value: bytes) -> str:
    return b64decode(value, altchars=b"-_", validate=True).decode("utf-8")


def _storage_error(message: str) -> AppError:
    return AppError(code=ErrorCode.STORAGE_FAILURE, message=message)
