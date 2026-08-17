# Knowledge Base Backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local, single-user knowledge-base backend that incrementally ingests JSON/PDF/DOCX/TXT, persists catalog state in SQLite, maintains LlamaIndex vector and property-graph indexes, and exposes explainable joint retrieval.

**Architecture:** SQLite and SQLAlchemy 2.x are the authoritative catalog for sources, revisions, lineage, runs, and active index generations. LlamaIndex owns document processing plus vector/property-graph storage behind narrow adapters; generation directories are staged and atomically activated. Production LLM and embedding calls use separately configurable OpenAI-compatible relay endpoints, while deterministic tests use LlamaIndex mock providers. Query planning applies SQLite metadata filters first, then fuses vector, BM25, and graph candidates into citation-bearing results.

**Tech Stack:** Python 3.11, FastAPI, Pydantic Settings, SQLAlchemy 2.0.52, Alembic 1.19.1, SQLite, LlamaIndex 0.14.23, llama-index-llms-openai 0.7.10, llama-index-embeddings-openai 0.6.0, llama-index-readers-file 0.6.0, llama-index-retrievers-bm25 0.7.1, pytest, Ruff, basedpyright, uv

**Approved design:** `docs/architecture/knowledge-base.md`

---

## Delivery stages

| Stage | Tasks | Observable result | Depends on |
| --- | --- | --- | --- |
| 1. Foundation | 1-2 | Typed configuration, domain contracts, deterministic IDs | Existing FastAPI app |
| 2. SQLite catalog | 3-4 | Migrated SQLite database and atomic generation manifests | Stage 1 |
| 3. Incremental ingestion | 5-7 | Multi-format canonical documents and correct change classification | Stage 2 |
| 4. LlamaIndex indexes | 8-10 | Persisted vector/property graph generation with lineage | Stage 3, configured providers |
| 5. Joint retrieval | 11-12 | Metadata + vector + BM25 + graph fusion with citations | Stage 4 |
| 6. API and recovery | 13-14 | HTTP ingestion/query surface and real multi-format QA | Stage 5 |

Stages are sequential. Tasks inside a stage should also be executed in order because later task contracts import types created earlier. Stop at every stage gate and run the full backend quality suite before continuing.

## File responsibility map

```text
backend/src/cyber_xianren/
├── core/
│   └── config.py                         # Process configuration only
├── knowledge/
│   ├── __init__.py                       # Public package description; no exports
│   ├── domain/
│   │   ├── models.py                     # Immutable domain values and query/result types
│   │   ├── identity.py                   # Stable SHA-256 identifiers/fingerprints
│   │   └── ports.py                      # Narrow Protocol seams
│   ├── catalog/
│   │   ├── database.py                   # SQLite engine/session lifecycle and PRAGMAs
│   │   ├── models.py                     # SQLAlchemy persistence models only
│   │   └── repository.py                 # Catalog transactions and projections
│   ├── storage/
│   │   ├── manifest.py                   # Index generation manifest schema
│   │   └── generations.py                # Stage/validate/activate/recover directories
│   ├── ingestion/
│   │   ├── scanner.py                    # Filesystem snapshots and SHA-256
│   │   ├── classifier.py                 # added/changed/reprocess/deleted/unchanged
│   │   ├── readers.py                    # File reader registry and canonical segments
│   │   ├── pipeline.py                   # Segment splitting, metadata extraction, embeddings
│   │   └── orchestrator.py               # One ingestion-run transaction workflow
│   ├── indexes/
│   │   ├── providers.py                  # LLM/embedding construction from settings
│   │   ├── vector.py                     # VectorStoreIndex adapter
│   │   └── property_graph.py             # PropertyGraphIndex adapter
│   ├── query/
│   │   ├── fusion.py                     # Candidate normalization and RRF
│   │   ├── planner.py                    # Joint retrieval orchestration
│   │   └── context.py                    # Context/citation construction
│   └── service.py                        # Deep application interface for API callers
├── api/routes/
│   └── knowledge.py                      # HTTP schemas and routes only
└── main.py                               # App lifespan and dependency container

backend/migrations/                       # Alembic revisions
backend/tests/knowledge/                  # Unit and integration tests by module
backend/tests/fixtures/knowledge/         # JSON/PDF/DOCX/TXT QA corpus
```

Do not create generic `utils.py`, `services.py`, or repository base classes. Each adapter exists because there are already two implementations: the real local adapter and a test fake.

---

## Stage 1: Foundation

### Task 1: Add knowledge-base dependencies and settings

**Files:**
- Modify: `backend/pyproject.toml`
- Modify: `backend/uv.lock`
- Modify: `backend/src/cyber_xianren/core/config.py`
- Modify: `backend/.env.example`
- Modify: `.gitignore`
- Create: `backend/tests/core/test_config.py`

- [ ] **Step 1: Write the failing settings test**

```python
from pathlib import Path

from cyber_xianren.core.config import Settings


def test_knowledge_settings_have_safe_local_defaults() -> None:
    settings = Settings(_env_file=None)

    assert settings.knowledge_data_dir == Path("data/knowledge")
    assert settings.knowledge_source_dirs == ()
    assert settings.knowledge_pipeline_version == "1"
    assert settings.knowledge_chunk_size == 512
    assert settings.knowledge_chunk_overlap == 64
    assert settings.knowledge_embedding_model is None
    assert settings.knowledge_llm_model is None
    assert settings.knowledge_embedding_api_base is None
    assert settings.knowledge_llm_api_base is None
    assert settings.knowledge_embedding_api_key is None
    assert settings.knowledge_llm_api_key is None
```

- [ ] **Step 2: Run the focused test and confirm the red state**

Run: `uv --directory backend run pytest tests/core/test_config.py -v`

Expected: FAIL because the `knowledge_*` settings do not exist.

- [ ] **Step 3: Add version-bounded dependencies**

Run:

```powershell
uv --directory backend add "alembic>=1.19.1,<2" "llama-index-core>=0.14.23,<0.15" "llama-index-embeddings-openai>=0.6.0,<0.7" "llama-index-llms-openai>=0.7.10,<0.8" "llama-index-readers-file>=0.6.0,<0.7" "llama-index-retrievers-bm25>=0.7.1,<0.8" "sqlalchemy>=2.0.52,<2.1"
uv --directory backend add --dev "python-docx>=1.2.0,<2" "reportlab>=5.0.0,<6"
```

Expected: `pyproject.toml` and `uv.lock` resolve without changing Python `>=3.11`.

- [ ] **Step 4: Add immutable knowledge settings**

Extend `Settings` with exactly these fields:

```python
from pathlib import Path

from pydantic import SecretStr

# Existing imports and settings remain.

    knowledge_data_dir: Path = Path("data/knowledge")
    knowledge_source_dirs: tuple[Path, ...] = ()
    knowledge_pipeline_version: str = "1"
    knowledge_chunk_size: int = Field(default=512, ge=64)
    knowledge_chunk_overlap: int = Field(default=64, ge=0)
    knowledge_graph_max_paths_per_chunk: int = Field(default=10, ge=1)
    knowledge_retrieval_top_k: int = Field(default=8, ge=1)
    knowledge_graph_hops: int = Field(default=1, ge=0, le=3)
    knowledge_embedding_model: str | None = None
    knowledge_llm_model: str | None = None
    knowledge_embedding_api_base: str | None = None
    knowledge_llm_api_base: str | None = None
    knowledge_embedding_api_key: SecretStr | None = None
    knowledge_llm_api_key: SecretStr | None = None
    knowledge_embedding_dimensions: int | None = Field(default=None, ge=1)
    knowledge_openai_timeout_seconds: float = Field(default=60.0, gt=0)
    knowledge_openai_max_retries: int = Field(default=3, ge=0, le=10)
```

Add a model validator or field validation that rejects `chunk_overlap >= chunk_size`.

- [ ] **Step 5: Document environment variables and ignore local data**

Append to `backend/.env.example`:

```dotenv
CYBER_XIANREN_KNOWLEDGE_DATA_DIR=data/knowledge
CYBER_XIANREN_KNOWLEDGE_SOURCE_DIRS=["data/sources"]
CYBER_XIANREN_KNOWLEDGE_PIPELINE_VERSION=1
CYBER_XIANREN_KNOWLEDGE_CHUNK_SIZE=512
CYBER_XIANREN_KNOWLEDGE_CHUNK_OVERLAP=64
CYBER_XIANREN_KNOWLEDGE_GRAPH_MAX_PATHS_PER_CHUNK=10
CYBER_XIANREN_KNOWLEDGE_RETRIEVAL_TOP_K=8
CYBER_XIANREN_KNOWLEDGE_GRAPH_HOPS=1
CYBER_XIANREN_KNOWLEDGE_EMBEDDING_MODEL=
CYBER_XIANREN_KNOWLEDGE_LLM_MODEL=
CYBER_XIANREN_KNOWLEDGE_EMBEDDING_API_BASE=https://relay.example.com/v1
CYBER_XIANREN_KNOWLEDGE_LLM_API_BASE=https://relay.example.com/v1
CYBER_XIANREN_KNOWLEDGE_EMBEDDING_API_KEY=
CYBER_XIANREN_KNOWLEDGE_LLM_API_KEY=
CYBER_XIANREN_KNOWLEDGE_EMBEDDING_DIMENSIONS=
CYBER_XIANREN_KNOWLEDGE_OPENAI_TIMEOUT_SECONDS=60
CYBER_XIANREN_KNOWLEDGE_OPENAI_MAX_RETRIES=3
```

Append to the repository `.gitignore`:

```gitignore
backend/data/knowledge/
backend/data/sources/
```

- [ ] **Step 6: Run configuration and lock verification**

Run:

```powershell
uv --directory backend lock --check
uv --directory backend run pytest tests/core/test_config.py -v
uv --directory backend run ruff check src/cyber_xianren/core/config.py tests/core/test_config.py
uv --directory backend run basedpyright src/cyber_xianren/core/config.py tests/core/test_config.py
```

Expected: all commands exit 0.

- [ ] **Step 7: Commit the dependency baseline**

```bash
git add .gitignore backend/.env.example backend/pyproject.toml backend/uv.lock backend/src/cyber_xianren/core/config.py backend/tests/core/test_config.py
git commit -m "build: add knowledge base dependencies"
```

### Task 2: Define immutable domain contracts and stable identities

**Files:**
- Create: `backend/src/cyber_xianren/knowledge/__init__.py`
- Create: `backend/src/cyber_xianren/knowledge/domain/__init__.py`
- Create: `backend/src/cyber_xianren/knowledge/domain/models.py`
- Create: `backend/src/cyber_xianren/knowledge/domain/identity.py`
- Create: `backend/src/cyber_xianren/knowledge/domain/ports.py`
- Create: `backend/tests/knowledge/domain/test_identity.py`
- Create: `backend/tests/knowledge/domain/test_models.py`

- [ ] **Step 1: Write failing deterministic identity tests**

```python
from cyber_xianren.knowledge.domain.identity import (
    build_node_id,
    build_pipeline_fingerprint,
    build_revision_id,
)


def test_revision_and_node_ids_are_deterministic() -> None:
    pipeline = build_pipeline_fingerprint(
        pipeline_version="1",
        parser="pdf-reader:1",
        chunk_size=512,
        chunk_overlap=64,
        embedding_model="relay-embedding-model",
        embedding_api_base="https://embed.example.com/v1",
        embedding_dimensions=1536,
        llm_model="relay-chat-model",
        llm_api_base="https://chat.example.com/v1",
        extractor="metadata:1",
    )

    revision_id = build_revision_id("source-1", "content-hash", pipeline)
    repeated = build_revision_id("source-1", "content-hash", pipeline)
    node_id = build_node_id(revision_id, 3, "text-hash", "page:2")

    assert revision_id == repeated
    assert len(revision_id) == 64
    assert len(node_id) == 64
```

- [ ] **Step 2: Run the test and confirm the red state**

Run: `uv --directory backend run pytest tests/knowledge/domain -v`

Expected: collection fails because the knowledge domain package does not exist.

- [ ] **Step 3: Implement the identity module**

```python
"""Stable identifiers for knowledge-base lineage."""

import hashlib
import json
from collections.abc import Mapping
from typing import Final

SHA256_HEX_LENGTH: Final = 64


def _digest(parts: Mapping[str, object]) -> str:
    payload = json.dumps(
        parts,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()
    return hashlib.sha256(payload).hexdigest()


def build_pipeline_fingerprint(
    *,
    pipeline_version: str,
    parser: str,
    chunk_size: int,
    chunk_overlap: int,
    embedding_model: str,
    embedding_api_base: str,
    embedding_dimensions: int | None,
    llm_model: str,
    llm_api_base: str,
    extractor: str,
) -> str:
    return _digest(
        {
            "pipeline_version": pipeline_version,
            "parser": parser,
            "chunk_size": chunk_size,
            "chunk_overlap": chunk_overlap,
            "embedding_model": embedding_model,
            "embedding_api_base": embedding_api_base,
            "embedding_dimensions": embedding_dimensions,
            "llm_model": llm_model,
            "llm_api_base": llm_api_base,
            "extractor": extractor,
        }
    )


def build_revision_id(
    source_id: str, content_hash: str, pipeline_fingerprint: str
) -> str:
    return _digest(
        {
            "source_id": source_id,
            "content_hash": content_hash,
            "pipeline_fingerprint": pipeline_fingerprint,
        }
    )


def build_node_id(
    revision_id: str, ordinal: int, text_hash: str, locator_key: str
) -> str:
    return _digest(
        {
            "revision_id": revision_id,
            "ordinal": ordinal,
            "text_hash": text_hash,
            "locator_key": locator_key,
        }
    )
```

- [ ] **Step 4: Define domain values in `models.py`**

Create frozen, slotted dataclasses and `StrEnum` values for:

```python
class SourceStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"
    DELETED = "deleted"
    ERROR = "error"


class RevisionStatus(StrEnum):
    STAGING = "staging"
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    FAILED = "failed"


class ChangeKind(StrEnum):
    ADDED = "added"
    CHANGED = "changed"
    REPROCESS = "reprocess"
    DELETED = "deleted"
    UNCHANGED = "unchanged"


class RetrievalMode(StrEnum):
    METADATA = "metadata"
    VECTOR = "vector"
    KEYWORD = "keyword"
    GRAPH = "graph"
```

Also define these exact values:

```python
@dataclass(frozen=True, slots=True)
class SourceSnapshot:
    canonical_path: Path
    media_type: str
    extension: str
    size_bytes: int
    mtime_ns: int
    content_hash: str


@dataclass(frozen=True, slots=True)
class StoredSource:
    source_id: str
    canonical_path: Path
    status: SourceStatus
    content_hash: str | None
    current_revision_id: str | None
    current_pipeline_fingerprint: str | None


@dataclass(frozen=True, slots=True)
class RevisionRecord:
    revision_id: str
    source_id: str
    content_hash: str
    parser_fingerprint: str
    pipeline_fingerprint: str
    embedding_fingerprint: str
    extractor_fingerprint: str
    status: RevisionStatus


@dataclass(frozen=True, slots=True)
class NodeRecord:
    node_id: str
    revision_id: str
    ordinal: int
    locator: Mapping[str, JsonValue]
    text_hash: str
    metadata: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True)
class EntityRecord:
    entity_id: str
    canonical_name: str
    entity_type: str
    properties: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True)
class RelationRecord:
    relation_id: str
    subject_entity_id: str
    predicate: str
    object_entity_id: str
    confidence: float
    source_node_id: str
    revision_id: str


@dataclass(frozen=True, slots=True)
class GenerationRecord:
    generation_id: str
    directory: Path
    manifest_hash: str
    run_id: str


@dataclass(frozen=True, slots=True)
class IngestionRun:
    run_id: str
    status: str
    changed_count: int
    failed_count: int


@dataclass(frozen=True, slots=True)
class ChangeItem:
    kind: ChangeKind
    snapshot: SourceSnapshot | None
    stored_source: StoredSource | None


@dataclass(frozen=True, slots=True)
class ChangeSet:
    items: tuple[ChangeItem, ...]


@dataclass(frozen=True, slots=True)
class DocumentSegment:
    text: str
    locator: Mapping[str, JsonValue]
    metadata: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True)
class CanonicalDocument:
    source_id: str
    revision_id: str
    ref_doc_id: str
    media_type: str
    source_path: Path
    segments: tuple[DocumentSegment, ...]
    metadata: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True)
class MetadataFilter:
    key: str
    value: JsonValue


@dataclass(frozen=True, slots=True)
class QuerySpec:
    text: str
    filters: tuple[MetadataFilter, ...] = ()
    modes: frozenset[RetrievalMode] = frozenset(RetrievalMode)
    entity_hints: tuple[str, ...] = ()
    relation_constraints: tuple[str, ...] = ()
    top_k: int = 8
    graph_hops: int = 1
    explain: bool = False


@dataclass(frozen=True, slots=True)
class RetrievalCandidate:
    node_id: str
    source_id: str
    revision_id: str
    text: str
    locator: Mapping[str, JsonValue]
    scores: Mapping[RetrievalMode, float]
    matched_entities: tuple[str, ...] = ()
    matched_relations: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Citation:
    source_id: str
    revision_id: str
    node_id: str
    source_path: Path
    locator: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True)
class QueryResult:
    candidates: tuple[RetrievalCandidate, ...]
    citations: tuple[Citation, ...]
    explanation: Mapping[str, JsonValue] | None = None


@dataclass(frozen=True, slots=True)
class IngestionSummary:
    run_id: str
    added: int
    changed: int
    reprocessed: int
    deleted: int
    unchanged: int
    failed: int


@dataclass(frozen=True, slots=True)
class KnowledgeStatus:
    active_sources: int
    active_revisions: int
    active_generation_id: str | None
```

Define `JsonValue` recursively using `TypeAlias` and validate `QuerySpec.top_k >= 1` and `0 <= graph_hops <= 3` in `__post_init__`.

- [ ] **Step 5: Define narrow Protocol seams in `ports.py`**

```python
class VectorIndexPort(Protocol):
    def upsert_revision(self, nodes: Sequence[BaseNode], ref_doc_id: str) -> None: ...
    def delete_revision(self, ref_doc_id: str) -> None: ...
    def retrieve(self, query: str, node_ids: frozenset[str], top_k: int) -> tuple[RetrievalCandidate, ...]: ...
    def persist(self, directory: Path) -> None: ...


class PropertyGraphPort(Protocol):
    def upsert_revision(self, nodes: Sequence[BaseNode], ref_doc_id: str) -> None: ...
    def delete_revision(self, ref_doc_id: str) -> None: ...
    def retrieve(
        self,
        query: str,
        node_ids: frozenset[str],
        entity_hints: tuple[str, ...],
        relation_constraints: tuple[str, ...],
        hops: int,
        top_k: int,
    ) -> tuple[RetrievalCandidate, ...]: ...
    def persist(self, directory: Path) -> None: ...
```

Add equivalent focused ports for `CatalogRepository`, `KeywordRetriever`, and `GenerationStore`. Import LlamaIndex `BaseNode` only in `ports.py`; keep other domain files framework-independent.

- [ ] **Step 6: Run the complete Stage 1 gate**

Run:

```powershell
uv --directory backend run ruff format --check .
uv --directory backend run ruff check .
uv --directory backend run basedpyright
uv --directory backend run pytest -v
```

Expected: all existing and new tests pass with zero type errors.

- [ ] **Step 7: Commit domain contracts**

```bash
git add backend/src/cyber_xianren/knowledge backend/tests/knowledge/domain
git commit -m "feat: define knowledge domain contracts"
```

---

## Stage 2: SQLite catalog and index generations

### Task 3: Create the SQLAlchemy catalog and Alembic migration

**Files:**
- Create: `backend/alembic.ini`
- Create: `backend/migrations/env.py`
- Create: `backend/migrations/script.py.mako`
- Create: `backend/migrations/versions/20260817_01_create_knowledge_catalog.py`
- Create: `backend/src/cyber_xianren/knowledge/catalog/__init__.py`
- Create: `backend/src/cyber_xianren/knowledge/catalog/database.py`
- Create: `backend/src/cyber_xianren/knowledge/catalog/models.py`
- Create: `backend/src/cyber_xianren/knowledge/catalog/repository.py`
- Create: `backend/tests/knowledge/catalog/conftest.py`
- Create: `backend/tests/knowledge/catalog/test_migrations.py`
- Create: `backend/tests/knowledge/catalog/test_repository.py`

- [ ] **Step 1: Write the migration smoke test**

```python
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect


def test_catalog_migration_creates_required_tables(tmp_path: Path) -> None:
    database_path = tmp_path / "catalog.sqlite"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path.as_posix()}")

    command.upgrade(config, "head")

    table_names = set(inspect(create_catalog_engine(database_path)).get_table_names())
    assert table_names == {
        "alembic_version",
        "index_generation",
        "ingestion_run",
        "knowledge_entity",
        "knowledge_node",
        "knowledge_relation",
        "knowledge_revision",
        "knowledge_source",
    }
```

- [ ] **Step 2: Run the migration test and confirm it fails**

Run: `uv --directory backend run pytest tests/knowledge/catalog/test_migrations.py -v`

Expected: FAIL because Alembic configuration and catalog models do not exist.

- [ ] **Step 3: Implement SQLite engine/session lifecycle**

`database.py` must expose only:

```python
def create_catalog_engine(database_path: Path) -> Engine:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def configure_sqlite(
        dbapi_connection: DBAPIConnection,
        _connection_record: ConnectionPoolEntry,
    ) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)
```

Do not create a module-global engine or session.

- [ ] **Step 4: Implement typed ORM models**

Use `DeclarativeBase`, `Mapped`, and `mapped_column`. Model exactly the tables approved in the architecture:

- `KnowledgeSourceModel`: UUID string PK, unique canonical path, media data, state, current revision FK, timestamps.
- `KnowledgeRevisionModel`: revision PK, source FK, content/pipeline/parser/embedding/extractor fingerprints, state, counts, error JSON, activation timestamps.
- `KnowledgeNodeModel`: node PK, revision FK, ordinal, locator JSON, text hash, metadata JSON, active flag.
- `KnowledgeEntityModel`: entity PK, canonical name/type, properties JSON.
- `KnowledgeRelationModel`: relation PK, subject/object entity FKs, predicate, confidence, source node FK, revision FK.
- `IngestionRunModel`: run PK, state, counters, error JSON, start/end timestamps.
- `IndexGenerationModel`: generation PK, directory, manifest hash, creating run FK, active flag, timestamps.

Use string-backed enum columns so migrations and SQLite inspection remain readable. Add unique constraints for `(source_id, content_hash, pipeline_fingerprint)`, `(revision_id, ordinal)`, and one partial/checked active generation invariant enforced by repository transaction.

- [ ] **Step 5: Create the initial Alembic revision**

Run: `uv --directory backend run alembic revision --autogenerate -m "create knowledge catalog"`

Replace the generated revision ID with `20260817_01` and inspect both `upgrade()` and `downgrade()`; the migration must create/drop only the eight knowledge tables and their indexes.

- [ ] **Step 6: Implement repository transactions**

`CatalogRepository` must provide concrete methods matching the domain port:

```python
def get_source_by_path(self, canonical_path: Path) -> StoredSource | None: ...
def list_active_sources(self) -> tuple[StoredSource, ...]: ...
def register_source(self, snapshot: SourceSnapshot) -> StoredSource: ...
def begin_run(self, change_count: int) -> IngestionRun: ...
def stage_revision(self, revision: RevisionRecord) -> None: ...
def activate_revision(
    self,
    *,
    revision: RevisionRecord,
    nodes: Sequence[NodeRecord],
    entities: Sequence[EntityRecord],
    relations: Sequence[RelationRecord],
    generation: GenerationRecord,
) -> None: ...
def mark_source_deleted(self, source_id: str) -> None: ...
def mark_run_failed(self, run_id: str, error: Mapping[str, JsonValue]) -> None: ...
```

`activate_revision()` must supersede the previous active revision and switch the active generation in one `Session.begin()` transaction.

- [ ] **Step 7: Test rollback and active revision preservation**

Add a repository test that stages revision A, activates it, then raises an exception while activating revision B. Assert revision A and its generation remain active and revision B is not active.

- [ ] **Step 8: Run migration/repository verification**

Run:

```powershell
uv --directory backend run alembic upgrade head
uv --directory backend run alembic downgrade base
uv --directory backend run alembic upgrade head
uv --directory backend run pytest tests/knowledge/catalog -v
uv --directory backend run ruff check src/cyber_xianren/knowledge/catalog tests/knowledge/catalog migrations
uv --directory backend run basedpyright src/cyber_xianren/knowledge/catalog tests/knowledge/catalog
```

Expected: migrations round-trip and all repository tests pass.

- [ ] **Step 9: Commit the catalog**

```bash
git add backend/alembic.ini backend/migrations backend/src/cyber_xianren/knowledge/catalog backend/tests/knowledge/catalog
git commit -m "feat: add sqlite knowledge catalog"
```

### Task 4: Implement staged index-generation storage

**Files:**
- Create: `backend/src/cyber_xianren/knowledge/storage/__init__.py`
- Create: `backend/src/cyber_xianren/knowledge/storage/manifest.py`
- Create: `backend/src/cyber_xianren/knowledge/storage/generations.py`
- Create: `backend/tests/knowledge/storage/test_generations.py`

- [ ] **Step 1: Write failing atomic activation tests**

```python
def test_activate_switches_current_pointer_only_after_validation(tmp_path: Path) -> None:
    store = LocalGenerationStore(tmp_path)
    staged = store.create_staging("run-1")
    write_valid_index_files(staged)
    manifest = build_manifest("generation-1")

    activated = store.activate(staged, manifest)

    assert store.current_generation() == activated
    assert (activated / "manifest.json").is_file()
    assert not staged.exists()


def test_invalid_staging_never_replaces_current_generation(tmp_path: Path) -> None:
    store = LocalGenerationStore(tmp_path)
    current = create_active_generation(store, "generation-1")
    invalid = store.create_staging("run-2")

    with pytest.raises(InvalidGenerationError):
        store.activate(invalid, build_manifest("generation-2"))

    assert store.current_generation() == current
```

- [ ] **Step 2: Implement manifest schema**

Use a frozen Pydantic model or frozen dataclass with explicit JSON serialization:

```python
class GenerationManifest(BaseModel):
    model_config = ConfigDict(frozen=True)

    generation_id: str
    run_id: str
    created_at: datetime
    pipeline_fingerprint: str
    source_revision_ids: dict[str, str]
    node_count: int
    triplet_count: int
    required_files: tuple[str, ...] = (
        "docstore.json",
        "index_store.json",
        "graph_store.json",
        "default__vector_store.json",
        "property_graph_store.json",
    )
```

The manifest hash is SHA-256 over canonical JSON with sorted keys.

- [ ] **Step 3: Implement generation lifecycle**

`LocalGenerationStore` must:

1. create `staging/<run_id>-<uuid>/` under the configured knowledge data directory;
2. validate required files and manifest counts;
3. move the staged directory to `indexes/<generation_id>/` with `Path.replace()` on the same volume;
4. atomically replace a small `CURRENT` text file through `CURRENT.tmp`;
5. recover by reading `CURRENT`, validating that generation, and ignoring incomplete staging directories;
6. never delete older generations during activation.

- [ ] **Step 4: Run the Stage 2 gate**

Run:

```powershell
uv --directory backend run ruff format --check .
uv --directory backend run ruff check .
uv --directory backend run basedpyright
uv --directory backend run pytest -v
```

Expected: all checks pass; a temporary SQLite database and generation directory are created only under pytest temp directories.

- [ ] **Step 5: Commit generation storage**

```bash
git add backend/src/cyber_xianren/knowledge/storage backend/tests/knowledge/storage
git commit -m "feat: add atomic index generations"
```

---

## Stage 3: Incremental multi-format ingestion

### Task 5: Scan sources and classify incremental changes

**Files:**
- Create: `backend/src/cyber_xianren/knowledge/ingestion/__init__.py`
- Create: `backend/src/cyber_xianren/knowledge/ingestion/scanner.py`
- Create: `backend/src/cyber_xianren/knowledge/ingestion/classifier.py`
- Create: `backend/tests/knowledge/ingestion/test_scanner.py`
- Create: `backend/tests/knowledge/ingestion/test_classifier.py`

- [ ] **Step 1: Write failing scanner tests**

```python
def test_scanner_hashes_supported_files_and_skips_unknown_extensions(
    tmp_path: Path,
) -> None:
    (tmp_path / "note.txt").write_text("alpha", encoding="utf-8")
    (tmp_path / "ignored.bin").write_bytes(b"alpha")

    snapshots = SourceScanner().scan((tmp_path,))

    assert [item.path.name for item in snapshots] == ["note.txt"]
    assert snapshots[0].content_hash == hashlib.sha256(b"alpha").hexdigest()
```

- [ ] **Step 2: Implement deterministic scanning**

`SourceScanner` must recursively scan configured roots, resolve canonical absolute paths, reject paths outside the roots after resolution, sort results by normalized path, stream SHA-256 in 1 MiB blocks, and support only `.json`, `.pdf`, `.docx`, `.txt`, and `.md`.

Return immutable `SourceSnapshot` values containing path, extension, media type, size, mtime in nanoseconds, and content hash.

- [ ] **Step 3: Write the complete change matrix test**

```python
@pytest.mark.parametrize(
    ("stored_hash", "stored_pipeline", "present", "expected"),
    [
        (None, None, True, ChangeKind.ADDED),
        ("old", "pipeline-1", True, ChangeKind.CHANGED),
        ("same", "pipeline-0", True, ChangeKind.REPROCESS),
        ("same", "pipeline-1", True, ChangeKind.UNCHANGED),
        ("same", "pipeline-1", False, ChangeKind.DELETED),
    ],
)
def test_classifier_covers_every_change_kind(
    tmp_path: Path,
    stored_hash: str | None,
    stored_pipeline: str | None,
    present: bool,
    expected: ChangeKind,
) -> None:
    path = tmp_path / "doc.txt"
    if present:
        path.write_text("same", encoding="utf-8")

    stored = (
        StoredSource(
            source_id="source-1",
            canonical_path=path.resolve(),
            status=SourceStatus.ACTIVE,
            content_hash=stored_hash,
            current_revision_id="revision-1",
            current_pipeline_fingerprint=stored_pipeline,
        ),
    ) if stored_hash is not None else ()
    snapshots = (
        SourceSnapshot(
            canonical_path=path.resolve(),
            media_type="text/plain",
            extension=".txt",
            size_bytes=4,
            mtime_ns=1,
            content_hash="same",
        ),
    ) if present else ()

    changes = classify_changes(stored, snapshots, "pipeline-1")

    assert changes.items[0].kind is expected
```

Construct the test inputs with the real `StoredSource` and `SourceSnapshot` values defined in Task 2; do not use mocks.

- [ ] **Step 4: Implement pure change classification**

`classify_changes(stored_sources, snapshots, pipeline_fingerprint)` must be a pure function. It must never read files or open a database. Match by normalized canonical path and return one sorted `ChangeSet` containing added, changed, reprocess, deleted, and unchanged entries.

- [ ] **Step 5: Verify Stage 3 scanning**

Run: `uv --directory backend run pytest tests/knowledge/ingestion/test_scanner.py tests/knowledge/ingestion/test_classifier.py -v`

Expected: all change kinds pass, and the scanner test proves unsupported files are ignored.

- [ ] **Step 6: Commit scanner/classifier**

```bash
git add backend/src/cyber_xianren/knowledge/ingestion backend/tests/knowledge/ingestion/test_scanner.py backend/tests/knowledge/ingestion/test_classifier.py
git commit -m "feat: classify incremental knowledge changes"
```

### Task 6: Normalize JSON, PDF, DOCX, TXT, and Markdown

**Files:**
- Create: `backend/src/cyber_xianren/knowledge/ingestion/readers.py`
- Create: `backend/tests/knowledge/ingestion/test_readers.py`
- Create: `backend/tests/fixtures/knowledge/sample.json`
- Create: `backend/tests/fixtures/knowledge/sample.txt`
- Create: `backend/tests/fixtures/knowledge/sample.md`
- Create: `backend/tests/fixtures/knowledge/sample.pdf`
- Create: `backend/tests/fixtures/knowledge/sample.docx`
- Create: `backend/tests/fixtures/knowledge/build_fixtures.py`

- [ ] **Step 1: Add a reader contract test**

```python
@pytest.mark.parametrize(
    "filename",
    ["sample.json", "sample.pdf", "sample.docx", "sample.txt", "sample.md"],
)
def test_reader_returns_canonical_document_with_locator(
    filename: str,
    knowledge_fixture_dir: Path,
) -> None:
    document = ReaderRegistry.default().read(
        source_id="source-1",
        revision_id="revision-1",
        path=knowledge_fixture_dir / filename,
    )

    assert document.source_id == "source-1"
    assert document.ref_doc_id == "source-1"
    assert document.segments
    assert all(segment.text.strip() for segment in document.segments)
    assert all(segment.locator for segment in document.segments)
```

- [ ] **Step 2: Create deterministic fixtures**

Use stable content `Cyber Xianren knowledge fixture.` in every format. JSON must include nested objects and an array so the test can assert JSONPath-like locators. PDF must contain the sentence on page 1. DOCX must contain it in paragraph 1 and in one table cell.

Create `build_fixtures.py` with this one-shot builder and run it before the reader tests:

```python
from pathlib import Path
import json

from docx import Document as DocxDocument
from reportlab.pdfgen.canvas import Canvas


ROOT = Path(__file__).parent


def main() -> None:
    (ROOT / "sample.json").write_text(
        json.dumps(
            {"title": "fixture", "items": [{"name": "Cyber Xianren knowledge fixture."}]},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (ROOT / "sample.txt").write_text(
        "Cyber Xianren knowledge fixture.\n", encoding="utf-8"
    )
    (ROOT / "sample.md").write_text(
        "# Fixture\n\nCyber Xianren knowledge fixture.\n", encoding="utf-8"
    )
    canvas = Canvas(str(ROOT / "sample.pdf"))
    canvas.drawString(72, 720, "Cyber Xianren knowledge fixture.")
    canvas.save()
    docx = DocxDocument()
    docx.add_paragraph("Cyber Xianren knowledge fixture.")
    docx.add_table(rows=1, cols=1).cell(0, 0).text = "Cyber Xianren knowledge fixture."
    docx.save(ROOT / "sample.docx")


if __name__ == "__main__":
    main()
```

Run: `uv --directory backend run python tests/fixtures/knowledge/build_fixtures.py`, then commit the generated five fixture files. Do not generate fixtures during normal test collection.

- [ ] **Step 3: Implement the reader registry**

Use `PDFReader`, `DocxReader`, `FlatReader`, and `MarkdownReader` from `llama_index.readers.file`. Implement JSON normalization locally with `json.load()` so every scalar leaf becomes a segment with a stable locator such as `$.items[0].name`.

The registry interface is:

```python
class ReaderRegistry:
    @classmethod
    def default(cls) -> "ReaderRegistry": ...

    def read(
        self,
        *,
        source_id: str,
        revision_id: str,
        path: Path,
    ) -> CanonicalDocument: ...
```

PDF locators use `{"page": 1}`, DOCX locators use paragraph/table coordinates, text uses `{"line_start": 1}`, Markdown additionally includes heading context when available.

- [ ] **Step 4: Add an unsupported-format failure test**

Assert `ReaderRegistry.read()` raises `UnsupportedKnowledgeFormatError` containing only the extension and path, not file contents.

- [ ] **Step 5: Run reader tests**

Run: `uv --directory backend run pytest tests/knowledge/ingestion/test_readers.py -v`

Expected: five format cases pass and locator assertions are format-specific.

- [ ] **Step 6: Commit canonical readers**

```bash
git add backend/src/cyber_xianren/knowledge/ingestion/readers.py backend/tests/knowledge/ingestion/test_readers.py backend/tests/fixtures/knowledge
git commit -m "feat: normalize knowledge document formats"
```

### Task 7: Build deterministic nodes and semantic metadata pipeline

**Files:**
- Create: `backend/src/cyber_xianren/knowledge/ingestion/pipeline.py`
- Create: `backend/tests/knowledge/ingestion/test_pipeline.py`

- [ ] **Step 1: Write the failing lineage test**

```python
def test_pipeline_preserves_source_revision_and_locator() -> None:
    document = canonical_document_with_two_segments()
    pipeline = KnowledgeIngestionPipeline(
        chunk_size=64,
        chunk_overlap=8,
        embed_model=MockEmbedding(embed_dim=8),
        metadata_extractors=(),
    )

    nodes = pipeline.run(document)

    assert nodes
    assert all(node.ref_doc_id == document.source_id for node in nodes)
    assert all(node.metadata["source_id"] == document.source_id for node in nodes)
    assert all(node.metadata["revision_id"] == document.revision_id for node in nodes)
    assert all("locator" in node.metadata for node in nodes)
    assert len({node.node_id for node in nodes}) == len(nodes)
```

- [ ] **Step 2: Implement node construction**

For each `DocumentSegment`, construct a LlamaIndex `Document` whose `id_` is the source ID and whose metadata contains source/revision/locator. Run `SentenceSplitter(chunk_size, chunk_overlap)` per segment, then replace each generated node ID using `build_node_id()` and set the `NodeRelationship.SOURCE` relationship to `RelatedNodeInfo(node_id=source_id)`.

- [ ] **Step 3: Add configurable metadata transformations**

`KnowledgeIngestionPipeline` accepts `Sequence[TransformComponent]` rather than constructing LLM extractors internally. The provider factory in Task 8 supplies `TitleExtractor`, `SummaryExtractor`, `QuestionsAnsweredExtractor`, and `KeywordExtractor` when an LLM is configured. This keeps deterministic unit tests free of network/model dependencies.

Always add file/document metadata before semantic extractors. Embedding is the final transformation.

- [ ] **Step 4: Prove stable reruns and fingerprint invalidation**

Add tests asserting:

- identical document and pipeline config produce identical node IDs;
- changing chunk size changes the pipeline fingerprint and revision ID;
- changing only mtime does not change revision/node IDs when content hash is unchanged.

- [ ] **Step 5: Run the Stage 3 gate**

Run:

```powershell
uv --directory backend run ruff format --check .
uv --directory backend run ruff check .
uv --directory backend run basedpyright
uv --directory backend run pytest -v
```

Expected: all tests pass without network requests or model downloads.

- [ ] **Step 6: Commit ingestion pipeline**

```bash
git add backend/src/cyber_xianren/knowledge/ingestion/pipeline.py backend/tests/knowledge/ingestion/test_pipeline.py
git commit -m "feat: build lineage aware ingestion nodes"
```

---

## Stage 4: LlamaIndex vector and property-graph indexes

### Task 8: Construct OpenAI-compatible relay providers behind one factory

**Files:**
- Create: `backend/src/cyber_xianren/knowledge/indexes/__init__.py`
- Create: `backend/src/cyber_xianren/knowledge/indexes/providers.py`
- Create: `backend/tests/knowledge/indexes/test_providers.py`

- [ ] **Step 1: Write provider configuration tests**

```python
def test_missing_provider_configuration_raises_clear_error() -> None:
    settings = Settings(
        _env_file=None,
        knowledge_embedding_model=None,
        knowledge_llm_model=None,
        knowledge_embedding_api_base=None,
        knowledge_llm_api_base=None,
        knowledge_embedding_api_key=None,
        knowledge_llm_api_key=None,
    )

    with pytest.raises(KnowledgeProviderConfigurationError):
        build_knowledge_providers(settings)


def test_test_provider_bundle_is_deterministic() -> None:
    providers = build_test_providers()
    assert isinstance(providers.embed_model, MockEmbedding)
    assert isinstance(providers.llm, MockLLM)


def test_relay_provider_bundle_uses_separate_endpoints_and_keys() -> None:
    settings = Settings(
        _env_file=None,
        knowledge_embedding_model="relay-embedding-model",
        knowledge_llm_model="relay-chat-model",
        knowledge_embedding_api_base="https://embed.example.com/v1",
        knowledge_llm_api_base="https://chat.example.com/v1",
        knowledge_embedding_api_key="embed-secret",
        knowledge_llm_api_key="chat-secret",
        knowledge_embedding_dimensions=1536,
    )

    providers = build_knowledge_providers(settings)

    assert isinstance(providers.embed_model, OpenAIEmbedding)
    assert providers.embed_model.api_base == "https://embed.example.com/v1"
    assert providers.embed_model.model_name == "relay-embedding-model"
    assert isinstance(providers.llm, OpenAI)
    assert providers.llm.api_base == "https://chat.example.com/v1"
    assert providers.llm.model == "relay-chat-model"
```

- [ ] **Step 2: Implement production and test bundles**

```python
from dataclasses import dataclass

from llama_index.core.embeddings import BaseEmbedding, MockEmbedding
from llama_index.core.llms import LLM, MockLLM
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.llms.openai import OpenAI

from cyber_xianren.core.config import Settings


class KnowledgeProviderConfigurationError(ValueError):
    """Required OpenAI-compatible relay settings are missing."""


@dataclass(frozen=True, slots=True)
class KnowledgeProviders:
    embed_model: BaseEmbedding
    llm: LLM


def build_knowledge_providers(settings: Settings) -> KnowledgeProviders:
    embedding_key = settings.knowledge_embedding_api_key
    llm_key = settings.knowledge_llm_api_key
    if (
        settings.knowledge_embedding_model is None
        or settings.knowledge_embedding_api_base is None
        or embedding_key is None
    ):
        raise KnowledgeProviderConfigurationError(
            "embedding relay model, API base, and key are required"
        )
    if (
        settings.knowledge_llm_model is None
        or settings.knowledge_llm_api_base is None
        or llm_key is None
    ):
        raise KnowledgeProviderConfigurationError(
            "LLM relay model, API base, and key are required"
        )
    return KnowledgeProviders(
        embed_model=OpenAIEmbedding(
            model_name=settings.knowledge_embedding_model,
            api_base=settings.knowledge_embedding_api_base,
            api_key=embedding_key.get_secret_value(),
            dimensions=settings.knowledge_embedding_dimensions,
            timeout=settings.knowledge_openai_timeout_seconds,
            max_retries=settings.knowledge_openai_max_retries,
        ),
        llm=OpenAI(
            model=settings.knowledge_llm_model,
            api_base=settings.knowledge_llm_api_base,
            api_key=llm_key.get_secret_value(),
            timeout=settings.knowledge_openai_timeout_seconds,
            max_retries=settings.knowledge_openai_max_retries,
            temperature=0.0,
        ),
    )


def build_test_providers() -> KnowledgeProviders:
    return KnowledgeProviders(
        embed_model=MockEmbedding(embed_dim=8),
        llm=MockLLM(max_tokens=64),
    )
```

Do not mutate the global `llama_index.core.Settings`; pass providers explicitly to indexes, extractors, and query engines.

- [ ] **Step 3: Configure semantic and graph extractors**

Expose factories returning:

- metadata transformations: `TitleExtractor`, `SummaryExtractor`, `QuestionsAnsweredExtractor`, `KeywordExtractor` using the injected LLM;
- graph transformations: `ImplicitPathExtractor` and `SimpleLLMPathExtractor(max_paths_per_chunk=settings.knowledge_graph_max_paths_per_chunk)`.

Provider fingerprints include API base, model name, embedding dimensions, extractor version, and prompt version. They must never include `SecretStr` values. Add a test proving two different API keys produce the same fingerprint while changing an API base or model changes it.

- [ ] **Step 4: Run provider tests without downloading models**

Run: `uv --directory backend run pytest tests/knowledge/indexes/test_providers.py -v`

Expected: constructor tests make no HTTP calls, secret values never appear in assertion output, and deterministic tests use only LlamaIndex mock providers.

- [ ] **Step 5: Commit provider construction**

```bash
git add backend/src/cyber_xianren/knowledge/indexes backend/tests/knowledge/indexes/test_providers.py
git commit -m "feat: add openai compatible knowledge providers"
```

### Task 9: Implement the vector and BM25 adapters

**Files:**
- Create: `backend/src/cyber_xianren/knowledge/indexes/vector.py`
- Create: `backend/src/cyber_xianren/knowledge/query/keyword.py`
- Create: `backend/tests/knowledge/indexes/test_vector.py`
- Create: `backend/tests/knowledge/query/test_keyword.py`

- [ ] **Step 1: Write vector persistence and deletion tests**

```python
def test_vector_index_persists_reloads_and_deletes_ref_doc(tmp_path: Path) -> None:
    adapter = LocalVectorIndex.create(MockEmbedding(embed_dim=8))
    nodes = nodes_for_source("source-1")
    adapter.upsert_revision(nodes, "source-1")
    adapter.persist(tmp_path)

    reloaded = LocalVectorIndex.load(tmp_path, MockEmbedding(embed_dim=8))
    assert reloaded.retrieve("fixture", frozenset(), 5)

    reloaded.delete_revision("source-1")
    assert reloaded.retrieve("fixture", frozenset(), 5) == ()
```

- [ ] **Step 2: Implement `LocalVectorIndex`**

Use `VectorStoreIndex`, `StorageContext`, `SimpleVectorStore`, and `load_index_from_storage`. New indexes are created with `VectorStoreIndex(nodes=[], embed_model=embed_model)`. Insert with `insert_nodes()`, delete with `delete_ref_doc(ref_doc_id, delete_from_docstore=True)`, retrieve through `as_retriever(similarity_top_k=top_k)`.

Map every `NodeWithScore` into `RetrievalCandidate`; preserve the vector score under `RetrievalMode.VECTOR` and reject inactive node IDs when the caller supplies an allow-list.

- [ ] **Step 3: Implement persisted BM25 retrieval**

Build `BM25Retriever.from_defaults(nodes=active_nodes, similarity_top_k=top_k)`. The adapter is reconstructed from the active generation docstore on load; do not create another authoritative copy of node text.

Map BM25 results to `RetrievalCandidate` with `RetrievalMode.KEYWORD`.

- [ ] **Step 4: Run adapter tests**

Run: `uv --directory backend run pytest tests/knowledge/indexes/test_vector.py tests/knowledge/query/test_keyword.py -v`

Expected: persistence, reload, allow-list filtering, BM25 ranking, and ref-doc deletion pass.

- [ ] **Step 5: Commit vector/keyword retrieval**

```bash
git add backend/src/cyber_xianren/knowledge/indexes/vector.py backend/src/cyber_xianren/knowledge/query/keyword.py backend/tests/knowledge/indexes/test_vector.py backend/tests/knowledge/query/test_keyword.py
git commit -m "feat: add local vector and keyword retrieval"
```

### Task 10: Implement the property graph and ingestion orchestrator

**Files:**
- Create: `backend/src/cyber_xianren/knowledge/indexes/property_graph.py`
- Create: `backend/src/cyber_xianren/knowledge/ingestion/orchestrator.py`
- Create: `backend/tests/knowledge/indexes/test_property_graph.py`
- Create: `backend/tests/knowledge/ingestion/test_orchestrator.py`

- [ ] **Step 1: Write graph lineage tests**

Use a deterministic test graph extractor that attaches one `EntityNode` and one `Relation` to each fixture node. Assert the persisted/reloaded graph result contains `source_id`, `revision_id`, `node_id`, entity name, relation predicate, and graph score.

- [ ] **Step 2: Implement `LocalPropertyGraphIndex`**

Create with `PropertyGraphIndex(nodes=[], kg_extractors=graph_extractors, embed_model=embed_model, llm=llm, embed_kg_nodes=True)`. Insert through `insert_nodes()`, delete through `delete_ref_doc(ref_doc_id, delete_from_docstore=True)`, and persist through its `StorageContext` into the same generation directory as the vector index.

Load from `StorageContext.from_defaults(persist_dir=staging_directory)` and `load_index_from_storage()`. If deletion leaves source-tagged entities or relations in `SimplePropertyGraphStore`, validate lineage after deletion and rebuild the staged graph from active nodes before activation.

- [ ] **Step 3: Write the orchestrator success/failure tests**

Success scenario:

1. source is classified as added;
2. reader returns a canonical document;
3. pipeline creates nodes;
4. vector and graph adapters receive the same node IDs;
5. staging generation validates;
6. repository activates revision and generation.

Failure scenario: graph adapter raises after vector insertion. Assert catalog active revision/generation remain unchanged and staging is left recoverable or removed.

- [ ] **Step 4: Implement one-run orchestration**

`KnowledgeIngestionOrchestrator.ingest()` must perform exactly the eight update steps documented in `docs/architecture/knowledge-base.md` section 6.2. It accepts all ports in its constructor; it must not construct sessions, providers, readers, or indexes internally.

Changed/reprocess sources delete the old ref doc in both indexes before inserting new nodes. Deleted sources delete both indexes and mark the catalog source deleted. Unchanged sources never invoke readers or model providers.

- [ ] **Step 5: Run the Stage 4 gate**

Run:

```powershell
uv --directory backend run ruff format --check .
uv --directory backend run ruff check .
uv --directory backend run basedpyright
uv --directory backend run pytest -v
```

Expected: all tests pass offline with fake graph extraction and `MockEmbedding`/`MockLLM`.

- [ ] **Step 6: Commit graph indexing and orchestration**

```bash
git add backend/src/cyber_xianren/knowledge/indexes/property_graph.py backend/src/cyber_xianren/knowledge/ingestion/orchestrator.py backend/tests/knowledge/indexes/test_property_graph.py backend/tests/knowledge/ingestion/test_orchestrator.py
git commit -m "feat: orchestrate local knowledge indexes"
```

---

## Stage 5: Joint retrieval and citations

### Task 11: Implement metadata filtering and reciprocal-rank fusion

**Files:**
- Create: `backend/src/cyber_xianren/knowledge/query/__init__.py`
- Create: `backend/src/cyber_xianren/knowledge/query/fusion.py`
- Create: `backend/tests/knowledge/query/test_fusion.py`
- Modify: `backend/src/cyber_xianren/knowledge/catalog/repository.py`
- Modify: `backend/tests/knowledge/catalog/test_repository.py`

- [ ] **Step 1: Add catalog metadata-filter tests**

Test exact-match filters for media type, extension, source status, source ID, revision ID, and JSON metadata keys. Repository results must be a `frozenset[node_id]` allow-list and must never include inactive nodes or superseded revisions.

- [ ] **Step 2: Write fusion tests with overlapping candidate lists**

```python
def test_rrf_deduplicates_nodes_and_preserves_channel_scores() -> None:
    vector = candidates("node-a", "node-b", mode=RetrievalMode.VECTOR)
    keyword = candidates("node-b", "node-c", mode=RetrievalMode.KEYWORD)
    graph = candidates("node-b", mode=RetrievalMode.GRAPH)

    fused = reciprocal_rank_fusion((vector, keyword, graph), top_k=3, k=60)

    assert fused[0].node_id == "node-b"
    assert set(fused[0].scores) == {
        RetrievalMode.VECTOR,
        RetrievalMode.KEYWORD,
        RetrievalMode.GRAPH,
    }
    assert [item.node_id for item in fused] == ["node-b", "node-a", "node-c"]
```

- [ ] **Step 3: Implement deterministic fusion**

Use RRF score `sum(1 / (k + rank))` per candidate channel. Deduplicate by `node_id`, merge entities/relations without duplicates, retain individual channel scores, and break ties by `node_id` for stable tests.

- [ ] **Step 4: Run metadata and fusion tests**

Run: `uv --directory backend run pytest tests/knowledge/catalog/test_repository.py tests/knowledge/query/test_fusion.py -v`

Expected: hard filtering and deterministic ranking pass.

- [ ] **Step 5: Commit metadata filtering and fusion**

```bash
git add backend/src/cyber_xianren/knowledge/catalog/repository.py backend/src/cyber_xianren/knowledge/query/fusion.py backend/tests/knowledge/catalog/test_repository.py backend/tests/knowledge/query/test_fusion.py
git commit -m "feat: fuse knowledge retrieval candidates"
```

### Task 12: Build the query planner, context, and deep service interface

**Files:**
- Create: `backend/src/cyber_xianren/knowledge/query/planner.py`
- Create: `backend/src/cyber_xianren/knowledge/query/context.py`
- Create: `backend/src/cyber_xianren/knowledge/service.py`
- Create: `backend/tests/knowledge/query/test_planner.py`
- Create: `backend/tests/knowledge/test_service.py`

- [ ] **Step 1: Write planner interaction tests**

Use fake ports and assert:

- metadata filters execute before retrievers;
- only requested retrieval modes are invoked;
- every retriever receives the SQLite allow-list;
- graph receives vector/keyword seed hints when available;
- RRF top-k is enforced after fusion, not independently per channel;
- `explain=False` omits internal ranking trace while citations remain.

- [ ] **Step 2: Implement `JointQueryPlanner.query()`**

Flow:

1. validate the `QuerySpec`;
2. resolve allowed node IDs from the catalog;
3. run selected vector, keyword, and graph retrievers;
4. fuse candidates;
5. enrich source path/current revision from catalog;
6. build citations and an optional explanation trace.

Return a frozen `QueryResult` containing ranked candidates, citations, and optional explanation. The planner returns retrieval context only; answer generation is deliberately outside this foundation plan.

- [ ] **Step 3: Implement `KnowledgeBaseService`**

Expose only these application methods:

```python
class KnowledgeBaseService:
    def ingest(self) -> IngestionSummary: ...
    def query(self, spec: QuerySpec) -> QueryResult: ...
    def status(self) -> KnowledgeStatus: ...
```

Hide repositories, SQLAlchemy sessions, LlamaIndex classes, generation paths, and provider construction from API callers.

- [ ] **Step 4: Run the Stage 5 gate**

Run:

```powershell
uv --directory backend run ruff format --check .
uv --directory backend run ruff check .
uv --directory backend run basedpyright
uv --directory backend run pytest -v
```

Expected: query/service tests pass with fake ports and all prior tests remain green.

- [ ] **Step 5: Commit the joint query interface**

```bash
git add backend/src/cyber_xianren/knowledge/query backend/src/cyber_xianren/knowledge/service.py backend/tests/knowledge/query backend/tests/knowledge/test_service.py
git commit -m "feat: add joint knowledge retrieval"
```

---

## Stage 6: FastAPI surface, recovery, and real QA

### Task 13: Wire application lifespan and HTTP routes

**Files:**
- Create: `backend/src/cyber_xianren/api/routes/knowledge.py`
- Modify: `backend/src/cyber_xianren/api/router.py`
- Modify: `backend/src/cyber_xianren/main.py`
- Create: `backend/tests/api/test_knowledge_routes.py`

- [ ] **Step 1: Write failing route contract tests**

Test:

- `GET /api/v1/knowledge/status` returns catalog counts and active generation;
- `POST /api/v1/knowledge/ingest` returns run ID and added/changed/deleted/failed counts;
- `POST /api/v1/knowledge/query` accepts text, filters, modes, top-k, graph hops, and explain;
- provider configuration failure returns HTTP 503 with stable code `knowledge_provider_not_configured`;
- invalid filters return HTTP 422;
- API responses never expose generation filesystem paths or ORM objects.

- [ ] **Step 2: Add one app dependency container**

Use a FastAPI lifespan context manager to create the engine/session factory, run or verify Alembic migrations, recover the active generation, construct providers/indexes, and store one `KnowledgeBaseService` on `app.state`.

`create_app()` must accept an optional `knowledge_service_factory` for tests rather than monkeypatching globals.

- [ ] **Step 3: Implement HTTP schemas and routes**

Define frozen Pydantic request/response models inside `knowledge.py`. Convert them to/from domain values at the route seam. Routes call only `KnowledgeBaseService`.

- [ ] **Step 4: Run API tests**

Run: `uv --directory backend run pytest tests/api/test_knowledge_routes.py tests/test_app.py -v`

Expected: existing health endpoint remains unchanged and knowledge routes satisfy the contracts.

- [ ] **Step 5: Commit the HTTP surface**

```bash
git add backend/src/cyber_xianren/api backend/src/cyber_xianren/main.py backend/tests/api backend/tests/test_app.py
git commit -m "feat: expose knowledge base API"
```

### Task 14: Add crash recovery and drive the real multi-format surface

**Files:**
- Modify: `backend/src/cyber_xianren/knowledge/storage/generations.py`
- Modify: `backend/src/cyber_xianren/knowledge/ingestion/orchestrator.py`
- Create: `backend/tests/knowledge/test_recovery.py`
- Create: `backend/tests/knowledge/test_end_to_end.py`
- Modify: `README.MD`

- [ ] **Step 1: Add recovery tests**

Cover:

- invalid `CURRENT` pointer falls back to the newest valid generation;
- incomplete staging directories are ignored and retained for diagnosis;
- active catalog generation missing on disk raises a readiness failure;
- interrupted changed-document ingestion leaves the old revision queryable;
- deleted source disappears from all four retrieval channels after successful activation.

- [ ] **Step 2: Add a true end-to-end test**

Copy JSON/PDF/DOCX/TXT fixtures into a temporary source directory, create temporary SQLite/index directories, build the real service with deterministic test providers, call `service.ingest()`, then call a joint query with all modes.

Assert:

- four sources become active;
- every format returns at least one citation with its locator type;
- graph candidates include source lineage;
- a second unchanged ingestion performs zero reader/pipeline/index writes;
- modifying TXT creates one changed revision only;
- deleting JSON removes it while the other three remain queryable.

- [ ] **Step 3: Document OpenAI-compatible relay setup and commands**

Add to `README.MD`:

```powershell
# Example only. Use the model IDs and credentials issued by the relay.
$env:CYBER_XIANREN_KNOWLEDGE_EMBEDDING_API_BASE="https://relay.example.com/v1"
$env:CYBER_XIANREN_KNOWLEDGE_EMBEDDING_API_KEY="replace-me"
$env:CYBER_XIANREN_KNOWLEDGE_EMBEDDING_MODEL="relay-embedding-model"
$env:CYBER_XIANREN_KNOWLEDGE_LLM_API_BASE="https://relay.example.com/v1"
$env:CYBER_XIANREN_KNOWLEDGE_LLM_API_KEY="replace-me"
$env:CYBER_XIANREN_KNOWLEDGE_LLM_MODEL="relay-chat-model"

uv --directory backend run alembic upgrade head
uv --directory backend run python -m cyber_xianren
```

Document the three knowledge endpoints, local data directories, rebuild/recovery behavior, separate LLM/embedding relay settings, and the requirement that each relay implements the corresponding OpenAI-compatible endpoint.

- [ ] **Step 4: Run all automated gates once**

Run:

```powershell
uv --directory backend lock --check
uv --directory backend run ruff format --check .
uv --directory backend run ruff check .
uv --directory backend run basedpyright
uv --directory backend run pytest -v
```

Expected: all commands exit 0; the end-to-end test proves all four formats and incremental cases.

- [ ] **Step 5: Perform manual QA through the HTTP surface**

With valid relay credentials and both configured model IDs available:

1. copy one real JSON, PDF, DOCX, and TXT file into the configured source directory;
2. start `uv --directory backend run python -m cyber_xianren`;
3. call `POST /api/v1/knowledge/ingest` and observe four successful sources;
4. call `POST /api/v1/knowledge/query` with all retrieval modes and `explain=true`;
5. verify citations open the correct file and locator;
6. edit one file, ingest again, and verify exactly one changed source;
7. delete one file, ingest again, and verify it is absent from vector, keyword, graph, and metadata results;
8. restart the service and verify the same active generation loads without re-indexing.

Record the commands and redacted responses in the implementation handoff. Redact API keys, authorization headers, relay account identifiers, and private endpoint query parameters. Do not claim completion if the real relay provider path was not exercised.

- [ ] **Step 6: Inspect final Git state and commit**

Run: `git status --short && git diff --check`

Expected: only planned knowledge-base code, tests, migration, lockfile, config, and docs are changed; no SQLite/index/model files are tracked.

```bash
git add README.MD backend
git commit -m "feat: complete local knowledge base foundation"
```

---

## Final acceptance checklist

- [ ] LlamaIndex and integration packages are locked at compatible current stable versions.
- [ ] SQLite is authoritative for source/revision/run/generation state and is migrated with Alembic.
- [ ] JSON, PDF, DOCX, TXT, and Markdown normalize to one canonical contract with locators.
- [ ] Unchanged files skip reader, metadata extraction, embedding, vector, and graph writes.
- [ ] Changed, reprocessed, and deleted sources update both vector and graph indexes consistently.
- [ ] Every node/entity/relation can be traced to source, revision, node, and locator.
- [ ] Metadata filtering is a hard constraint before vector/BM25/graph retrieval.
- [ ] Joint retrieval uses deterministic fusion and returns citations plus optional explanation.
- [ ] A failed staging run never replaces the active revision or generation.
- [ ] FastAPI routes expose only application contracts, not ORM or LlamaIndex implementation details.
- [ ] Ruff, basedpyright, pytest, migration round-trip, automated E2E, and real HTTP QA all pass.
