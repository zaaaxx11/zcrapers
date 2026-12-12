"""preflight quotes: the frozen, single-use plan behind POST /queries/estimate

Revision ID: 0003_quotes
Revises: 0002_job_usage
Create Date: 2026-10-21

Why: a plan returned by `POST /queries/estimate` used to be advisory — a caller
could keep the plan's appearance and submit a different `limit`/`totalLimit`. A
quote freezes the priced plan (query list, page size, whole-run cap) so a submit
can REPLAY it, once, while it is unexpired and owned by the same key.

SQLite SAFETY
-------------
Older databases (and tests that build the ORM schema with `create_all`) may
already contain `quotes`. `create_table` is therefore guarded by an inspector
check: `alembic upgrade head` stays idempotent for an existing DB instead of
failing with "table already exists". Indexes are added individually, so a
partially-created table is repaired rather than skipped.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003_quotes"
down_revision = "0002_job_usage"
branch_labels = None
depends_on = None

_INDEXES: tuple[tuple[str, str], ...] = (
    ("ix_quotes_api_key", "api_key"),
    ("ix_quotes_status", "status"),
    ("ix_quotes_expires_at", "expires_at"),
)


def _create_table() -> None:
    op.create_table(
        "quotes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("api_key", sa.String(length=128), nullable=False),
        sa.Column("plan", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "quotes" not in inspector.get_table_names():
        _create_table()
        inspector = sa.inspect(bind)

    existing = {index["name"] for index in inspector.get_indexes("quotes")}
    for name, column in _INDEXES:
        if name not in existing:
            op.create_index(name, "quotes", [column], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "quotes" not in inspector.get_table_names():
        # A DB that never had the table (e.g. built by `create_all`) is already at
        # the target state; dropping must not fail on it.
        return

    existing = {index["name"] for index in inspector.get_indexes("quotes")}
    for name, _column in reversed(_INDEXES):
        if name in existing:
            op.drop_index(name, table_name="quotes")
    op.drop_table("quotes")
