## S4-01–S4-06 focused verification

Invocation:

```powershell
$env:UV_CACHE_DIR='D:\code2026\cyber-xianren\.uv-cache-s406'
uv --directory backend run pytest -p no:cacheprovider --basetemp D:\code2026\cyber-xianren\.pytest-s406 tests/knowledge/indexes/test_providers.py tests/knowledge/indexes/test_vector.py -q
```

Observable result: `8 passed in 3.70s`.

The first attempt without a writable pytest base directory failed during fixture setup with `PermissionError` on the host temp root; rerunning with workspace-local `--basetemp` passed. The provider and vector tests cover deterministic Mock providers, separate relay construction/fingerprints, extractor factories, vector persistence/reload, deletion, and allow-list filtering.

Cleanup: `.pytest-s406` retained as a local test artifact; no server or process resources were created.
