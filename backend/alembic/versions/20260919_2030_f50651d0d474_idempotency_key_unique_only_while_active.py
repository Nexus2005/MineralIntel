"""idempotency key unique only while active

Revision ID: f50651d0d474
Revises: 38abbd64ce98
Create Date: 2026-09-19 20:30:02.262531
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'f50651d0d474'
down_revision: str | None = '38abbd64ce98'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Drop the too-strict plain UNIQUE constraint: it blocked any re-run of an
    # identical ingestion after a completed one, which is a normal, legitimate
    # operation (refresh data, pick up newly published upstream records).
    op.drop_constraint(
        "ingestion_jobs_idempotency_key_key", "ingestion_jobs", type_="unique"
    )
    # Enforce the real invariant instead: at most one ACTIVE (queued/running) job
    # per idempotency key. Completed/failed jobs no longer block re-runs.
    op.create_index(
        "uq_ingestion_jobs_active_idempotency",
        "ingestion_jobs",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'running')"),
    )


def downgrade() -> None:
    op.drop_index("uq_ingestion_jobs_active_idempotency", table_name="ingestion_jobs")
    op.create_unique_constraint(
        "ingestion_jobs_idempotency_key_key", "ingestion_jobs", ["idempotency_key"]
    )