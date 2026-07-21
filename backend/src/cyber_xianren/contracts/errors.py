"""Application error contract shared by services and adapters."""

from dataclasses import dataclass
from enum import StrEnum, unique

from typing_extensions import override


@unique
class ErrorCode(StrEnum):
    """Stable error codes exposed across application boundaries."""

    NOT_FOUND = "not_found"
    CONFLICT = "conflict"
    INVALID_STATE = "invalid_state"
    LEASE_LOST = "lease_lost"
    CANCELLED = "cancelled"
    STORAGE_FAILURE = "storage_failure"
    PERSISTENCE_FAILURE = "persistence_failure"
    CHECKPOINT_FAILURE = "checkpoint_failure"
    INTERNAL_FAILURE = "internal_failure"


@dataclass(frozen=True, slots=True)
class ErrorDetail:
    """One structured error detail safe for persistence and transport."""

    key: str
    value: str


@dataclass(frozen=True, slots=True)
class AppError(Exception):
    """Typed application error translated only at external boundaries."""

    code: ErrorCode
    message: str
    retryable: bool = False
    details: tuple[ErrorDetail, ...] = ()

    @override
    def __str__(self) -> str:
        """Return the stable human-readable message."""
        return self.message
