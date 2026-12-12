"""job batches + jobs.cancel_requested: per-query execution state and cancellation

Revision ID: 0004_job_batches
Revises: 0003_quotes
Create Date: 2026-10-21

Why two changes in one revision:

* `job_batches` — a job used to be one opaque row. The worker now executes the
  engine ONE expanded query at a time and persists each unit of work (status,
  row_count, timing, error). `GET /requests/{id}` derives its `progress` block
  from this table; `POST /requests/{id}/cancel` marks the not-yet-run rows
  `Skipped`.
* `jobs.cancel_requested` — a cooperative flag. A Pending job is failed
  immediately by the cancel endpoint; a Processing job cannot be killed from
  another process, so the worker polls this flag at a safe boundary and finishes
  the job with a clear "cancelled" error itself.

SQLite SAFETY
-------------
Older databases and tests that build the ORM schema with `create_all` may
already contain `job_batches` and/or `jobs.cancel_requested`. Both operations
are therefore guarded by an inspector check, so `alembic upgrade head` stays
idempotent on an existing database instead of failing with "table already
exists" / "duplicate column name". Indexes are created individually so a
partially-created table is repaired rather than skipped.

`cancel_requested` is added NOT NULL with `server_default='0'`: SQLite requires
a default to add a NOT NULL column, and existing rows are by definition not
cancelled.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_job_batches"
down_revision = "0003_quotes"
branch_labels = None
depends_on = None

_BATCH_INDEXES: tuple[tuple[str, str], ...] = (
    ("ix_job_batches_job_id", "job_id"),
    ("ix_job_batches_status", "status"),
)
_UNIQUE = "uq_job_batches_job_index"


def _create_batches_table() -> None:
    op.create_table(
        "job_batches",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("batch_index", sa.Integer(), nullable=False),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("max_rows", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("job_id", "batch_index", name=_UNIQUE),
    )


def _column_names(inspector: sa.Inspector, table: str) -> set[str]:
    return {str(col["name"]) for col in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "job_batches" not in inspector.get_table_names():
        _create_batches_table()
        # Re-inspect: the cached inspector would still report the old table set.
        inspector = sa.inspect(bind)

    existing_indexes = {
        str(index["name"]) for index in inspector.get_indexes("job_batches")
    }
    for name, column in _BATCH_INDEXES:
        if name not in existing_indexes:
            op.create_index(name, "job_batches", [column], unique=False)

    if "cancel_requested" not in _column_names(inspector, "jobs"):
        op.add_column(
            "jobs",
            sa.Column(
                "cancel_requested",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("0"),
            ),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if "job_batches" in tables:
        existing_indexes = {
            str(index["name"]) for index in inspector.get_indexes("job_batches")
        }
        for name, _column in reversed(_BATCH_INDEXES):
            if name in existing_indexes:
                op.drop_index(name, table_name="job_batches")
        op.drop_table("job_batches")

    if "jobs" in tables and "cancel_requested" in _column_names(inspector, "jobs"):
        # batch_alter_table: portable DROP COLUMN (SQLite rebuilds the table,
        # PostgreSQL issues a plain ALTER). `render_as_batch` is already on in env.py.
        with op.batch_alter_table("jobs") as batch:
            batch.drop_column("cancel_requested")
