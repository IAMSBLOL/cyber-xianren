from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta
from inspect import signature
from typing import Final

import pytest

from cyber_xianren.contracts import (
    AgentEvent,
    AgentEventType,
    AgentRunId,
    AppError,
    ArtifactId,
    ContentDelta,
    ErrorCode,
    EventId,
    EventSequence,
    RetryPolicy,
    RunCompleted,
    TaskClaimRequest,
    TaskId,
    TaskRepository,
    WorkerId,
)

TASK_REPOSITORY_METHODS: Final = frozenset(
    {
        "claim_next",
        "create",
        "get",
        "list_recoverable",
        "renew_lease",
        "request_cancellation",
        "transition",
    }
)


def test_app_error_is_structured_immutable_and_readable() -> None:
    # Given: a retryable persistence error.
    error = AppError(
        code=ErrorCode.PERSISTENCE_FAILURE,
        message="database is busy",
        retryable=True,
    )

    # When: callers inspect and attempt to mutate the error.
    rendered = str(error)

    # Then: its stable fields are readable and immutable.
    assert rendered == "database is busy"
    assert error.code is ErrorCode.PERSISTENCE_FAILURE
    assert error.retryable is True
    with pytest.raises(FrozenInstanceError):
        error.__setattr__("message", "changed")


def test_task_retry_and_lease_parameters_use_typed_value_objects() -> None:
    # Given: a worker claim configured with an explicit retry policy and lease.
    retry_policy = RetryPolicy(
        max_attempts=3,
        initial_backoff=timedelta(seconds=1),
        maximum_backoff=timedelta(seconds=30),
    )
    claim = TaskClaimRequest(
        worker_id=WorkerId("worker-1"),
        lease_duration=timedelta(seconds=60),
        claimed_at=datetime(2026, 7, 21, tzinfo=UTC),
    )

    # When: infrastructure reads the frozen parameters.
    parameters = (retry_policy.max_attempts, claim.lease_duration)

    # Then: attempts and lease duration are explicit and unit-safe.
    assert parameters == (3, timedelta(seconds=60))


def test_agent_event_payload_has_a_stable_discriminator() -> None:
    # Given: incremental and terminal Agent event payloads.
    delta = ContentDelta(text="hello")
    completed = RunCompleted(artifact_id=ArtifactId("artifact-1"))

    # When: the payloads are wrapped in the durable event envelope.
    event = AgentEvent(
        event_id=EventId("event-1"),
        task_id=TaskId("task-1"),
        run_id=AgentRunId("run-1"),
        sequence=EventSequence(1),
        created_at=datetime(2026, 7, 21, tzinfo=UTC),
        payload=delta,
    )

    # Then: adapters can persist and replay them by a closed discriminator.
    assert event.payload.event_type is AgentEventType.CONTENT_DELTA
    assert completed.event_type is AgentEventType.RUN_COMPLETED


def test_task_repository_protocol_freezes_the_required_operations() -> None:
    # Given: the public task repository Protocol.
    public_methods = {name for name in vars(TaskRepository) if not name.startswith("_")}

    # When: its operation names and request signatures are inspected.
    claim_parameters = tuple(signature(TaskRepository.claim_next).parameters)

    # Then: implementations share one complete lease-aware API.
    assert public_methods == TASK_REPOSITORY_METHODS
    assert claim_parameters == ("self", "request")
