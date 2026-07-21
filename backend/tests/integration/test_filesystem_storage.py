from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import anyio
import pytest

from cyber_xianren.contracts import (
    AppError,
    ArtifactId,
    ArtifactStorage,
    ArtifactWriteRequest,
    DocumentId,
    DocumentStorage,
    DocumentWriteRequest,
    ErrorCode,
    TaskId,
)
from cyber_xianren.infrastructure.filesystem import (
    LocalArtifactStorage,
    LocalDocumentStorage,
    recover_orphaned_temporary_files,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_document_and_artifact_storage_round_trip_and_delete(tmp_path: Path) -> None:
    # Given: separate local document and artifact storage roots.
    documents = LocalDocumentStorage(tmp_path / "documents")
    artifacts = LocalArtifactStorage(tmp_path / "artifacts")
    assert isinstance(documents, DocumentStorage)
    assert isinstance(artifacts, ArtifactStorage)

    async def scenario() -> tuple[bytes, bytes, bool, bool, bool, bool]:
        _ = await documents.write(
            DocumentWriteRequest(
                document_id=DocumentId("document-1"),
                filename="source.txt",
                media_type="text/plain",
                content=b"source-content",
            )
        )
        _ = await artifacts.write(
            ArtifactWriteRequest(
                artifact_id=ArtifactId("artifact-1"),
                task_id=TaskId("task-1"),
                filename="answer.md",
                media_type="text/markdown",
                content=b"artifact-content",
            )
        )

        # When: both records are read and then deleted twice.
        document = await documents.read(DocumentId("document-1"))
        artifact = await artifacts.read(ArtifactId("artifact-1"))
        first_document_delete = await documents.delete(DocumentId("document-1"))
        second_document_delete = await documents.delete(DocumentId("document-1"))
        first_artifact_delete = await artifacts.delete(ArtifactId("artifact-1"))
        second_artifact_delete = await artifacts.delete(ArtifactId("artifact-1"))
        return (
            document.content,
            artifact.content,
            first_document_delete,
            second_document_delete,
            first_artifact_delete,
            second_artifact_delete,
        )

    # Then: content round-trips and deletion reports durable existence accurately.
    assert anyio.run(scenario) == (
        b"source-content",
        b"artifact-content",
        True,
        False,
        True,
        False,
    )


@pytest.mark.parametrize(
    "filename",
    [
        "../secret.txt",
        "..\\secret.txt",
        "CON.txt",
        "trailing.",
        "bad\x00.txt",
        "bad:name.txt",
    ],
)
def test_storage_rejects_path_traversal_and_illegal_filenames(
    tmp_path: Path,
    filename: str,
) -> None:
    # Given: a storage request carrying an untrusted filename.
    storage = LocalDocumentStorage(tmp_path / "documents")

    async def scenario() -> ErrorCode:
        # When: the request attempts to publish content.
        with pytest.raises(AppError) as error:
            _ = await storage.write(
                DocumentWriteRequest(
                    document_id=DocumentId("document-unsafe"),
                    filename=filename,
                    media_type="text/plain",
                    content=b"unsafe",
                )
            )
        return error.value.code

    # Then: validation rejects it before any blob is published.
    assert anyio.run(scenario) is ErrorCode.STORAGE_FAILURE
    assert not tuple(tmp_path.rglob("*.blob"))


def test_storage_paths_are_server_generated_from_identifiers(tmp_path: Path) -> None:
    # Given: a client filename that must never become a server path.
    root = tmp_path / "documents"
    storage = LocalDocumentStorage(root)

    async def scenario() -> None:
        _ = await storage.write(
            DocumentWriteRequest(
                document_id=DocumentId("../../document-id"),
                filename="client-name.txt",
                media_type="text/plain",
                content=b"safe",
            )
        )

    # When: the document is persisted using its opaque identifier.
    anyio.run(scenario)
    blob_paths = tuple(root.rglob("*.blob"))

    # Then: one hashed path remains contained under the configured root.
    assert len(blob_paths) == 1
    relative_path = blob_paths[0].relative_to(root)
    assert "client-name" not in str(relative_path)
    assert ".." not in relative_path.parts


def test_failed_atomic_replace_preserves_previous_content(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Given: an existing document and a replacement operation that will fail.
    storage = LocalDocumentStorage(tmp_path / "documents")
    request = DocumentWriteRequest(
        document_id=DocumentId("document-atomic"),
        filename="source.txt",
        media_type="text/plain",
        content=b"old-content",
    )

    async def scenario() -> tuple[ErrorCode, bytes]:
        _ = await storage.write(request)

        def fail_replace(source: Path, destination: Path) -> None:
            del source, destination
            failure_message = "injected replace failure"
            raise OSError(failure_message)

        monkeypatch.setattr(
            "cyber_xianren.infrastructure.filesystem.blob_store.Path.replace",
            fail_replace,
        )

        # When: a fully written temporary file cannot replace the live blob.
        with pytest.raises(AppError) as error:
            _ = await storage.write(
                DocumentWriteRequest(
                    document_id=request.document_id,
                    filename=request.filename,
                    media_type=request.media_type,
                    content=b"new-content",
                )
            )
        old_blob = await storage.read(request.document_id)
        return error.value.code, old_blob.content

    # Then: the stable error is returned and the old blob remains readable.
    assert anyio.run(scenario) == (ErrorCode.STORAGE_FAILURE, b"old-content")
    assert not tuple(tmp_path.rglob("*.tmp"))


def test_storage_rejects_corrupt_blob_content(tmp_path: Path) -> None:
    # Given: a published document whose local envelope is later corrupted.
    root = tmp_path / "documents"
    storage = LocalDocumentStorage(root)

    async def scenario() -> ErrorCode:
        _ = await storage.write(
            DocumentWriteRequest(
                document_id=DocumentId("document-corrupt"),
                filename="source.txt",
                media_type="text/plain",
                content=b"valid-content",
            )
        )
        blob_path = next(root.rglob("*.blob"))
        _ = blob_path.write_bytes(b"corrupt")

        # When: the corrupted envelope is read through the storage boundary.
        with pytest.raises(AppError) as error:
            _ = await storage.read(DocumentId("document-corrupt"))
        return error.value.code

    # Then: integrity validation exposes the stable storage failure code.
    assert anyio.run(scenario) is ErrorCode.STORAGE_FAILURE


def test_orphan_recovery_removes_only_expired_temporary_files(tmp_path: Path) -> None:
    # Given: one old temporary file, one fresh temporary file, and one live blob.
    old_temporary = tmp_path / ".old.tmp"
    fresh_temporary = tmp_path / ".fresh.tmp"
    live_blob = tmp_path / "live.blob"
    for path in (old_temporary, fresh_temporary, live_blob):
        _ = path.write_bytes(b"content")
    now = datetime(2026, 7, 21, 9, 0, tzinfo=UTC)
    old_timestamp = (now - timedelta(hours=2)).timestamp()
    os.utime(old_temporary, (old_timestamp, old_timestamp))

    # When: recovery removes temporary files older than one hour.
    removed = recover_orphaned_temporary_files(
        tmp_path,
        older_than=now - timedelta(hours=1),
    )

    # Then: only the expired orphan is removed.
    assert removed == 1
    assert not old_temporary.exists()
    assert fresh_temporary.exists()
    assert live_blob.exists()
