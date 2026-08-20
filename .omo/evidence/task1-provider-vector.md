# Task 1 provider/vector evidence

Date: 2026-08-20
Scope: S4-01–S4-06 provider and local vector adapter only.

## Focused pytest

Command (clean provider run):

```text
$env:TMPDIR='C:\Users\17353\.codex\visualizations\2026\08\19\01a0198a-2a3d-73c1-8855-7ccf4c6c49a5\task1-pytest-tmp'; $env:TEMP=$env:TMPDIR; $env:TMP=$env:TMPDIR; $env:UV_CACHE_DIR='C:\Users\17353\.codex\visualizations\2026\08\19\01a0198a-2a3d-73c1-8855-7ccf4c6c49a5\task1-uv-cache'; uv --directory backend run pytest -p no:cacheprovider tests/knowledge/indexes/test_providers.py -vv
```

Exit code: `0`; result: `5 passed in 5.06s`.

Command (clean vector run):

```text
$env:TMPDIR='C:\Users\17353\.codex\visualizations\2026\08\19\01a0198a-2a3d-73c1-8855-7ccf4c6c49a5\task1-pytest-tmp'; $env:TEMP=$env:TMPDIR; $env:TMP=$env:TMPDIR; $env:UV_CACHE_DIR='C:\Users\17353\.codex\visualizations\2026\08\19\01a0198a-2a3d-73c1-8855-7ccf4c6c49a5\task1-uv-cache'; uv --directory backend run pytest -p no:cacheprovider tests/knowledge/indexes/test_vector.py -vv
```

Exit code: `0`; result: `3 passed in 5.88s`.

The initial combined invocation of both focused files reached all 8 tests (5 provider passes, vector persistence/deletion errors, allow-list pass) but exited `1` because the pre-existing `backend/.pytest_cache` and default pytest temp root were permission denied. The reruns above redirected temp paths and disabled only the cache plugin; no product code was changed for that environment issue.

## Direct library-surface scenario

Invocation: `uv --directory backend run python -` with deterministic `build_test_providers(embed_dim=8)`, a temporary generation directory, `LocalVectorIndex.create_empty`, `upsert_revision`, `persist`, `load`, `retrieve`, `delete_revision`, second `persist`/`load`, and docstore check.

Exit code: `0`. Binary observables:

```text
generation_exists_during_run=True
allow_list_nodes=allowed
reloaded_lineage=source-a/revision-a/paragraph-2
deletion_results=empty
docstore_allowed=absent
```

This proves persisted reload, source/revision/locator mapping, hard allow-list filtering, deletion after reload, and docstore removal using only offline mock providers.

## Cleanup

Temporary directories created for this validation were:

- `C:\Users\17353\.codex\visualizations\2026\08\19\01a0198a-2a3d-73c1-8855-7ccf4c6c49a5\task1-pytest-tmp`
- `C:\Users\17353\.codex\visualizations\2026\08\19\01a0198a-2a3d-73c1-8855-7ccf4c6c49a5\task1-scenario-tmp`
- `C:\Users\17353\.codex\visualizations\2026\08\19\01a0198a-2a3d-73c1-8855-7ccf4c6c49a5\task1-uv-cache`

They were removed after the scenario. No generated index/model files were written to the repository.

## Scoped diff

No provider/vector source or test files were modified during validation. Existing unrelated untracked work remains untouched.
