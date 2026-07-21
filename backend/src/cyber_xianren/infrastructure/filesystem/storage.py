"""Filesystem implementations of the frozen document and artifact ports."""

from functools import partial
from pathlib import Path

from anyio import to_thread

from cyber_xianren.contracts import (
    AppError,
    ArtifactBlob,
    ArtifactId,
    ArtifactWriteRequest,
    DocumentBlob,
    DocumentId,
    DocumentWriteRequest,
    ErrorCode,
    StoredArtifact,
    StoredDocument,
    TaskId,
)
from cyber_xianren.infrastructure.filesystem.blob_store import BlobStore


class LocalDocumentStorage:
    """Store source documents in verified atomic binary envelopes."""

    def __init__(self, root: Path) -> None:
        """Configure the server-owned document storage root."""
        self._store: BlobStore = BlobStore(root, "document")

    async def write(self, request: DocumentWriteRequest) -> StoredDocument:
        """Atomically store or replace one source document."""
        record = await to_thread.run_sync(
            partial(
                self._store.write,
                str(request.document_id),
                None,
                request.filename,
                request.media_type,
                request.content,
            )
        )
        return StoredDocument(
            document_id=request.document_id,
            filename=record.filename,
            media_type=record.media_type,
            content_hash=record.content_hash,
            size_bytes=len(record.content),
        )

    async def read(self, document_id: DocumentId) -> DocumentBlob:
        """Read and verify one stored source document."""
        record = await to_thread.run_sync(
            self._store.read,
            str(document_id),
        )
        return DocumentBlob(
            metadata=StoredDocument(
                document_id=document_id,
                filename=record.filename,
                media_type=record.media_type,
                content_hash=record.content_hash,
                size_bytes=len(record.content),
            ),
            content=record.content,
        )

    async def delete(self, document_id: DocumentId) -> bool:
        """Delete one source document and report prior existence."""
        return await to_thread.run_sync(
            self._store.delete,
            str(document_id),
        )


class LocalArtifactStorage:
    """Store generated artifacts in verified atomic binary envelopes."""

    def __init__(self, root: Path) -> None:
        """Configure the server-owned artifact storage root."""
        self._store: BlobStore = BlobStore(root, "artifact")

    async def write(self, request: ArtifactWriteRequest) -> StoredArtifact:
        """Atomically store or replace one generated artifact."""
        record = await to_thread.run_sync(
            partial(
                self._store.write,
                str(request.artifact_id),
                str(request.task_id),
                request.filename,
                request.media_type,
                request.content,
            )
        )
        return StoredArtifact(
            artifact_id=request.artifact_id,
            task_id=request.task_id,
            filename=record.filename,
            media_type=record.media_type,
            content_hash=record.content_hash,
            size_bytes=len(record.content),
        )

    async def read(self, artifact_id: ArtifactId) -> ArtifactBlob:
        """Read and verify one stored generated artifact."""
        record = await to_thread.run_sync(
            self._store.read,
            str(artifact_id),
        )
        if record.task_id is None:
            raise AppError(
                code=ErrorCode.STORAGE_FAILURE,
                message="Artifact blob is missing its durable task identifier",
            )
        return ArtifactBlob(
            metadata=StoredArtifact(
                artifact_id=artifact_id,
                task_id=TaskId(record.task_id),
                filename=record.filename,
                media_type=record.media_type,
                content_hash=record.content_hash,
                size_bytes=len(record.content),
            ),
            content=record.content,
        )

    async def delete(self, artifact_id: ArtifactId) -> bool:
        """Delete one generated artifact and report prior existence."""
        return await to_thread.run_sync(
            self._store.delete,
            str(artifact_id),
        )
