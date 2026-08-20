# S4-07 keyword retrieval evidence

- Scenario: BM25 rebuild from an active-generation `SimpleDocumentStore`, stable keyword scores/lineage, hard node allow-list filtering, empty-corpus behavior, and stale-node rejection.
- Invocation: `UV_CACHE_DIR=D:\\code2026\\cyber-xianren\\.uv-cache-keyword uv --directory backend run pytest -p no:cacheprovider tests/knowledge/query/test_keyword.py -q`
- Result: `4 passed in 2.10s`.
- Implementation: `backend/src/cyber_xianren/knowledge/query/keyword.py`; package export in `backend/src/cyber_xianren/knowledge/query/__init__.py`.
- Cleanup: no source/test cleanup performed; `.uv-cache-keyword` is a local validation cache.
