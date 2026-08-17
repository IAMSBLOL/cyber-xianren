"""Create the SQLite knowledge catalog.

Revision ID: 20260817_01
Revises:
Create Date: 2026-08-17
"""

# ruff: noqa: INP001

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260817_01"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the seven knowledge catalog tables."""
    op.create_table(
        "knowledge_source",
        sa.Column("source_id", sa.String(length=36), primary_key=True),
        sa.Column("canonical_path", sa.String(), nullable=False, unique=True),
        sa.Column("display_name", sa.String(), nullable=False),
        sa.Column("media_type", sa.String(), nullable=False),
        sa.Column("extension", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("mtime_ns", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(), nullable=True),
        sa.Column("current_revision_id", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["current_revision_id"], ["knowledge_revision.revision_id"]
        ),
    )
    op.create_table(
        "knowledge_revision",
        sa.Column("revision_id", sa.String(), primary_key=True),
        sa.Column("source_id", sa.String(length=36), nullable=False),
        sa.Column("content_hash", sa.String(), nullable=False),
        sa.Column("parser_fingerprint", sa.String(), nullable=False),
        sa.Column("pipeline_fingerprint", sa.String(), nullable=False),
        sa.Column("embedding_fingerprint", sa.String(), nullable=False),
        sa.Column("extractor_fingerprint", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("node_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("triplet_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["source_id"], ["knowledge_source.source_id"]),
        sa.UniqueConstraint(
            "source_id",
            "content_hash",
            "pipeline_fingerprint",
            name="uq_revision_source_content_pipeline",
        ),
    )
    op.create_table(
        "knowledge_node",
        sa.Column("node_id", sa.String(), primary_key=True),
        sa.Column("revision_id", sa.String(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("locator_json", sa.JSON(), nullable=False),
        sa.Column("text_hash", sa.String(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(["revision_id"], ["knowledge_revision.revision_id"]),
        sa.UniqueConstraint("revision_id", "ordinal", name="uq_node_revision_ordinal"),
    )
    op.create_table(
        "knowledge_entity",
        sa.Column("entity_id", sa.String(), primary_key=True),
        sa.Column("canonical_name", sa.String(), nullable=False),
        sa.Column("entity_type", sa.String(), nullable=False),
        sa.Column("properties_json", sa.JSON(), nullable=False),
    )
    op.create_table(
        "knowledge_relation",
        sa.Column("relation_id", sa.String(), primary_key=True),
        sa.Column("subject_entity_id", sa.String(), nullable=False),
        sa.Column("predicate", sa.String(), nullable=False),
        sa.Column("object_entity_id", sa.String(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("source_node_id", sa.String(), nullable=False),
        sa.Column("revision_id", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["subject_entity_id"], ["knowledge_entity.entity_id"]),
        sa.ForeignKeyConstraint(["object_entity_id"], ["knowledge_entity.entity_id"]),
        sa.ForeignKeyConstraint(["source_node_id"], ["knowledge_node.node_id"]),
        sa.ForeignKeyConstraint(["revision_id"], ["knowledge_revision.revision_id"]),
    )
    op.create_table(
        "ingestion_run",
        sa.Column("run_id", sa.String(length=36), primary_key=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("changed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_json", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "index_generation",
        sa.Column("generation_id", sa.String(), primary_key=True),
        sa.Column("directory", sa.String(), nullable=False),
        sa.Column("manifest_hash", sa.String(), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["run_id"], ["ingestion_run.run_id"]),
    )


def downgrade() -> None:
    """Drop the seven knowledge catalog tables."""
    op.drop_table("index_generation")
    op.drop_table("knowledge_relation")
    op.drop_table("knowledge_node")
    op.drop_table("knowledge_entity")
    op.execute("UPDATE knowledge_source SET current_revision_id = NULL")
    op.drop_table("knowledge_revision")
    op.drop_table("knowledge_source")
    op.drop_table("ingestion_run")
