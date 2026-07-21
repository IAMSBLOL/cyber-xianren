"""Create durable task and Agent event tables."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the first application persistence schema."""
    _ = op.create_table(
        "tasks",
        sa.Column("task_id", sa.Text(), primary_key=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("input_json", sa.Text(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("initial_backoff_us", sa.BigInteger(), nullable=False),
        sa.Column("maximum_backoff_us", sa.BigInteger(), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
        sa.Column("worker_id", sa.Text(), nullable=True),
        sa.Column("lease_expires_at", sa.Text(), nullable=True),
        sa.Column("cancellation_requested_at", sa.Text(), nullable=True),
        sa.Column("result_json", sa.Text(), nullable=True),
        sa.Column("failure_code", sa.Text(), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("failure_retryable", sa.Boolean(), nullable=True),
        sa.CheckConstraint("max_attempts > 0", name="ck_tasks_max_attempts_positive"),
        sa.CheckConstraint("attempt >= 0", name="ck_tasks_attempt_nonnegative"),
    )
    op.create_index(
        "ix_tasks_runnable",
        "tasks",
        ["status", "lease_expires_at", "created_at"],
    )
    _ = op.create_table(
        "agent_events",
        sa.Column("event_id", sa.Text(), primary_key=True),
        sa.Column("task_id", sa.Text(), nullable=False),
        sa.Column("run_id", sa.Text(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("payload_data", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.task_id"], ondelete="CASCADE"),
        sa.UniqueConstraint("task_id", "sequence", name="uq_events_task_sequence"),
    )
    op.create_index(
        "ix_agent_events_task_sequence",
        "agent_events",
        ["task_id", "sequence"],
    )


def downgrade() -> None:
    """Remove the first application persistence schema."""
    op.drop_index("ix_agent_events_task_sequence", table_name="agent_events")
    op.drop_table("agent_events")
    op.drop_index("ix_tasks_runnable", table_name="tasks")
    op.drop_table("tasks")
