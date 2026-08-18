# Stage 6 Session Cards

Read the session contract in `../2026-08-18-knowledge-base-backend-session-index.md`. Detailed requirements are Tasks 13–14 in the original plan.

### S6-01: Knowledge status route contract
- **Depends:** `S5-13`. **Files:** knowledge route module, API tests, router registration if required.
- **Outcome:** GET status maps a fake service result to frozen HTTP schema without internal paths/ORM values.
- **Commit:** `feat: expose knowledge status`. **Stop:** after route test and commit.

### S6-02: Knowledge ingest route contract
- **Depends:** `S6-01`. **Files:** routes and API tests only.
- **Outcome:** POST ingest returns run ID and added/changed/deleted/failed counts through the service only.
- **Commit:** `feat: expose knowledge ingestion`. **Stop:** after route test and commit.

### S6-03: Knowledge query route contract
- **Depends:** `S6-02`. **Files:** routes and API tests only.
- **Outcome:** POST query parses text, filters, modes, top-k, graph hops, explain; invalid filters yield 422; citations remain public-safe.
- **Commit:** `feat: expose joint knowledge query`. **Stop:** after query tests and commit.

### S6-04: Provider configuration HTTP boundary
- **Depends:** `S6-03`. **Files:** routes/application error mapping and API tests.
- **Outcome:** missing relay configuration returns 503 with stable `knowledge_provider_not_configured`; no secret is serialized.
- **Commit:** `feat: report knowledge provider readiness`. **Stop:** after 503 test and commit.

### S6-05: FastAPI lifespan dependency container
- **Depends:** `S6-04`. **Files:** `main.py`, router/application tests.
- **Outcome:** lifespan builds migrations/catalog/recovery/providers/indexes/service once on app.state; `create_app` accepts test service factory without global monkeypatches.
- **Commit:** `feat: initialize knowledge service lifespan`. **Stop:** after app lifecycle tests and commit.

### S6-06: Recovery chooses newest valid generation
- **Depends:** `S6-05`. **Files:** generation storage and recovery tests.
- **Outcome:** invalid CURRENT falls back to newest valid generation; incomplete staging remains untouched for diagnosis.
- **Commit:** `feat: recover valid knowledge generation`. **Stop:** after recovery tests and commit.

### S6-07: Recovery readiness against catalog
- **Depends:** `S6-06`. **Files:** recovery/service boundary and tests.
- **Outcome:** catalog-active generation missing/invalid on disk raises readiness failure rather than returning incomplete results.
- **Commit:** `feat: validate knowledge recovery readiness`. **Stop:** after readiness test and commit.

### S6-08: Interrupted changed-source queryability
- **Depends:** `S6-07`. **Files:** orchestrator/recovery tests and smallest implementation seam.
- **Outcome:** interrupted changed ingestion leaves the previous active revision queryable.
- **Commit:** `fix: retain active revision on interruption`. **Stop:** after scenario test and commit.

### S6-09: Deleted source removed from all channels
- **Depends:** `S6-08`. **Files:** orchestrator/query integration tests and smallest seam.
- **Outcome:** successful delete removes source from metadata, vector, keyword, and graph channels.
- **Commit:** `fix: remove deleted sources from retrieval`. **Stop:** after four-channel test and commit.

### S6-10: Real-service four-format ingestion E2E
- **Depends:** `S6-09`. **Files:** `test_end_to_end.py` only unless a proven integration defect needs one narrow fix.
- **Outcome:** temp SQLite/index/source roots ingest JSON/PDF/DOCX/TXT using real readers/indexes and deterministic test providers; four active sources.
- **Commit:** `test: ingest four knowledge formats end to end`. **Stop:** after E2E ingestion passes and commit.

### S6-11: E2E joint query citations
- **Depends:** `S6-10`. **Files:** E2E test and narrow fixes only.
- **Outcome:** all retrieval modes return citations with format-specific locators and graph lineage.
- **Commit:** `test: verify joint knowledge citations`. **Stop:** after query E2E passes and commit.

### S6-12: E2E unchanged ingestion fast path
- **Depends:** `S6-11`. **Files:** E2E test and narrow fixes only.
- **Outcome:** second unchanged ingestion performs zero reader, pipeline, embedding, vector, and graph writes.
- **Commit:** `test: verify unchanged ingestion skips work`. **Stop:** after observable zero-write proof and commit.

### S6-13: E2E changed and deleted sources
- **Depends:** `S6-12`. **Files:** E2E test and narrow fixes only.
- **Outcome:** TXT edit creates one changed revision; JSON deletion removes only JSON while three sources remain queryable.
- **Commit:** `test: verify incremental knowledge updates`. **Stop:** after scenarios pass and commit.

### S6-14: Relay and endpoint documentation
- **Depends:** `S6-13`. **Files:** `README.MD` only.
- **Outcome:** document separate LLM/embedding base/key/model/dimensions, endpoints, local data, migrations, rebuild/recovery, and redacted example commands.
- **Commit:** `docs: document knowledge base operation`. **Stop:** after diff review and commit.

### S6-15: Dependency lock gate
- **Depends:** `S6-14`. **Verify:** `uv --directory backend lock --check`. **Stop:** report only.
### S6-16: Final Ruff format gate
- **Depends:** `S6-15`. **Verify:** Ruff format check. **Stop:** report only.
### S6-17: Final Ruff lint gate
- **Depends:** `S6-16`. **Verify:** Ruff check. **Stop:** report only.
### S6-18: Final type gate
- **Depends:** `S6-17`. **Verify:** basedpyright. **Stop:** report only.
### S6-19: Final automated test and migration gate
- **Depends:** `S6-18`. **Verify:** full pytest plus fresh/populated Alembic up/down/up. **Stop:** report only.

### S6-20: Real relay HTTP ingest/query QA
- **Depends:** `S6-19`; valid separate relay credentials supplied externally.
- **Scope:** start real FastAPI service, ingest one real JSON/PDF/DOCX/TXT, query all modes with explain, record redacted commands/responses.
- **Stop:** report citations and provider path evidence; never print keys. No commit.

### S6-21: Real relay incremental/restart QA
- **Depends:** `S6-20`.
- **Scope:** edit one file, delete one file, ingest, verify exact changed/deleted behavior across four channels, restart and confirm same generation loads without re-indexing.
- **Stop:** report redacted evidence. No commit.

### S6-22: Final repository audit
- **Depends:** `S6-21`, or `S6-19` when credentials are unavailable and this limitation is explicit.
- **Scope:** inspect branch log, status, ignored data, secret leakage, diff check, acceptance checklist, and local commits. Do not push.
- **Stop:** produce final implementation report with verified/unverified items and credential blocker if applicable.
