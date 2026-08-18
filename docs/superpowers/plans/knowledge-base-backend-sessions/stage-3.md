# Stage 3 Session Cards

Read the session contract in `../2026-08-18-knowledge-base-backend-session-index.md`. Detailed requirements are Tasks 5–7 in `../2026-08-17-knowledge-base-backend.md`.

### S3-01: Supported-file scanner and streamed SHA-256
- **Depends:** `S2-07` green. **Files:** `ingestion/scanner.py`, `test_scanner.py`, package export.
- **Outcome:** recursive `.json/.pdf/.docx/.txt/.md` snapshots, unsupported extensions skipped, SHA-256 streamed in 1 MiB blocks. RED then GREEN.
- **Commit:** `feat: scan knowledge sources`. **Stop:** after targeted scanner tests and commit.

### S3-02: Scanner containment, canonical ordering, and metadata
- **Depends:** `S3-01`. **Files:** scanner and scanner tests only.
- **Outcome:** resolved paths cannot escape roots; results sort by normalized canonical path and include extension, media type, size, and mtime nanoseconds.
- **Commit:** `fix: harden knowledge source scanning`. **Stop:** after targeted tests and commit.

### S3-03: Pure incremental change classifier
- **Depends:** `S3-02`. **Files:** `ingestion/classifier.py`, `test_classifier.py`, exports.
- **Outcome:** complete added/changed/reprocess/unchanged/deleted matrix using real immutable domain values; stable path ordering; no filesystem or database access.
- **Commit:** `feat: classify incremental knowledge changes`. **Stop:** after classifier tests and commit.

### S3-04: Deterministic multi-format fixtures
- **Depends:** `S3-03`. **Files:** `tests/fixtures/knowledge/*` only.
- **Outcome:** committed JSON/TXT/Markdown/PDF/DOCX fixtures with the exact stable sentence and required nested/table content; builder is one-shot and tests never generate fixtures.
- **Commit:** `test: add knowledge reader fixtures`. **Stop:** after reproducing fixtures once and commit.

### S3-05: JSON canonical reader
- **Depends:** `S3-04`. **Files:** `ingestion/readers.py`, `test_readers.py`.
- **Outcome:** every JSON scalar leaf becomes a nonempty segment with stable JSONPath-like locator and source/revision lineage.
- **Commit:** `feat: normalize json knowledge sources`. **Stop:** after JSON-only tests and commit.

### S3-06: Text and Markdown canonical readers
- **Depends:** `S3-05`. **Files:** readers and reader tests only.
- **Outcome:** TXT line locators and Markdown heading context, with stable source/revision/ref-doc lineage.
- **Commit:** `feat: normalize text knowledge sources`. **Stop:** after TXT/Markdown tests and commit.

### S3-07: PDF canonical reader
- **Depends:** `S3-06`. **Files:** readers and reader tests only.
- **Outcome:** real fixture is read through the locked LlamaIndex PDF reader; segments preserve page locator starting at page 1.
- **Commit:** `feat: normalize pdf knowledge sources`. **Stop:** after PDF test and commit.

### S3-08: DOCX canonical reader
- **Depends:** `S3-07`. **Files:** readers and reader tests only.
- **Outcome:** paragraph and table-cell text are represented with distinct stable coordinates.
- **Commit:** `feat: normalize docx knowledge sources`. **Stop:** after DOCX test and commit.

### S3-09: Reader registry and unsupported-format boundary
- **Depends:** `S3-08`. **Files:** readers and reader tests only.
- **Outcome:** registry dispatches all five formats; typed error exposes extension/path but never file content.
- **Commit:** `feat: dispatch canonical knowledge readers`. **Stop:** after complete reader tests and commit.

### S3-10: Deterministic node lineage
- **Depends:** `S3-09`. **Files:** `ingestion/pipeline.py`, `test_pipeline.py`.
- **Outcome:** per-segment SentenceSplitter nodes use stable `build_node_id`, source relationship, source/revision/locator metadata, and `ref_doc_id=source_id`.
- **Commit:** `feat: build lineage aware knowledge nodes`. **Stop:** after lineage tests and commit.

### S3-11: Injected metadata transformations and final embedding
- **Depends:** `S3-10`. **Files:** pipeline and tests only.
- **Outcome:** accepts `Sequence[TransformComponent]`; file metadata precedes semantic extractors and embedding is last; tests use MockEmbedding and no network.
- **Commit:** `feat: add knowledge metadata pipeline`. **Stop:** after transformation-order tests and commit.

### S3-12: Stable reruns and fingerprint invalidation
- **Depends:** `S3-11`. **Files:** pipeline tests and smallest necessary pipeline/domain seam.
- **Outcome:** identical inputs yield identical node IDs; chunk change invalidates pipeline/revision; mtime-only change does not.
- **Commit:** `test: verify deterministic ingestion identities`. **Stop:** after targeted tests and commit.

### S3-13: Stage 3 Ruff format gate
- **Depends:** `S3-12`. **Verify:** `uv --directory backend run ruff format --check .`. **Stop:** report only.
### S3-14: Stage 3 Ruff lint gate
- **Depends:** `S3-13`. **Verify:** `uv --directory backend run ruff check .`. **Stop:** report only.
### S3-15: Stage 3 type gate
- **Depends:** `S3-14`. **Verify:** `uv --directory backend run basedpyright`. **Stop:** report only.
### S3-16: Stage 3 test gate
- **Depends:** `S3-15`. **Verify:** `uv --directory backend run pytest -v`. **Stop:** report Stage 3 status; do not begin Stage 4.
