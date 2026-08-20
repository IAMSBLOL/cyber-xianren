from __future__ import annotations

from pathlib import Path

import pytest

from cyber_xianren.knowledge.domain.models import (
    ChangeKind,
    SourceSnapshot,
    SourceStatus,
    StoredSource,
)
from cyber_xianren.knowledge.ingestion.classifier import classify_changes


def _snapshot(path: Path, content_hash: str) -> SourceSnapshot:
    return SourceSnapshot(
        canonical_path=path.resolve(),
        media_type="text/plain",
        extension=".txt",
        size_bytes=4,
        mtime_ns=1,
        content_hash=content_hash,
    )


def _stored(
    path: Path,
    content_hash: str | None,
    pipeline_fingerprint: str | None,
) -> StoredSource:
    return StoredSource(
        source_id=f"source-{path.stem}",
        canonical_path=path.resolve(),
        status=SourceStatus.ACTIVE,
        content_hash=content_hash,
        current_revision_id="revision-1",
        current_pipeline_fingerprint=pipeline_fingerprint,
    )


@pytest.mark.parametrize(
    ("stored_hash", "stored_pipeline", "present", "expected"),
    [
        (None, None, True, ChangeKind.ADDED),
        ("old", "pipeline-1", True, ChangeKind.CHANGED),
        ("same", "pipeline-0", True, ChangeKind.REPROCESS),
        ("same", "pipeline-1", True, ChangeKind.UNCHANGED),
        ("same", "pipeline-1", False, ChangeKind.DELETED),
    ],
)
def test_classify_changes_covers_each_incremental_change_kind(
    tmp_path: Path,
    stored_hash: str | None,
    stored_pipeline: str | None,
    present: bool,
    expected: ChangeKind,
) -> None:
    # Given: immutable catalog and scan values representing one state transition.
    path = tmp_path / "source.txt"
    stored = () if stored_hash is None else (_stored(path, stored_hash, stored_pipeline),)
    snapshots = () if not present else (_snapshot(path, "same"),)

    # When: the pure classifier compares the two collections.
    changes = classify_changes(stored, snapshots, "pipeline-1")

    # Then: exactly the expected lifecycle decision is returned.
    assert changes.items[0].kind is expected


def test_classify_changes_uses_canonical_path_order_for_mixed_results(
    tmp_path: Path,
) -> None:
    # Given: added, unchanged, and deleted paths supplied in arbitrary collection order.
    added = tmp_path / "a.txt"
    unchanged = tmp_path / "b.txt"
    deleted = tmp_path / "c.txt"
    stored = (
        _stored(deleted, "same", "pipeline-1"),
        _stored(unchanged, "same", "pipeline-1"),
    )
    snapshots = (_snapshot(unchanged, "same"), _snapshot(added, "same"))

    # When: the snapshots and stored sources are classified.
    changes = classify_changes(stored, snapshots, "pipeline-1")

    # Then: caller ordering cannot affect the canonical result ordering.
    assert [
        item.snapshot.canonical_path.name
        if item.snapshot is not None
        else item.stored_source.canonical_path.name
        for item in changes.items
    ] == ["a.txt", "b.txt", "c.txt"]


def test_classify_changes_never_resolves_paths_or_accesses_the_filesystem(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Given: already canonical immutable inputs and a forbidden path-resolution operation.
    path = tmp_path / "source.txt"
    snapshot = _snapshot(path, "same")
    stored = _stored(path, "same", "pipeline-1")

    def resolution_forbidden(_: Path, **__: str) -> Path:
        raise AssertionError("change classification must not resolve filesystem paths")

    monkeypatch.setattr(Path, "resolve", resolution_forbidden)

    # When: the classifier decides an unchanged source state.
    changes = classify_changes((stored,), (snapshot,), "pipeline-1")

    # Then: no filesystem operation is needed to produce the classification.
    assert changes.items[0].kind is ChangeKind.UNCHANGED
