# Stage 4 Session Cards

Read the session contract in `../2026-08-18-knowledge-base-backend-session-index.md`. Detailed requirements are Tasks 8–10 in the original plan.

### S4-01: Deterministic mock provider bundle
- **Depends:** `S3-16`. **Files:** `indexes/providers.py`, provider tests, exports.
- **Outcome:** frozen provider bundle returns MockEmbedding/MockLLM and missing production settings raise one typed configuration error without secrets.
- **Commit:** `feat: add knowledge provider bundles`. **Stop:** after offline tests and commit.

### S4-02: Separate production relay providers
- **Depends:** `S4-01`. **Files:** providers and tests only.
- **Outcome:** embedding and LLM use their own base/key/model; embedding dimensions applied; no global LlamaIndex Settings mutation; constructors perform no HTTP.
- **Commit:** `feat: configure separate knowledge relays`. **Stop:** after constructor tests and commit.

### S4-03: Secret-free provider fingerprints
- **Depends:** `S4-02`. **Files:** providers/config tests and smallest fingerprint seam.
- **Outcome:** base/model/dimensions/extractor/prompt versions affect fingerprint; key-only changes do not; assertion output contains no key.
- **Commit:** `feat: fingerprint knowledge providers`. **Stop:** after fingerprint tests and commit.

### S4-04: Metadata and graph extractor factories
- **Depends:** `S4-03`. **Files:** providers and tests only.
- **Outcome:** injected LLM creates the four semantic extractors plus ImplicitPathExtractor and bounded SimpleLLMPathExtractor.
- **Commit:** `feat: build knowledge extractors`. **Stop:** after factory tests and commit.

### S4-05: Vector persistence and reload
- **Depends:** `S4-04`. **Files:** `indexes/vector.py`, `test_vector.py`.
- **Outcome:** empty VectorStoreIndex inserts nodes, persists same generation, reloads with MockEmbedding, and retrieves candidates with vector scores.
- **Commit:** `feat: persist local vector index`. **Stop:** after persistence test and commit.

### S4-06: Vector deletion and allow-list filtering
- **Depends:** `S4-05`. **Files:** vector and tests only.
- **Outcome:** delete by stable ref-doc removes results; supplied active-node allow-list is a hard postcondition.
- **Commit:** `feat: filter local vector retrieval`. **Stop:** after deletion/filter tests and commit.

### S4-07: BM25 from active generation docstore
- **Depends:** `S4-06`. **Files:** `query/keyword.py`, `test_keyword.py`.
- **Outcome:** reconstruct BM25 from active nodes without another authoritative text copy; map stable keyword scores and enforce allow-list.
- **Commit:** `feat: add local keyword retrieval`. **Stop:** after BM25 tests and commit.

### S4-08: Property-graph persistence and lineage
- **Depends:** `S4-07`. **Files:** `indexes/property_graph.py`, graph tests.
- **Outcome:** deterministic extractor produces one entity/relation per node; persist/reload preserves source/revision/node lineage and graph score.
- **Commit:** `feat: persist local property graph`. **Stop:** after graph lineage tests and commit.

### S4-09: Property-graph deletion integrity
- **Depends:** `S4-08`. **Files:** property graph and tests only.
- **Outcome:** ref-doc deletion removes source-tagged entities/relations; if library deletion is incomplete, rebuild staged graph from active nodes before activation.
- **Commit:** `fix: preserve graph deletion integrity`. **Stop:** after deletion test and commit.

### S4-10: Orchestrator added-source success path
- **Depends:** `S4-09`. **Files:** `ingestion/orchestrator.py`, orchestrator tests.
- **Outcome:** one added Source flows through reader, pipeline, both indexes, staging validation, catalog activation using injected ports only.
- **Commit:** `feat: ingest added knowledge sources`. **Stop:** after one success scenario and commit.

### S4-11: Orchestrator unchanged-source fast path
- **Depends:** `S4-10`. **Files:** orchestrator and tests only.
- **Outcome:** unchanged Sources invoke no reader, extractor, embedding, vector, graph, or generation write.
- **Commit:** `feat: skip unchanged knowledge sources`. **Stop:** after call-observation test and commit.

### S4-12: Orchestrator changed/reprocess/deleted paths
- **Depends:** `S4-11`. **Files:** orchestrator and tests only.
- **Outcome:** changed/reprocess delete old ref-doc in both indexes before insert; deleted removes both indexes and marks catalog deleted.
- **Commit:** `feat: update changed knowledge sources`. **Stop:** after three classification scenarios and commit.

### S4-13: Orchestrator staging failure isolation
- **Depends:** `S4-12`. **Files:** orchestrator and tests only.
- **Outcome:** graph failure after vector insertion leaves active revision/generation untouched and staging diagnosable or safely removed.
- **Commit:** `fix: isolate failed knowledge staging`. **Stop:** after failure test and commit.

### S4-14: Stage 4 specification review
- **Depends:** `S4-13`. **Scope:** read-only Tasks 8–10 compliance review. **Stop:** approve or one finding.
### S4-15: Stage 4 Ruff format gate
- **Depends:** approved `S4-14`. **Verify:** Ruff format check. **Stop:** report only.
### S4-16: Stage 4 Ruff lint gate
- **Depends:** `S4-15`. **Verify:** Ruff check. **Stop:** report only.
### S4-17: Stage 4 type gate
- **Depends:** `S4-16`. **Verify:** basedpyright. **Stop:** report only.
### S4-18: Stage 4 test gate
- **Depends:** `S4-17`. **Verify:** full pytest offline. **Stop:** report Stage 4 status.
