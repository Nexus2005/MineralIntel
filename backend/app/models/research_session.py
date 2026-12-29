"""Persisted Intelligence Lab analyses.

A research session is a *user-triggered* run. The row records exactly what was
asked, what was retrieved, and how the prose was produced, so a report can be
re-opened months later and audited:

* ``filters`` is the JSON snapshot of the scope actually applied, so a reopened
  session cannot silently re-scope to today's defaults.
* ``ResearchEvidence`` is the retrieved set. It is the only permitted basis for
  the synthesis — the export path reads these rows, never live search, so the
  report and the screen can never disagree.
* ``status`` distinguishes an answered question from insufficient evidence and
  from an unavailable model, because "the corpus does not cover this" and "the
  AI provider was down" are different outcomes for the user.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin

SESSION_STATUSES = (
    "completed",
    "insufficient_evidence",
    "ai_unavailable",
    "failed",
)
ANALYSIS_MODES = ("evidence_review", "technology_landscape", "gap_scan")


class ResearchSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "research_sessions"

    question: Mapped[str] = mapped_column(Text, nullable=False)
    analysis_mode: Mapped[str] = mapped_column(
        Text, nullable=False, default="evidence_review", server_default=text("'evidence_review'")
    )
    # Snapshot of the applied scope (mineral/technology/organisation/type/date).
    filters: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="completed", server_default=text("'completed'")
    )
    summary: Mapped[str | None] = mapped_column(Text)
    # Ordered blocks: [{key, heading, body, generated, grounded_in}].
    sections: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    # Provenance of the prose: the model id, or NULL when no model was used.
    model: Mapped[str | None] = mapped_column(Text)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    evidence_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    ai_used: Mapped[bool] = mapped_column(
        # false = the analysis still completed, grounded in retrieved records only.
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    error_message: Mapped[str | None] = mapped_column(Text)

    evidence: Mapped[list["ResearchEvidence"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ResearchEvidence.rank",
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('completed', 'insufficient_evidence', 'ai_unavailable', 'failed')",
            name="ck_research_sessions_status",
        ),
        CheckConstraint(
            "analysis_mode IN ('evidence_review', 'technology_landscape', 'gap_scan')",
            name="ck_research_sessions_mode",
        ),
        CheckConstraint("evidence_count >= 0", name="ck_research_sessions_evidence_count"),
        Index("ix_research_sessions_created_at", "created_at"),
        Index("ix_research_sessions_status", "status"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<ResearchSession {self.status!r} evidence={self.evidence_count}>"


class ResearchEvidence(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """One retrieved record inside a session, with the text that was sent to the model."""

    __tablename__ = "research_evidence"

    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    # SET NULL, not CASCADE: deleting a record must not silently delete the
    # analysis that cited it, because the report would then misstate its sources.
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL")
    )
    # Position in the retrieved set; 1 is the most relevant.
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    # Denormalised so the report survives a later re-ingestion of the record.
    title: Mapped[str] = mapped_column(Text, nullable=False)
    source_name: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text)
    publication_date: Mapped[date | None] = mapped_column(Date)
    snippet: Mapped[str | None] = mapped_column(Text)
    score: Mapped[float | None] = mapped_column(Float)

    session: Mapped[ResearchSession] = relationship(back_populates="evidence")

    __table_args__ = (
        CheckConstraint("rank >= 1", name="ck_research_evidence_rank_positive"),
        Index("ix_research_evidence_session_id", "session_id"),
        Index("ix_research_evidence_document_id", "document_id"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<ResearchEvidence rank={self.rank} {self.title[:30]!r}>"
