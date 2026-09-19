"""Ingestion job log.

One row per attempt to pull records from a source. The counters and error log are
the audit trail that lets a failed run be diagnosed without re-running it, and
`idempotency_key` prevents the same logical run being executed twice.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Index, ForeignKey, Integer, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

JOB_STATUSES = ("queued", "running", "succeeded", "failed", "partial")


class IngestionJob(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "ingestion_jobs"

    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sources.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="queued", server_default=text("'queued'")
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    records_fetched: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    records_created: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    records_updated: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    # Persisted so the counters reconcile exactly:
    # fetched = created + updated + unchanged + failed. Without it the UI shows
    # numbers that silently fail to add up, which is unacceptable for an audit trail.
    records_unchanged: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    records_failed: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )

    # Structured error detail: list of {stage, message, source_record_id} entries.
    error_log: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    # Prevents two *concurrently active* runs of the same logical job (double-click,
    # overlapping cron). Enforced by a partial unique index so that completed jobs
    # never block a legitimate re-run — see migration 578b40f21c11.
    idempotency_key: Mapped[str | None] = mapped_column(Text)

    source: Mapped["Source"] = relationship(lazy="joined")  # noqa: F821

    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed', 'partial')",
            name="ck_ingestion_jobs_status",
        ),
        CheckConstraint(
            "records_fetched >= 0 AND records_created >= 0 "
            "AND records_updated >= 0 AND records_unchanged >= 0 "
            "AND records_failed >= 0",
            name="ck_ingestion_jobs_counts_non_negative",
        ),
        Index(
            "uq_ingestion_jobs_active_idempotency",
            "idempotency_key",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running')"),
        ),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<IngestionJob status={self.status!r} fetched={self.records_fetched}>"