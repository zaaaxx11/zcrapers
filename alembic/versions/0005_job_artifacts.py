"""job_artifacts: metadata index over per-job on-disk artifacts

Revision ID: 0005_job_artifacts
Revises: 0004_job_batches
Create Date: 2026-10-21

WHY
---
The worker kept every collected row in memory and only wrote an export at the
end. The row stream now goes to ``exports/{job_id}.rows.jsonl`` batch by batch,
and this table records WHERE it is and HOW BIG it got (``bytes``, ``row_count``)
without reading the file for every status request. ``(job_id, kind)`` is unique
so a retried job updates its one row stream instead of accumulating rows.

SQLite SAFETY
-------------
Databases and tests that build the schema with `Base.metadata.create_all` may
already have `job_artifacts`. The table/index creation is therefore guarded by an
inspector check (same pattern as 0004), so `alembic upgrade head` is idempotent
instead of failing with "table already exists". No schema-qualified index names
and no PostgreSQL-only syntax: this must run on SQLite as-is.

`bytes` is a column NAME (the model attribute is `JobArtifact.bytes`); it is not
a reserved word in SQLite or PostgreSQL.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005_job_artifacts"
down_revision = "0004_job_batches"
branch_labels = None
depends_on = None

_INDEX_JOB = "ix_job_artifacts_job_id"
_INDEX_CREATED = "ix_job_artifacts_created_at"
_INDEXES: tuple[tuple[str, str], ...] = (
    (_INDEX_JOB, "job_id"),
    (_INDEX_CREATED, "created_at"),
)
_UNIQUE = "uq_job_artifacts_job_kind"


def _create_artifacts_table() -> None:
    op.create_table(
        "job_artifacts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("bytes", sa.Integer(), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("job_id", "kind", name=_UNIQUE),
    )


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "job_artifacts" not in inspector.get_table_names():
        _create_artifacts_table()
        # Re-inspect: the cached inspector would still report the old table set.
        inspector = sa.inspect(bind)

    existing_indexes = {
        str(index["name"]) for index in inspector.get_indexes("job_artifacts")
    }
    for name, column in _INDEXES:
        if name not in existing_indexes:
            op.create_index(name, "job_artifacts", [column], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "job_artifacts" not in inspector.get_table_names():
        return

    existing_indexes = {
        str(index["name"]) for index in inspector.get_indexes("job_artifacts")
    }
    for name, _column in reversed(_INDEXES):
        if name in existing_indexes:
            op.drop_index(name, table_name="job_artifacts")
    op.drop_table("job_artifacts")
