from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import anyio
import pytest

from cyber_xianren.contracts import (
    AgentEvent,
    AgentEventPayload,
    AgentRunId,
    AppError,
    ArtifactId,
    ContentDelta,
    DocumentId,
    ErrorCode,
    EventCursor,
    EventId,
    EventSequence,
    Evidence,
    EvidenceObserved,
    RetryPolicy,
    RunCancelled,
    RunCompleted,
    RunFailed,
    RunPaused,
    RunStarted,
    StepStarted,
    TaskCreateRequest,
    TaskId,
    TaskKind,
)
from cyber_xianren.infrastructure.sqlite import (
    SqliteEventRepository,
    SqliteTaskRepository,
    create_sqlite_engine,
    migrate_app_database,
)

if TYPE_CHECKING:
    from pathlib import Path

NOW = datetime(2026, 7, 21, 9, 0, tzinfo=UTC)
TASK_ID = TaskId("task-events")
RUN_ID = AgentRunId("run-events")


def event(sequence: int, payload: AgentEventPayload) -> AgentEvent:
    return AgentEvent(
        event_id=EventId(f"event-{sequence}"),
        task_id=TASK_ID,
        run_id=RUN_ID,
        sequence=EventSequence(sequence),
        created_at=NOW + timedelta(seconds=sequence),
        payload=payload,
    )


def test_event_payloads_round_trip_and_cursor_reads_strictly_after(
    tmp_path: Path,
) -> None:
    # Given: a durable task and every frozen Agent event payload variant.
    database_path = tmp_path / "app.db"
    migrate_app_database(database_path)
    events = (
        event(1, RunStarted()),
        event(2, StepStarted(step_name="retrieve")),
        event(3, ContentDelta(text="hello")),
        event(
            4,
            EvidenceObserved(
                Evidence(
                    document_id=DocumentId("document-1"),
                    chunk_id="chunk-1",
                    title="Title",
                    source_uri="local://document-1",
                    text="Evidence text",
                    score=0.75,
                )
            ),
        ),
        event(5, RunPaused(reason="approval")),
        event(6, RunCompleted(artifact_id=ArtifactId("artifact-1"))),
        event(
            7,
            RunFailed(
                code=ErrorCode.INTERNAL_FAILURE,
                message="failed",
                retryable=True,
            ),
        ),
        event(8, RunCancelled(reason="requested")),
    )

    async def scenario() -> tuple[AgentEvent, ...]:
        engine = create_sqlite_engine(database_path)
        task_repository = SqliteTaskRepository(engine)
        event_repository = SqliteEventRepository(engine)
        _ = await task_repository.create(
            TaskCreateRequest(
                task_id=TASK_ID,
                kind=TaskKind.RUN_AGENT,
                input_json="{}",
                retry_policy=RetryPolicy(
                    3,
                    timedelta(seconds=1),
                    timedelta(seconds=30),
                ),
                created_at=NOW,
            )
        )
        for item in events:
            _ = await event_repository.append(item)

        # When: replay starts strictly after sequence three with a bounded limit.
        replayed = await event_repository.list_after(
            EventCursor(TASK_ID, EventSequence(3), 3)
        )
        all_events = await event_repository.list_after(
            EventCursor(TASK_ID, EventSequence(0), 20)
        )
        await engine.dispose()
        assert replayed == events[3:6]
        return all_events

    # Then: sequence order and every typed payload survive persistence unchanged.
    assert anyio.run(scenario) == events


def test_append_rejects_sequence_gaps_and_duplicates(tmp_path: Path) -> None:
    # Given: a durable task with an empty event stream.
    database_path = tmp_path / "app.db"
    migrate_app_database(database_path)

    async def scenario() -> tuple[ErrorCode, ErrorCode]:
        engine = create_sqlite_engine(database_path)
        task_repository = SqliteTaskRepository(engine)
        event_repository = SqliteEventRepository(engine)
        _ = await task_repository.create(
            TaskCreateRequest(
                task_id=TASK_ID,
                kind=TaskKind.RUN_AGENT,
                input_json="{}",
                retry_policy=RetryPolicy(
                    3,
                    timedelta(seconds=1),
                    timedelta(seconds=30),
                ),
                created_at=NOW,
            )
        )

        # When: callers attempt a gap and then reuse an existing sequence.
        with pytest.raises(AppError) as gap_error:
            _ = await event_repository.append(event(2, RunStarted()))
        _ = await event_repository.append(event(1, RunStarted()))
        duplicate = AgentEvent(
            event_id=EventId("event-duplicate"),
            task_id=TASK_ID,
            run_id=RUN_ID,
            sequence=EventSequence(1),
            created_at=NOW + timedelta(seconds=2),
            payload=ContentDelta(text="duplicate"),
        )
        with pytest.raises(AppError) as duplicate_error:
            _ = await event_repository.append(duplicate)
        await engine.dispose()
        return gap_error.value.code, duplicate_error.value.code

    # Then: both writes fail with the stable conflict code.
    assert anyio.run(scenario) == (ErrorCode.CONFLICT, ErrorCode.CONFLICT)
