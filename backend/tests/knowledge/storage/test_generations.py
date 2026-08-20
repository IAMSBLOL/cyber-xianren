from pathlib import Path

import pytest
from llama_index.core.graph_stores.simple_labelled import SimplePropertyGraphStore
from llama_index.core.storage.docstore import SimpleDocumentStore
from pydantic import ValidationError

from cyber_xianren.knowledge.storage.generations import (
    GenerationConflictError,
    InvalidGenerationError,
    LocalGenerationStore,
)
from cyber_xianren.knowledge.storage.manifest import (
    GenerationManifest,
    UnsafePathComponentError,
)

from .generation_support import (
    CREATED_AT,
    REQUIRED_FILES,
    ManifestChanges,
)
from .generation_support import (
    make_manifest as _manifest,
)
from .generation_support import (
    write_index_files as _write_index_files,
)


def test_activate_switches_current_pointer_only_after_validation(
    tmp_path: Path,
) -> None:
    # Given: a complete staging generation and a previously retained generation.
    store = LocalGenerationStore(tmp_path)
    prior = store.create_staging("prior-run")
    _write_index_files(prior)
    activated_prior = store.activate(prior, _manifest("generation-prior"))
    staged = store.create_staging("run-1")
    _write_index_files(staged)

    # When: the complete staged generation activates.
    activated = store.activate(staged, _manifest("generation-1"))

    # Then: the pointer changes after moving and both generations remain valid.
    assert activated == tmp_path / "indexes" / "generation-1"
    assert store.current_generation() == activated
    assert (activated / "manifest.json").is_file()
    assert not staged.exists()
    assert (tmp_path / "CURRENT").read_text(encoding="utf-8") == "generation-1\n"
    assert activated_prior.is_dir()


def test_invalid_staging_never_replaces_current_generation(tmp_path: Path) -> None:
    # Given: an activated generation and an incomplete staged replacement.
    store = LocalGenerationStore(tmp_path)
    valid = store.create_staging("run-1")
    _write_index_files(valid)
    activated = store.activate(valid, _manifest("generation-1"))
    incomplete = store.create_staging("run-2")
    _write_index_files(incomplete, REQUIRED_FILES[:-1])

    # When: activation checks the incomplete staging directory.
    with pytest.raises(InvalidGenerationError):
        _ = store.activate(
            incomplete, _manifest("generation-2", ManifestChanges(run_id="run-2"))
        )

    # Then: the active generation and invalid evidence remain unchanged.
    assert store.current_generation() == activated
    assert incomplete.is_dir()
    assert activated.is_dir()


def test_node_count_mismatch_never_replaces_current_generation(tmp_path: Path) -> None:
    # Given: an active generation and staged LlamaIndex JSON with one persisted node.
    store = LocalGenerationStore(tmp_path)
    active_staging = store.create_staging("run-1")
    _write_index_files(active_staging)
    activated = store.activate(active_staging, _manifest("generation-1"))
    mismatched_staging = store.create_staging("run-2")
    _write_index_files(mismatched_staging, node_count=1)

    # When: activation claims two nodes for the one-node docstore artifact.
    with pytest.raises(InvalidGenerationError):
        _ = store.activate(
            mismatched_staging,
            _manifest("generation-2", ManifestChanges(node_count=2)),
        )

    # Then: CURRENT remains on the valid generation and staging stays available.
    assert store.current_generation() == activated
    assert mismatched_staging.is_dir()


def test_triplet_count_mismatch_never_replaces_current_generation(
    tmp_path: Path,
) -> None:
    # Given: an active generation and staged LlamaIndex JSON with one graph triplet.
    store = LocalGenerationStore(tmp_path)
    active_staging = store.create_staging("run-1")
    _write_index_files(active_staging)
    activated = store.activate(active_staging, _manifest("generation-1"))
    mismatched_staging = store.create_staging("run-2")
    _write_index_files(mismatched_staging, triplet_count=1)

    # When: activation claims zero triplets for the one-triplet graph artifact.
    with pytest.raises(InvalidGenerationError):
        _ = store.activate(mismatched_staging, _manifest("generation-2"))

    # Then: CURRENT remains on the valid generation and staging stays available.
    assert store.current_generation() == activated
    assert mismatched_staging.is_dir()


def test_library_empty_docstore_activates_zero_count_generation(tmp_path: Path) -> None:
    # Given: actual empty LlamaIndex docstore and property-graph persistence artifacts.
    store = LocalGenerationStore(tmp_path)
    staged = store.create_staging("empty-run")
    _write_index_files(staged, node_count=0, triplet_count=0)
    SimpleDocumentStore().persist(str(staged / "docstore.json"))
    SimplePropertyGraphStore().persist(str(staged / "property_graph_store.json"))
    manifest = _manifest("generation-empty", ManifestChanges(node_count=0))
    assert (staged / "docstore.json").read_text(encoding="utf-8") == "{}"

    # When: the zero-count generation activates through the normal lifecycle.
    activated = store.activate(staged, manifest)

    # Then: activation and recovery accept the valid library-generated empty docstore.
    assert activated == tmp_path / "indexes" / manifest.generation_id
    assert store.recover() == activated


def test_manifest_hash_is_canonical_and_caller_mutation_isolated() -> None:
    # Given: equivalent source mappings in differing insertion order.
    first_input = {"source-b": "revision-b", "source-a": "revision-a"}
    second_input = {"source-a": "revision-a", "source-b": "revision-b"}
    first = _manifest("generation-1", ManifestChanges(source_revision_ids=first_input))
    second = _manifest(
        "generation-1", ManifestChanges(source_revision_ids=second_input)
    )
    original_hash = first.manifest_hash()

    # When: a caller mutates its original mapping after manifest construction.
    first_input["source-a"] = "changed"

    # Then: canonical hashes remain deterministic and contain no secret fields.
    assert first.manifest_hash() == second.manifest_hash() == original_hash
    assert (
        first.manifest_hash()
        != _manifest(
            "generation-1", ManifestChanges(pipeline_fingerprint="pipeline-b")
        ).manifest_hash()
    )
    assert first.source_revision_ids["source-a"] == "revision-a"
    assert "secret" not in first.canonical_json().lower()


@pytest.mark.parametrize(
    ("generation_id", "run_id", "required_files"),
    [
        ("../generation", "run-1", REQUIRED_FILES),
        ("generation-1", "../run", REQUIRED_FILES),
        ("generation-1", "run-1", ("../index_store.json",)),
    ],
)
def test_unsafe_identities_or_filenames_are_rejected(
    generation_id: str, run_id: str, required_files: tuple[str, ...]
) -> None:
    # Given: unsafe manifest identity data at the persistence boundary.
    # When: the manifest parses those values.
    # Then: strict validation rejects them.
    with pytest.raises(ValidationError):
        _ = GenerationManifest(
            generation_id=generation_id,
            run_id=run_id,
            created_at=CREATED_AT,
            pipeline_fingerprint="pipeline-a",
            source_revision_ids={},
            node_count=0,
            triplet_count=0,
            required_files=required_files,
        )


def test_unsafe_staged_path_never_touches_current(tmp_path: Path) -> None:
    # Given: an activated generation and a complete directory outside staging.
    store = LocalGenerationStore(tmp_path)
    staged = store.create_staging("run-1")
    _write_index_files(staged)
    activated = store.activate(staged, _manifest("generation-1"))
    outside = tmp_path.parent / "outside-staging"
    _ = outside.mkdir()
    _write_index_files(outside)

    # When: activation receives a path not directly under the staging root.
    with pytest.raises(InvalidGenerationError):
        _ = store.activate(outside, _manifest("generation-2"))

    # Then: the current pointer remains the known valid generation.
    assert store.current_generation() == activated


def test_unsafe_run_id_is_rejected_before_staging_exists(tmp_path: Path) -> None:
    # Given: a store whose lazy staging directory does not yet exist.
    store = LocalGenerationStore(tmp_path)

    # When: staging receives a traversal-shaped run identifier.
    with pytest.raises(UnsafePathComponentError):
        _ = store.create_staging("../run")

    # Then: no staging directory is created for the unsafe identity.
    assert not (tmp_path / "staging").exists()


@pytest.mark.parametrize(
    "corruption",
    [
        "pointer",
        "missing-manifest",
        "malformed-manifest",
        "malformed-docstore",
        "missing-file",
    ],
)
def test_corrupted_current_generation_is_detected_and_recovery_retains_staging(
    tmp_path: Path, corruption: str
) -> None:
    # Given: an activated generation and an incomplete staging directory.
    store = LocalGenerationStore(tmp_path)
    staged = store.create_staging("run-1")
    _write_index_files(staged)
    activated = store.activate(staged, _manifest("generation-1"))
    incomplete = store.create_staging("diagnostic-run")

    # When: the current pointer or its target becomes corrupt.
    target, replacement = {
        "pointer": (tmp_path / "CURRENT", "../escape\n"),
        "missing-manifest": (activated / "manifest.json", None),
        "malformed-manifest": (activated / "manifest.json", "{"),
        "malformed-docstore": (activated / "docstore.json", "{"),
        "missing-file": (activated / REQUIRED_FILES[0], None),
    }[corruption]
    if replacement is None:
        target.unlink()
    else:
        _ = target.write_text(replacement, encoding="utf-8")

    # Then: read and recovery report typed corruption without deleting evidence.
    with pytest.raises(InvalidGenerationError):
        _ = store.current_generation()
    with pytest.raises(InvalidGenerationError):
        _ = store.recover()
    assert incomplete.is_dir()


def test_recover_latest_valid_repairs_corrupt_current_without_touching_staging(
    tmp_path: Path,
) -> None:
    store = LocalGenerationStore(tmp_path)
    first = store.create_staging("run-1")
    _write_index_files(first)
    store.activate(first, _manifest("generation-1"))
    second = store.create_staging("run-2")
    _write_index_files(second)
    store.activate(second, _manifest("generation-2", ManifestChanges(run_id="run-2")))
    diagnostic = store.create_staging("diagnostic")
    _write_index_files(diagnostic, REQUIRED_FILES[:-1])
    (tmp_path / "CURRENT").write_text("missing-generation\n", encoding="utf-8")

    recovered = store.recover_latest_valid()

    assert recovered == tmp_path / "indexes" / "generation-2"
    assert diagnostic.is_dir()
    assert (tmp_path / "CURRENT").read_text(encoding="utf-8") == "generation-2\n"


def test_retry_is_idempotent_only_for_exact_existing_manifest(tmp_path: Path) -> None:
    # Given: one activated immutable generation.
    store = LocalGenerationStore(tmp_path)
    staged = store.create_staging("run-1")
    _write_index_files(staged)
    manifest = _manifest("generation-1")
    activated = store.activate(staged, manifest)
    retry = store.create_staging("run-1")
    _write_index_files(retry)

    # When: an exact retry and then a conflicting retry use the same generation ID.
    assert store.activate(retry, manifest) == activated
    conflicting = store.create_staging("run-2")
    _write_index_files(conflicting)
    with pytest.raises(GenerationConflictError):
        _ = store.activate(
            conflicting, _manifest("generation-1", ManifestChanges(run_id="run-2"))
        )

    # Then: no conflicting activation overwrites the original generation.
    assert store.current_generation() == activated
    assert conflicting.is_dir()
