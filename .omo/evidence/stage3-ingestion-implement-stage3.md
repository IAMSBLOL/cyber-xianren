# Stage 3 ingestion evidence

## RED

- Scenario: scanner and change-classifier APIs do not exist before Stage 3 implementation.
- Invocation: `backend\.venv\Scripts\python.exe -m pytest -p no:cacheprovider tests/knowledge/ingestion/test_scanner.py tests/knowledge/ingestion/test_classifier.py -v`
- Observable: collection failed with `ModuleNotFoundError` for `cyber_xianren.knowledge.ingestion.scanner` and `.classifier`.

- Scenario: all Stage 3 contracts are absent before implementation.
- Invocation: `backend\.venv\Scripts\python.exe -m pytest -p no:cacheprovider tests/knowledge/ingestion -v`
- Observable: collection failed with `ModuleNotFoundError` for scanner, classifier, readers, and pipeline.

## Fixture construction

- Scenario: deterministic committed JSON, TXT, Markdown, PDF, and DOCX fixtures.
- Invocation: `backend\.venv\Scripts\python.exe tests\fixtures\knowledge\build_fixtures.py`
- Observable: `sample.json` (154 B), `sample.txt` (34 B), `sample.md` (47 B), `sample.pdf` (1378 B), and `sample.docx` (36719 B) were created under `backend/tests/fixtures/knowledge/`. Tests only consume these committed artifacts.

## GREEN

- Scenario: recursive supported-file scanning, 1 MiB streamed hash input, canonical ordering/metadata, resolved-root containment; pure added/changed/reprocess/unchanged/deleted classification; all five readers and unsupported boundary; stable lineage, source relation, transform ordering, MockEmbedding-last processing, and fingerprint/mtime identity behavior.
- Invocation: `backend\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp='.pytest-stage3-implement-stage3-green' tests/knowledge/ingestion -v`
- Observable: `20 passed in 4.98s`.
- Network boundary: pipeline tests instantiate `llama_index.core.embeddings.MockEmbedding(embed_dim=8)` only; no network credentials or model requests are used.

## Worktree check

- Scenario: edited Stage 3 files contain no whitespace errors.
- Invocation: `git diff --check`
- Observable: exit code 0 with no output.

## Follow-up purity correction

- Scenario: `classify_changes` must classify already-canonical immutable values without filesystem access.
- RED invocation: `backend\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp='.pytest-stage3-classifier-red' tests/knowledge/ingestion/test_classifier.py -v`
- RED observable: `1 failed, 6 passed`; the new resolve-forbidden test failed at `classifier._path_key()` because it invoked `Path.resolve()`.
- GREEN invocation: `backend\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp='.pytest-stage3-classifier-green' tests/knowledge/ingestion/test_classifier.py -v`
- GREEN observable: `7 passed in 3.88s`; `_path_key()` now normalizes the provided canonical value via `path.as_posix().casefold()` only.

## Verification scope note

- The full 20-case Stage 3 targeted suite passed before this follow-up purity correction. Per the parent coordinator's explicit instruction, only the classifier target was rerun afterward; no claim is made here that readers/pipeline/scanner were rerun after the final local DOCX parser refactor.

## Environment note

- Windows sandbox does not grant file-symlink privilege (`WinError 1314`). The scanner test uses a real file symlink where permitted; in this sandbox it injects only the enumerated outside candidate and verifies the same resolved-path containment branch. The implementation always resolves candidates before containment testing.
