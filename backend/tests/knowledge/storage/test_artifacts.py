from pathlib import Path

import pytest

from cyber_xianren.knowledge.storage.artifacts import (
    ArtifactCountValidationError,
    read_persisted_artifact_counts,
)


@pytest.mark.parametrize(
    "docstore_contents",
    [
        '{"docstore/metadata":{}}',
        '{"docstore/data":[],"docstore/metadata":{}}',
    ],
)
def test_nonempty_or_wrong_typed_docstore_remains_invalid(
    tmp_path: Path, docstore_contents: str
) -> None:
    # Given: a docstore with a missing or wrong-typed populated node collection.
    _ = (tmp_path / "docstore.json").write_text(docstore_contents, encoding="utf-8")
    _ = (tmp_path / "property_graph_store.json").write_text(
        '{"nodes":{},"relations":{},"triplets":[]}', encoding="utf-8"
    )

    # When: artifact count parsing crosses the strict persistence boundary.
    with pytest.raises(ArtifactCountValidationError) as raised:
        _ = read_persisted_artifact_counts(tmp_path)

    # Then: malformed populated artifacts remain rejected rather than becoming empty.
    assert raised.value.reason == "docstore is malformed"
