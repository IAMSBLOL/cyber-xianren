"""SQLAlchemy models for durable application state."""

from sqlalchemy import Boolean, Index, Integer, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for application persistence models."""


class TaskRow(Base):
    """Mutable ORM representation of one durable task."""

    __tablename__: str = "tasks"
    __table_args__: tuple[Index] = (
        Index("ix_tasks_runnable", "status", "lease_expires_at", "created_at"),
    )

    task_id: Mapped[str] = mapped_column(Text, primary_key=True)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    input_json: Mapped[str] = mapped_column(Text, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    initial_backoff_us: Mapped[int] = mapped_column(Integer, nullable=False)
    maximum_backoff_us: Mapped[int] = mapped_column(Integer, nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(Text, nullable=False)
    worker_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    lease_expires_at: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_requested_at: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_retryable: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class AgentEventRow(Base):
    """Mutable ORM representation of one append-only Agent event."""

    __tablename__: str = "agent_events"
    __table_args__: tuple[UniqueConstraint, Index] = (
        UniqueConstraint("task_id", "sequence", name="uq_events_task_sequence"),
        Index("ix_agent_events_task_sequence", "task_id", "sequence"),
    )

    event_id: Mapped[str] = mapped_column(Text, primary_key=True)
    task_id: Mapped[str] = mapped_column(Text, nullable=False)
    run_id: Mapped[str] = mapped_column(Text, nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[str] = mapped_column(Text, nullable=False)
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    payload_data: Mapped[str] = mapped_column(Text, nullable=False)
