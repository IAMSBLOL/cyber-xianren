"""SQLAlchemy implementation of the frozen Agent event repository."""

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from cyber_xianren.contracts import AgentEvent, AppError, ErrorCode, EventCursor
from cyber_xianren.infrastructure.sqlite.event_codec import (
    event_row_to_event,
    event_to_row,
)
from cyber_xianren.infrastructure.sqlite.models import AgentEventRow
from cyber_xianren.infrastructure.sqlite.retry import run_with_busy_retry


class SqliteEventRepository:
    """Append and incrementally replay per-task Agent event streams."""

    def __init__(self, engine: AsyncEngine) -> None:
        """Configure sessions for one initialized application database."""
        self._sessions: async_sessionmaker[AsyncSession] = async_sessionmaker(
            engine,
            expire_on_commit=False,
        )

    async def append(self, event: AgentEvent) -> AgentEvent:
        """Append the next contiguous sequence value for one task."""

        async def operation() -> AgentEvent:
            async with self._sessions.begin() as session:
                begin_result = await session.execute(text("BEGIN IMMEDIATE"))
                begin_result.close()
                latest = await session.scalar(
                    select(func.max(AgentEventRow.sequence)).where(
                        AgentEventRow.task_id == event.task_id
                    )
                )
                expected = 1 if latest is None else latest + 1
                if event.sequence != expected:
                    raise AppError(
                        code=ErrorCode.CONFLICT,
                        message=(
                            f"Expected event sequence {expected} for task "
                            f"{event.task_id}, received {event.sequence}"
                        ),
                    )
                row = event_to_row(event)
                session.add(row)
                try:
                    await session.flush()
                except IntegrityError as error:
                    raise AppError(
                        code=ErrorCode.CONFLICT,
                        message=f"Agent event already exists: {event.event_id}",
                    ) from error
                return event

        return await run_with_busy_retry(operation)

    async def list_after(self, cursor: EventCursor) -> tuple[AgentEvent, ...]:
        """Read a bounded event page strictly after the supplied sequence."""
        if cursor.limit <= 0:
            return ()

        async def operation() -> tuple[AgentEvent, ...]:
            async with self._sessions() as session:
                rows = await session.scalars(
                    select(AgentEventRow)
                    .where(
                        AgentEventRow.task_id == cursor.task_id,
                        AgentEventRow.sequence > cursor.after_sequence,
                    )
                    .order_by(AgentEventRow.sequence)
                    .limit(cursor.limit)
                )
                return tuple(event_row_to_event(row) for row in rows)

        return await run_with_busy_retry(operation)
