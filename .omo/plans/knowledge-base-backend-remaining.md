# Knowledge Base Backend Remaining Work

## Source of truth

- Architecture: `docs/architecture/knowledge-base.md`
- Original plan: `docs/superpowers/plans/2026-08-17-knowledge-base-backend.md`
- Session cards: `docs/superpowers/plans/knowledge-base-backend-sessions/stage-4.md`, `stage-5.md`, `stage-6.md`
- Domain vocabulary: `CONTEXT.md`

This plan resumes the interrupted Stage 4 work and preserves the original architecture and acceptance criteria. The user's rapid-validation mode overrides repeated per-card review/quality gates: each implementation task runs only focused tests; Ruff, basedpyright, full pytest, Alembic round-trip, and the combined incremental scenario run once in the final wave. All automated LLM/index tests remain offline with `MockLLM` and `MockEmbedding`.

## Constraints

- Preserve stable Source/Revision/Node IDs, Citation lineage, atomic Index Generation activation, failed-staging isolation, and unchanged-source zero-work behavior.
- Do not weaken/delete existing tests. Do not add `Any`, `cast`, type-ignore directives, or network-dependent automated tests.
- Production LLM and embedding relays remain separate and secret-free in fingerprints/errors.
- Do not modify unrelated dirty files or push remotely.
- Commit all completed offline work once, after final verification.

## Todos

- [x] 1. Recover and validate the interrupted S4-01–S4-06 provider/vector implementation
  - Scope: existing untracked provider/vector modules, exports, fixtures, and their focused tests only.
  - Acceptance: provider bundles, separate relay construction, secret-free fingerprints, extractor factories, vector persistence/reload/deletion, and hard allow-list filtering match Tasks 8–9.
  - QA: focused provider and vector pytest files; no full-suite gate.

- [x] 2. Complete S4-07 local BM25 retrieval from the active generation docstore
  - Scope: `backend/src/cyber_xianren/knowledge/query/keyword.py`, exports, `backend/tests/knowledge/query/test_keyword.py`.
  - Acceptance: no second authoritative text copy; stable keyword scores; hard active-node allow-list.
  - QA: focused keyword tests, including empty/filtered candidates and stale-state rejection.

- [x] 3. Complete S4-08–S4-09 property-graph persistence, lineage, and deletion integrity
  - Scope: property-graph adapter, exports, focused graph tests.
  - Acceptance: deterministic offline extraction, persist/reload, entity/relation lineage to Source/Revision/Node, graph scores, and deletion integrity; rebuild staging from active Nodes if library deletion is incomplete.
  - QA: focused property-graph tests with MockLLM and deterministic extraction only.

- [x] 4. Complete S4-10–S4-13 ingestion orchestration and staging isolation
  - Scope: ingestion orchestrator, exports, focused orchestrator tests, smallest required port/model seams.
  - Acceptance: added, unchanged, changed, reprocess, deleted, and failed paths; unchanged invokes zero reader/pipeline/embedding/vector/graph/generation work; changed/reprocess delete old ref-docs before insert; failed staging never replaces active Revision/Generation.
  - QA: focused orchestrator scenarios; capture a diagnosable failed-staging artifact.

- [x] 5. Complete S5-01–S5-04 catalog hard filters and deterministic fusion
  - Scope: catalog allow-list queries, metadata filters, RRF fusion, exports, focused tests.
  - Acceptance: identity/status/media/extension/JSON metadata filters exclude inactive and superseded Nodes before retrieval; RRF is deterministic, deduplicated, top-k bounded, and preserves per-channel/graph provenance.
  - QA: focused repository and fusion tests.

- [x] 6. Complete S5-05–S5-08 Joint Query planning, Citations, and deep service interface
  - Scope: planner, context/citation builder, `KnowledgeBaseService`, exports, focused tests.
  - Acceptance: allow-list resolves first; only requested retrievers run; graph receives vector/keyword seeds; top-k applies after fusion; Citations retain Source/Revision/Node/locator lineage; explain=false omits trace only; service exposes only ingest/query/status and hides ORM/LlamaIndex/storage internals.
  - QA: focused planner/context/service tests.

- [x] 7. Complete S6-01–S6-05 FastAPI routes, provider error boundary, and lifespan container
  - Scope: knowledge routes/schemas, router registration, application lifespan/container, focused API/application tests.
  - Acceptance: status/ingest/query contracts, 422 invalid filters, stable secret-free 503 provider code, public-safe Citations, single app.state service construction, injectable test factory without global monkeypatches.
  - QA: focused HTTP tests using an in-process app and fake service.

- [x] 8. Complete S6-06–S6-09 recovery and cross-channel consistency
  - Scope: generation recovery, readiness/service boundary, orchestrator/query integration seams and tests.
  - Acceptance: invalid CURRENT falls back to newest valid Generation; incomplete staging stays diagnosable; catalog/disk mismatch raises readiness failure; interrupted changed ingestion preserves old queryability; deletion removes Source from metadata/vector/keyword/graph channels.
  - QA: focused recovery and four-channel deletion tests.

- [x] 9. Complete S6-10–S6-13 offline four-format E2E and one unified incremental scenario
  - Scope: end-to-end tests and narrow proven integration fixes.
  - Acceptance: real readers and local indexes ingest JSON/PDF/DOCX/TXT with deterministic providers; Joint Query returns format-specific Citation locators and graph lineage; a single final scenario proves unchanged zero-work, one changed Revision, one deleted Source removed across all channels, and restart reload without re-indexing.
  - QA: focused offline E2E only; no network.

- [x] 10. Complete S6-14 operations documentation
  - Scope: `README.MD` only.
  - Acceptance: separate relay base/key/model/dimensions, endpoints, local data, migrations, rebuild/recovery, and redacted commands are documented without secrets.
  - QA: documentation diff and command/example consistency inspection.

## Final verification wave

- [x] F1. Run final offline quality gates exactly once
  - Run dependency lock check, Ruff format check, Ruff lint, basedpyright, and full offline pytest once after all implementation inputs stop changing.
  - Run fresh and populated Alembic up/down/up round-trip once.
  - Do not claim any gate that was not run.

- [x] F2. Run final repository and secret audit, then create one local commit
  - Inspect status/diff, changed-file size/type-safety rules, ignored local data, secret leakage, test artifacts, and acceptance checklist.
  - Commit all scoped offline implementation once; do not push.

- [x] F3. Attempt real relay HTTP QA only after offline completion
  - If valid separate relay credentials are available, run redacted ingest/query/incremental/restart HTTP QA.
  - If credentials are unavailable, record S6-20/S6-21 as explicitly unverified without blocking the offline commit/report.
