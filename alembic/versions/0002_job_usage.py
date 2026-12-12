"""job usage: the usage column (JSON) — BYTE and TOKEN counts per job

Revision ID: 0002_job_usage
Revises: 0001_init
Create Date: 2026-10-19

Why: `cost_usd` used to be filled with Outscraper's price MODEL (an estimator based on
the number of records), not a measurement of our own traffic. Starting 2026-10-19 the worker records
BYTE and TOKEN; money is derived at the read edge from the price book set by the operator.
The `usage` column is nullable so old rows stay safe.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_job_usage"
down_revision = "0001_init"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("usage", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("jobs", "usage")
