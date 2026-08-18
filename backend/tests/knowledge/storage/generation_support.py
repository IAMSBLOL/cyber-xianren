from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from cyber_xianren.knowledge.storage.manifest import GenerationManifest

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from pydantic import JsonValue

REQUIRED_FILES = (
    "docstore.json",
    "index_store.json",
    "graph_store.json",
    "default__vector_store.json",
    "property_graph_store.json",
)
CREATED_AT = datetime(2026, 8, 18, 12, 0, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class ManifestChanges:
    run_id: str = "run-1"
    pipeline_fingerprint: str = "pipeline-a"
    source_revision_ids: Mapping[str, str] | None = None
    node_count: int = 1
    triplet_count: int = 0


def make_manifest(
    generation_id: str, changes: ManifestChanges | None = None
) -> GenerationManifest:
    manifest_changes = changes or ManifestChanges()
    return GenerationManifest(
        generation_id=generation_id,
        run_id=manifest_changes.run_id,
        created_at=CREATED_AT,
        pipeline_fingerprint=manifest_changes.pipeline_fingerprint,
        source_revision_ids=manifest_changes.source_revision_ids
        or {"source-a": "revision-a"},
        node_count=manifest_changes.node_count,
        triplet_count=manifest_changes.triplet_count,
    )


def write_index_files(
    staged: Path,
    names: tuple[str, ...] = REQUIRED_FILES,
    node_count: int = 1,
    triplet_count: int = 0,
) -> None:
    docstore_nodes = {
        f"node-{number}": {
            "__data__": {
                "class_name": "TextNode",
                "id_": f"node-{number}",
                "text": "persisted node",
            },
            "__type__": "1",
        }
        for number in range(node_count)
    }
    triplets = [
        [f"entity-{number}-source", "mentions", f"entity-{number}-target"]
        for number in range(triplet_count)
    ]
    graph_nodes: dict[str, JsonValue] = {
        entity: {
            "embedding": None,
            "label": "entity",
            "name": entity,
            "properties": {},
        }
        for triplet in triplets
        for entity in (triplet[0], triplet[2])
    }
    graph_relations: dict[str, JsonValue] = {
        f"{triplet[0]}_{triplet[1]}_{triplet[2]}": {
            "label": triplet[1],
            "properties": {},
            "source_id": triplet[0],
            "target_id": triplet[2],
        }
        for triplet in triplets
    }
    artifact_contents = dict.fromkeys(names, "{}")
    artifact_contents["docstore.json"] = json.dumps(
        {"docstore/data": docstore_nodes, "docstore/metadata": {}}
    )
    artifact_contents["property_graph_store.json"] = json.dumps(
        {"nodes": graph_nodes, "relations": graph_relations, "triplets": triplets}
    )
    for name in names:
        _ = (staged / name).write_text(artifact_contents[name], encoding="utf-8")
