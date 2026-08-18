# Stage 2 Session Cards

Read the session contract in `../2026-08-18-knowledge-base-backend-session-index.md`. The original specification is Task 4 in `../2026-08-17-knowledge-base-backend.md`.

### S2-01: Verify empty LlamaIndex docstore compatibility

- **Depends:** current interrupted Task 4 working tree at commits `d362187` and `beb7ed4`.
- **Scope:** run only the empty-docstore, malformed-docstore, and count-mismatch storage tests. Preserve the existing edits in `storage/artifacts.py`, `test_generations.py`, and `test_artifacts.py`.
- **Verify:** `uv --directory backend run pytest tests/knowledge/storage/test_artifacts.py tests/knowledge/storage/test_generations.py -v`.
- **Stop:** report RED/GREEN evidence and test count. Do not edit further or commit.

### S2-02: Run Task 4 static checks

- **Depends:** `S2-01` green.
- **Scope:** no feature edits unless a static diagnostic points to the three Task 4 files.
- **Verify:** Ruff format check, Ruff check, and basedpyright, each from `backend` through `uv`.
- **Stop:** report all three exit results. Do not run full pytest or commit.

### S2-03: Run Task 4 full regression suite

- **Depends:** `S2-02` green.
- **Scope:** verification only.
- **Verify:** `uv --directory backend run pytest -v`.
- **Stop:** report exact pass/fail count. Do not commit.

### S2-04: Commit empty-docstore compatibility

- **Depends:** `S2-01`–`S2-03` green.
- **Scope:** inspect the complete diff, ensure all touched Python files are at most 250 pure LOC, stage only the three Task 4 files, and run `git diff --staged --check`.
- **Commit:** `fix: accept empty llamaindex docstores`.
- **Stop:** report SHA and remaining untracked files. Do not review the commit.

### S2-05: Task 4 specification review

- **Depends:** `S2-04` commit.
- **Scope:** read-only comparison of Task 4 and architecture §6.2 against `e6f8a33..HEAD`. Reproduce valid empty, populated, mismatched-count, invalid staging, recovery, and old-generation retention behavior.
- **Stop:** output `APPROVE` or one prioritized finding with file/line evidence. Never edit or commit.

### S2-06: Task 4 code-quality review

- **Depends:** `S2-05` approved.
- **Scope:** read-only review for strict typing, filesystem safety, atomic pointer replacement, real LlamaIndex 0.14.23 compatibility, test quality, and 250 pure-LOC ceiling.
- **Stop:** output `APPROVE` or one prioritized finding. Never edit or commit.

### S2-07: Stage 2 quality gate

- **Depends:** `S2-06` approved.
- **Scope:** verification only; include a fresh populated Alembic down/up round-trip in a temporary directory.
- **Verify:** the four required Stage 2 commands plus the migration round-trip.
- **Stop:** report exact results and Stage 2 complete/incomplete. Do not begin Stage 3.
