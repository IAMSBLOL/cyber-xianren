# Stage 5 Session Cards

Read the session contract in `../2026-08-18-knowledge-base-backend-session-index.md`. Detailed requirements are Tasks 11–12 in the original plan.

### S5-01: Catalog identity/status hard filters
- **Depends:** `S4-18`. **Files:** catalog repository and focused repository tests.
- **Outcome:** exact source ID, revision ID, source status, media type, and extension filters return a frozen node allow-list excluding inactive/superseded nodes.
- **Commit:** `feat: filter active knowledge nodes`. **Stop:** after focused tests and commit.

### S5-02: Catalog JSON metadata hard filters
- **Depends:** `S5-01`. **Files:** repository and tests only.
- **Outcome:** exact JSON metadata-key filters compose with identity filters before retrieval.
- **Commit:** `feat: filter knowledge node metadata`. **Stop:** after metadata tests and commit.

### S5-03: Reciprocal-rank fusion ordering
- **Depends:** `S5-02`. **Files:** `query/fusion.py`, fusion tests, exports.
- **Outcome:** RRF uses `sum(1/(k+rank))`, deduplicates node IDs, enforces final top-k, and breaks ties by node ID.
- **Commit:** `feat: rank joint knowledge candidates`. **Stop:** after ordering tests and commit.

### S5-04: Fusion provenance merge
- **Depends:** `S5-03`. **Files:** fusion and tests only.
- **Outcome:** retain each channel score and merge entities/relations without duplicates.
- **Commit:** `feat: preserve retrieval channel provenance`. **Stop:** after provenance tests and commit.

### S5-05: Planner filter ordering and mode selection
- **Depends:** `S5-04`. **Files:** `query/planner.py`, planner tests.
- **Outcome:** catalog allow-list resolves first; only requested retrievers run; every retriever receives the same allow-list.
- **Commit:** `feat: plan filtered knowledge queries`. **Stop:** after interaction tests and commit.

### S5-06: Planner graph seeds and final top-k
- **Depends:** `S5-05`. **Files:** planner and tests only.
- **Outcome:** graph receives vector/keyword seeds; RRF top-k applies after fusion, not independently by channel.
- **Commit:** `feat: fuse joint knowledge queries`. **Stop:** after seed/top-k tests and commit.

### S5-07: Citations and optional explanation
- **Depends:** `S5-06`. **Files:** `query/context.py`, planner/context tests.
- **Outcome:** candidates enrich source path/current revision and produce stable source/revision/node/locator citations; explain false omits trace only.
- **Commit:** `feat: build knowledge citations`. **Stop:** after citation tests and commit.

### S5-08: Deep KnowledgeBaseService interface
- **Depends:** `S5-07`. **Files:** `knowledge/service.py`, service tests.
- **Outcome:** only `ingest`, `query`, and `status` are exposed; callers cannot observe ORM, sessions, LlamaIndex classes, providers, or generation paths.
- **Commit:** `feat: add knowledge base service`. **Stop:** after service contract tests and commit.

### S5-09: Stage 5 specification review
- **Depends:** `S5-08`. **Scope:** read-only Tasks 11–12 review. **Stop:** approve or one finding.
### S5-10: Stage 5 Ruff format gate
- **Depends:** approved `S5-09`. **Verify:** Ruff format check. **Stop:** report only.
### S5-11: Stage 5 Ruff lint gate
- **Depends:** `S5-10`. **Verify:** Ruff check. **Stop:** report only.
### S5-12: Stage 5 type gate
- **Depends:** `S5-11`. **Verify:** basedpyright. **Stop:** report only.
### S5-13: Stage 5 test gate
- **Depends:** `S5-12`. **Verify:** full pytest offline. **Stop:** report Stage 5 status.
