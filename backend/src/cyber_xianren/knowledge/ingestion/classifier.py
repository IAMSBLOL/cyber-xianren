"""Pure incremental-change classification for scanned knowledge sources."""

from collections.abc import Sequence
from pathlib import Path

from cyber_xianren.knowledge.domain.models import (
    ChangeItem,
    ChangeKind,
    ChangeSet,
    SourceSnapshot,
    StoredSource,
)


def _path_key(path: Path) -> str:
    return path.as_posix().casefold()


def _classify_present(
    snapshot: SourceSnapshot,
    stored_source: StoredSource | None,
    pipeline_fingerprint: str,
) -> ChangeItem:
    if stored_source is None:
        return ChangeItem(ChangeKind.ADDED, snapshot, None)
    if stored_source.content_hash != snapshot.content_hash:
        return ChangeItem(ChangeKind.CHANGED, snapshot, stored_source)
    if stored_source.current_pipeline_fingerprint != pipeline_fingerprint:
        return ChangeItem(ChangeKind.REPROCESS, snapshot, stored_source)
    return ChangeItem(ChangeKind.UNCHANGED, snapshot, stored_source)


def classify_changes(
    stored_sources: Sequence[StoredSource],
    snapshots: Sequence[SourceSnapshot],
    pipeline_fingerprint: str,
) -> ChangeSet:
    """Classify current snapshots without performing filesystem or database I/O."""
    stored_by_path = {_path_key(source.canonical_path): source for source in stored_sources}
    snapshots_by_path = {_path_key(snapshot.canonical_path): snapshot for snapshot in snapshots}
    items = [
        _classify_present(snapshot, stored_by_path.get(path), pipeline_fingerprint)
        for path, snapshot in snapshots_by_path.items()
    ]
    items.extend(
        ChangeItem(ChangeKind.DELETED, None, source)
        for path, source in stored_by_path.items()
        if path not in snapshots_by_path
    )
    return ChangeSet(
        items=tuple(
            sorted(
                items,
                key=lambda item: _path_key(
                    item.snapshot.canonical_path
                    if item.snapshot is not None
                    else item.stored_source.canonical_path
                ),
            )
        )
    )
