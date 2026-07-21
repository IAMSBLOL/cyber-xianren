from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import anyio
import pytest

from cyber_xianren.contracts import (
    AppError,
    ErrorCode,
    RecoverableTaskQuery,
    RetryPolicy,
    TaskClaimRequest,
    TaskCreateRequest,
    TaskFailure,
    TaskId,
    TaskKind,
    TaskLeaseRenewal,
    TaskRecord,
    TaskStatus,
    TaskTransition,
    WorkerId,
)
from cyber_xianren.infrastructure.sqlite import (
    SqliteTaskRepository,
    create_sqlite_engine,
    migrate_app_database,
)

if TYPE_CHECKING:
    from pathlib import Path

NOW = datetime(2026, 7, 21, 8, 30, tzinfo=UTC)
RETRY_POLICY = RetryPolicy(
    max_attempts=3,
    initial_backoff=timedelta(seconds=1),
    maximum_backoff=timedelta(seconds=30),
)


def create_request(task_id: str) -> TaskCreateRequest:
    return TaskCreateRequest(
        task_id=TaskId(task_id),
        kind=TaskKind.RUN_AGENT,
        input_json='{"prompt":"hello"}',
        retry_policy=RETRY_POLICY,
        created_at=NOW,
    )


def test_unfinished_task_survives_repository_restart(tmp_path: Path) -> None:
    # Given: a pending task committed through one repository instance.
    database_path = tmp_path / "app.db"
    migrate_app_database(database_path)

    async def scenario() -> TaskRecord | None:
        first_engine = create_sqlite_engine(database_path)
        first_repository = SqliteTaskRepository(first_engine)
        created = await first_repository.create(create_request("task-restart"))
        assert created.status is TaskStatus.PENDING
        await first_engine.dispose()

        # When: the process-facing repository and engine are recreated.
        second_engine = create_sqlite_engine(database_path)
        second_repository = SqliteTaskRepository(second_engine)
        recovered = await second_repository.get(TaskId("task-restart"))
        await second_engine.dispose()
        return recovered

    # Then: durable unfinished state remains queryable after restart.
    record = anyio.run(scenario)
    assert record is not None
    assert record.task_id == TaskId("task-restart")
    assert record.attempt == 0


def test_only_one_worker_claims_the_same_task(tmp_path: Path) -> None:
    # Given: one runnable task and two workers claiming concurrently.
    database_path = tmp_path / "app.db"
    migrate_app_database(database_path)

    async def scenario() -> list[TaskRecord | None]:
        engine = create_sqlite_engine(database_path)
        repository = SqliteTaskRepository(engine)
        _ = await repository.create(create_request("task-race"))
        claims: list[TaskRecord | None] = []

        async def claim(worker_id: str) -> None:
            result = await repository.claim_next(
                TaskClaimRequest(
                    worker_id=WorkerId(worker_id),
                    lease_duration=timedelta(seconds=30),
                    claimed_at=NOW,
                )
            )
            claims.append(result)

        # When: both claims race against the same durable row.
        async with anyio.create_task_group() as task_group:
            _ = task_group.start_soon(claim, "worker-1")
            _ = task_group.start_soon(claim, "worker-2")
        await engine.dispose()
        return claims

    # Then: exactly one worker owns a running lease.
    claims = anyio.run(scenario)
    successful = [claim for claim in claims if claim is not None]
    assert len(successful) == 1
    assert successful[0].status is TaskStatus.RUNNING
    assert successful[0].attempt == 1


def test_expired_lease_can_be_reclaimed_by_another_worker(tmp_path: Path) -> None:
    # Given: a running task whose first worker lease has expired.
    database_path = tmp_path / "app.db"
    migrate_app_database(database_path)

    async def scenario() -> tuple[TaskRecord | None, ErrorCode]:
        engine = create_sqlite_engine(database_path)
        repository = SqliteTaskRepository(engine)
        _ = await repository.create(create_request("task-expired"))
        first_claim = await repository.claim_next(
            TaskClaimRequest(WorkerId("worker-1"), timedelta(seconds=30), NOW)
        )
        assert first_claim is not None

        # When: the expired owner tries to finish before another worker reclaims it.
        with pytest.raises(AppError) as expired_owner_error:
            _ = await repository.transition(
                TaskTransition(
                    task_id=TaskId("task-expired"),
                    worker_id=WorkerId("worker-1"),
                    expected_status=TaskStatus.RUNNING,
                    target_status=TaskStatus.SUCCEEDED,
                    transitioned_at=NOW + timedelta(seconds=31),
                    result_json="{}",
                )
            )
        reclaimed = await repository.claim_next(
            TaskClaimRequest(
                WorkerId("worker-2"),
                timedelta(seconds=60),
                NOW + timedelta(seconds=31),
            )
        )
        await engine.dispose()
        return reclaimed, expired_owner_error.value.code

    # Then: the stale owner loses its lease and ownership moves atomically.
    reclaimed, error_code = anyio.run(scenario)
    assert reclaimed is not None
    assert reclaimed.lease is not None
    assert reclaimed.lease.worker_id == WorkerId("worker-2")
    assert reclaimed.attempt == 2
    assert error_code is ErrorCode.LEASE_LOST


def test_retry_failure_success_and_lease_renewal_are_persisted(
    tmp_path: Path,
) -> None:
    # Given: a task claimed by its current worker.
    database_path = tmp_path / "app.db"
    migrate_app_database(database_path)

    async def scenario() -> TaskRecord:
        engine = create_sqlite_engine(database_path)
        repository = SqliteTaskRepository(engine)
        _ = await repository.create(create_request("task-lifecycle"))
        claimed = await repository.claim_next(
            TaskClaimRequest(WorkerId("worker-1"), timedelta(seconds=30), NOW)
        )
        assert claimed is not None
        renewed = await repository.renew_lease(
            TaskLeaseRenewal(
                TaskId("task-lifecycle"),
                WorkerId("worker-1"),
                timedelta(seconds=60),
                NOW + timedelta(seconds=10),
            )
        )
        assert renewed.lease is not None
        assert renewed.lease.expires_at == NOW + timedelta(seconds=70)

        # When: a retryable failure is requeued, reclaimed, and then succeeds.
        _ = await repository.transition(
            TaskTransition(
                task_id=TaskId("task-lifecycle"),
                worker_id=WorkerId("worker-1"),
                expected_status=TaskStatus.RUNNING,
                target_status=TaskStatus.PENDING,
                transitioned_at=NOW + timedelta(seconds=11),
                failure=TaskFailure(
                    code=ErrorCode.INTERNAL_FAILURE,
                    message="retry",
                    retryable=True,
                ),
            )
        )
        second_claim = await repository.claim_next(
            TaskClaimRequest(
                WorkerId("worker-2"),
                timedelta(seconds=30),
                NOW + timedelta(seconds=12),
            )
        )
        assert second_claim is not None
        succeeded = await repository.transition(
            TaskTransition(
                task_id=TaskId("task-lifecycle"),
                worker_id=WorkerId("worker-2"),
                expected_status=TaskStatus.RUNNING,
                target_status=TaskStatus.SUCCEEDED,
                transitioned_at=NOW + timedelta(seconds=13),
                result_json='{"artifact_id":"artifact-1"}',
            )
        )
        await engine.dispose()
        return succeeded

    # Then: the terminal record retains the second attempt and result.
    succeeded = anyio.run(scenario)
    assert succeeded.status is TaskStatus.SUCCEEDED
    assert succeeded.attempt == 2
    assert succeeded.result_json == '{"artifact_id":"artifact-1"}'
    assert succeeded.lease is None


def test_cancellation_and_recoverable_queries_use_durable_state(
    tmp_path: Path,
) -> None:
    # Given: pending, running, and completed tasks.
    database_path = tmp_path / "app.db"
    migrate_app_database(database_path)

    async def scenario() -> tuple[
        TaskRecord,
        TaskRecord,
        tuple[TaskRecord, ...],
        TaskRecord | None,
    ]:
        engine = create_sqlite_engine(database_path)
        repository = SqliteTaskRepository(engine)
        _ = await repository.create(create_request("task-pending-cancel"))
        pending_cancelled = await repository.request_cancellation(
            TaskId("task-pending-cancel")
        )
        _ = await repository.create(create_request("task-running-cancel"))
        running = await repository.claim_next(
            TaskClaimRequest(WorkerId("worker-1"), timedelta(seconds=30), NOW)
        )
        assert running is not None

        # When: cancellation is requested and restart recovery is queried later.
        running_cancelled = await repository.request_cancellation(
            TaskId("task-running-cancel")
        )
        recoverable = await repository.list_recoverable(
            RecoverableTaskQuery(NOW + timedelta(seconds=31), 10)
        )
        reclaimed_cancellation = await repository.claim_next(
            TaskClaimRequest(
                WorkerId("worker-2"),
                timedelta(seconds=30),
                NOW + timedelta(seconds=32),
            )
        )
        await engine.dispose()
        return (
            pending_cancelled,
            running_cancelled,
            recoverable,
            reclaimed_cancellation,
        )

    # Then: pending work is cancelled immediately and expired running work is listed.
    pending_cancelled, running_cancelled, recoverable, reclaimed = anyio.run(scenario)
    assert pending_cancelled.status is TaskStatus.CANCELLED
    assert running_cancelled.status is TaskStatus.RUNNING
    assert running_cancelled.cancellation_requested_at is not None
    assert tuple(record.task_id for record in recoverable) == (
        TaskId("task-running-cancel"),
    )
    assert reclaimed is not None
    assert reclaimed.cancellation_requested_at is not None
    assert reclaimed.lease is not None
    assert reclaimed.lease.worker_id == WorkerId("worker-2")


def test_wrong_worker_cannot_renew_an_owned_lease(tmp_path: Path) -> None:
    # Given: a task leased by worker one.
    database_path = tmp_path / "app.db"
    migrate_app_database(database_path)

    async def scenario() -> None:
        engine = create_sqlite_engine(database_path)
        repository = SqliteTaskRepository(engine)
        _ = await repository.create(create_request("task-owner"))
        _ = await repository.claim_next(
            TaskClaimRequest(WorkerId("worker-1"), timedelta(seconds=30), NOW)
        )

        # When: worker two attempts to renew the lease.
        with pytest.raises(AppError) as captured:
            _ = await repository.renew_lease(
                TaskLeaseRenewal(
                    TaskId("task-owner"),
                    WorkerId("worker-2"),
                    timedelta(seconds=30),
                    NOW + timedelta(seconds=1),
                )
            )
        await engine.dispose()

        # Then: the repository exposes a stable lease-lost error.
        assert captured.value.code is ErrorCode.LEASE_LOST

    anyio.run(scenario)
