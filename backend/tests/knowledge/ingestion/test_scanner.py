from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from cyber_xianren.knowledge.ingestion.scanner import SourceScanner


def test_scan_returns_sorted_supported_snapshots_with_streamed_hashes(
    tmp_path: Path,
) -> None:
    # Given: supported files spanning more than one scanner hash block and one ignored file.
    expected_content = b"a" * (1024 * 1024 + 17)
    (tmp_path / "z-last.txt").write_bytes(expected_content)
    (tmp_path / "a-first.md").write_text("# First\n", encoding="utf-8")
    (tmp_path / "ignored.bin").write_bytes(expected_content)

    # When: the root is recursively scanned.
    snapshots = SourceScanner().scan((tmp_path,))

    # Then: only supported files have canonical, ordered, complete snapshots.
    assert [snapshot.canonical_path.name for snapshot in snapshots] == [
        "a-first.md",
        "z-last.txt",
    ]
    assert snapshots[1].content_hash == hashlib.sha256(expected_content).hexdigest()
    assert snapshots[1].size_bytes == len(expected_content)
    assert snapshots[1].mtime_ns > 0
    assert snapshots[1].extension == ".txt"
    assert snapshots[1].media_type == "text/plain"
    assert all(snapshot.canonical_path.is_absolute() for snapshot in snapshots)


def test_scan_excludes_symlinked_file_resolved_outside_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Given: a supported file only reachable through a symlink that leaves the root.
    outside = tmp_path.parent / "outside.md"
    outside.write_text("outside", encoding="utf-8")
    link = tmp_path / "escape.md"
    try:
        link.symlink_to(outside)
    except OSError as error:
        if error.winerror != 1314:
            pytest.fail(f"test environment could not create file symlink: {error}")

        def escaped_candidate(_: Path, __: str) -> tuple[Path, ...]:
            return (outside,)

        monkeypatch.setattr(Path, "rglob", escaped_candidate)

    # When: the scanner resolves candidate paths.
    snapshots = SourceScanner().scan((tmp_path,))

    # Then: the resolved path outside the configured root is never returned.
    assert snapshots == ()
