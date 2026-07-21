# Public Contracts v1

Version: `1.0.0`

The public interfaces in `backend/src/cyber_xianren/contracts` are frozen for
the first MVP implementation. Specialist modules may implement these Protocols
but must request changes before modifying their signatures or shared models.

## Concrete adapter placement

- SQLite task, event, migration, and repository implementations belong in
  `backend/src/cyber_xianren/infrastructure/sqlite`.
- The SQLite-backed LangGraph `CheckpointFactory` implementation belongs in
  `backend/src/cyber_xianren/infrastructure/sqlite`.
- Source-document and generated-artifact implementations belong in
  `backend/src/cyber_xianren/infrastructure/filesystem`.
- Do not create a parallel `cyber_xianren/persistence` package in v1.

## Frozen dependency versions

- `aiosqlite==0.22.1`
- `alembic==1.18.5`
- `langgraph==1.2.9`
- `langgraph-checkpoint-sqlite==3.1.0`
- `sqlalchemy==2.0.51`
- `typing-extensions==4.16.0`

The exact transitive environment is recorded in `backend/uv.lock`.

## Persistence semantics

- SQLite is authoritative for task status, cancellation requests, leases, and
  replayable Agent events.
- Task claims and state transitions are atomic compare-and-set operations.
- Lease and retry units use `datetime` and `timedelta`; adapters must not store
  ambiguous unitless durations at their public boundary.
- Event sequence numbers increase monotonically per task and `list_after`
  returns events strictly after the supplied cursor.
- Filesystem writes must publish atomically so a failed replacement preserves
  the previously readable document or artifact.
