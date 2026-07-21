"""Typed conversion between Agent event contracts and ORM rows."""

from base64 import b64decode, urlsafe_b64encode
from binascii import Error as Base64Error

from cyber_xianren.contracts import (
    AgentEvent,
    AgentEventPayload,
    AgentEventType,
    AgentRunId,
    AppError,
    ArtifactId,
    ContentDelta,
    DocumentId,
    ErrorCode,
    EventId,
    EventSequence,
    Evidence,
    EvidenceObserved,
    RunCancelled,
    RunCompleted,
    RunFailed,
    RunPaused,
    RunStarted,
    StepStarted,
    TaskId,
)
from cyber_xianren.infrastructure.sqlite.models import AgentEventRow
from cyber_xianren.infrastructure.sqlite.task_codec import (
    datetime_from_storage,
    datetime_to_storage,
)

_UNKNOWN_EVENT_VARIANT = "unknown event variant"
_NONEMPTY_RUN_STARTED = "run_started payload is not empty"
_INVALID_RETRYABLE_FLAG = "invalid retryable flag"
_INVALID_PAYLOAD_ENCODING = "invalid payload encoding"
_UNEXPECTED_FIELD_COUNT = "unexpected payload field count"


def event_to_row(event: AgentEvent) -> AgentEventRow:
    """Encode one typed Agent event for append-only persistence."""
    event_type, payload_data = _encode_payload(event.payload)
    return AgentEventRow(
        event_id=event.event_id,
        task_id=event.task_id,
        run_id=event.run_id,
        sequence=event.sequence,
        created_at=datetime_to_storage(event.created_at),
        event_type=event_type.value,
        payload_data=payload_data,
    )


def event_row_to_event(row: AgentEventRow) -> AgentEvent:
    """Decode one persisted Agent event into the frozen contract model."""
    try:
        event_type = AgentEventType(row.event_type)
        payload = _decode_payload(event_type, row.payload_data)
    except ValueError as error:
        raise _corrupt_event_error(_UNKNOWN_EVENT_VARIANT) from error
    return AgentEvent(
        event_id=EventId(row.event_id),
        task_id=TaskId(row.task_id),
        run_id=AgentRunId(row.run_id),
        sequence=EventSequence(row.sequence),
        created_at=datetime_from_storage(row.created_at),
        payload=payload,
    )


def _encode_payload(payload: AgentEventPayload) -> tuple[AgentEventType, str]:
    match payload:
        case RunStarted():
            payload_data = ""
        case StepStarted(step_name=step_name):
            payload_data = _encode_text(step_name)
        case ContentDelta(text=text):
            payload_data = _encode_text(text)
        case EvidenceObserved(evidence=evidence):
            payload_data = _join_fields(
                str(evidence.document_id),
                evidence.chunk_id,
                evidence.title,
                evidence.source_uri,
                evidence.text,
                format(evidence.score, ".17g"),
            )
        case RunPaused(reason=reason):
            payload_data = _encode_text(reason)
        case RunCompleted(artifact_id=artifact_id):
            payload_data = _encode_text(str(artifact_id))
        case RunFailed(code=code, message=message, retryable=retryable):
            payload_data = _join_fields(
                code.value,
                message,
                "1" if retryable else "0",
            )
        case RunCancelled(reason=reason):
            payload_data = _encode_text(reason)
    return payload.event_type, payload_data


def _decode_payload(
    event_type: AgentEventType,
    payload_data: str,
) -> AgentEventPayload:
    try:
        progress_types = {
            AgentEventType.RUN_STARTED,
            AgentEventType.STEP_STARTED,
            AgentEventType.CONTENT_DELTA,
            AgentEventType.EVIDENCE_OBSERVED,
        }
        if event_type in progress_types:
            return _decode_progress_payload(event_type, payload_data)
        return _decode_terminal_payload(event_type, payload_data)
    except (Base64Error, UnicodeDecodeError, ValueError) as error:
        raise _corrupt_event_error(_INVALID_PAYLOAD_ENCODING) from error


def _decode_progress_payload(
    event_type: AgentEventType,
    payload_data: str,
) -> AgentEventPayload:
    match event_type:
        case AgentEventType.RUN_STARTED:
            if payload_data:
                raise _corrupt_event_error(_NONEMPTY_RUN_STARTED)
            return RunStarted()
        case AgentEventType.STEP_STARTED:
            return StepStarted(step_name=_decode_text(payload_data))
        case AgentEventType.CONTENT_DELTA:
            return ContentDelta(text=_decode_text(payload_data))
        case AgentEventType.EVIDENCE_OBSERVED:
            fields = _split_fields(payload_data, 6)
            return EvidenceObserved(
                Evidence(
                    document_id=DocumentId(fields[0]),
                    chunk_id=fields[1],
                    title=fields[2],
                    source_uri=fields[3],
                    text=fields[4],
                    score=float(fields[5]),
                )
            )
        case AgentEventType.RUN_PAUSED | AgentEventType.RUN_COMPLETED:
            raise _corrupt_event_error(_UNKNOWN_EVENT_VARIANT)
        case AgentEventType.RUN_FAILED | AgentEventType.RUN_CANCELLED:
            raise _corrupt_event_error(_UNKNOWN_EVENT_VARIANT)


def _decode_terminal_payload(
    event_type: AgentEventType,
    payload_data: str,
) -> AgentEventPayload:
    match event_type:
        case AgentEventType.RUN_PAUSED:
            return RunPaused(reason=_decode_text(payload_data))
        case AgentEventType.RUN_COMPLETED:
            return RunCompleted(artifact_id=ArtifactId(_decode_text(payload_data)))
        case AgentEventType.RUN_FAILED:
            code, message, retryable = _split_fields(payload_data, 3)
            if retryable not in {"0", "1"}:
                raise _corrupt_event_error(_INVALID_RETRYABLE_FLAG)
            return RunFailed(
                code=ErrorCode(code),
                message=message,
                retryable=retryable == "1",
            )
        case AgentEventType.RUN_CANCELLED:
            return RunCancelled(reason=_decode_text(payload_data))
        case AgentEventType.RUN_STARTED | AgentEventType.STEP_STARTED:
            raise _corrupt_event_error(_UNKNOWN_EVENT_VARIANT)
        case AgentEventType.CONTENT_DELTA | AgentEventType.EVIDENCE_OBSERVED:
            raise _corrupt_event_error(_UNKNOWN_EVENT_VARIANT)


def _join_fields(*values: str) -> str:
    return ":".join(_encode_text(value) for value in values)


def _split_fields(payload_data: str, expected_count: int) -> tuple[str, ...]:
    encoded_fields = payload_data.split(":")
    if len(encoded_fields) != expected_count:
        raise _corrupt_event_error(_UNEXPECTED_FIELD_COUNT)
    return tuple(_decode_text(field) for field in encoded_fields)


def _encode_text(value: str) -> str:
    return urlsafe_b64encode(value.encode("utf-8")).decode("ascii")


def _decode_text(value: str) -> str:
    return b64decode(value.encode("ascii"), altchars=b"-_", validate=True).decode(
        "utf-8"
    )


def _corrupt_event_error(reason: str) -> AppError:
    return AppError(
        code=ErrorCode.PERSISTENCE_FAILURE,
        message=f"Corrupt Agent event row: {reason}",
    )
