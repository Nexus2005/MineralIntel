"""alerts and research sessions

Three tables, all additive — no existing table or column is touched, so the
Phase 1/2 schema and its data survive unchanged (the requirement being that the
migration history and the ingested corpus are preserved).

* ``alerts``            saved alert definitions. No schedule column and no queue
                        table exist, matching the fact that no scheduler runs:
                        matches are evaluated on request.
* ``research_sessions`` one row per user-triggered Intelligence Lab analysis,
                        storing the scope snapshot and the synthesis.
* ``research_evidence`` the retrieved set behind a session. ``document_id`` is
                        ON DELETE SET NULL, not CASCADE: deleting a record must
                        not delete the analysis that cited it.

Revision ID: a17c4b9e2d31
Revises: 1df95234f646
Create Date: 2026-09-20 22:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a17c4b9e2d31"
down_revision: str | None = "1df95234f646"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ---------------------------------------------------------------- alerts --
    op.create_table(
        "alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("alert_type", sa.Text(), server_default=sa.text("'query'"), nullable=False),
        sa.Column("query", sa.Text(), nullable=True),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "document_types",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("frequency", sa.Text(), server_default=sa.text("'manual'"), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "alert_type IN ('query', 'mineral', 'technology', 'organisation')",
            name="ck_alerts_alert_type",
        ),
        sa.CheckConstraint(
            "frequency IN ('manual', 'daily', 'weekly')", name="ck_alerts_frequency"
        ),
        # An alert with neither a query nor an entity can never match anything.
        sa.CheckConstraint(
            "(query IS NOT NULL AND length(btrim(query)) > 0) OR entity_id IS NOT NULL",
            name="ck_alerts_has_target",
        ),
    )

    # ----------------------------------------------------- research sessions --
    op.create_table(
        "research_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column(
            "analysis_mode",
            sa.Text(),
            server_default=sa.text("'evidence_review'"),
            nullable=False,
        ),
        sa.Column(
            "filters",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "status", sa.Text(), server_default=sa.text("'completed'"), nullable=False
        ),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column(
            "sections",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("model", sa.Text(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column(
            "evidence_count", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column("ai_used", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "status IN ('completed', 'insufficient_evidence', 'ai_unavailable', 'failed')",
            name="ck_research_sessions_status",
        ),
        sa.CheckConstraint(
            "analysis_mode IN ('evidence_review', 'technology_landscape', 'gap_scan')",
            name="ck_research_sessions_mode",
        ),
        sa.CheckConstraint("evidence_count >= 0", name="ck_research_sessions_evidence_count"),
    )
    op.create_index("ix_research_sessions_created_at", "research_sessions", ["created_at"])
    op.create_index("ix_research_sessions_status", "research_sessions", ["status"])

    # ----------------------------------------------------- research evidence --
    op.create_table(
        "research_evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("source_name", sa.Text(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("snippet", sa.Text(), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["session_id"], ["research_sessions.id"], ondelete="CASCADE"),
        # SET NULL: the analysis must survive the record it cited being removed,
        # otherwise a stored report would silently lose its sources.
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("rank >= 1", name="ck_research_evidence_rank_positive"),
    )
    op.create_index("ix_research_evidence_session_id", "research_evidence", ["session_id"])
    op.create_index("ix_research_evidence_document_id", "research_evidence", ["document_id"])

    op.create_index("ix_alerts_enabled", "alerts", ["enabled"])
    op.create_index("ix_alerts_entity_id", "alerts", ["entity_id"])


def downgrade() -> None:
    op.drop_index("ix_research_evidence_document_id", table_name="research_evidence")
    op.drop_index("ix_research_evidence_session_id", table_name="research_evidence")
    op.drop_table("research_evidence")

    op.drop_index("ix_research_sessions_status", table_name="research_sessions")
    op.drop_index("ix_research_sessions_created_at", table_name="research_sessions")
    op.drop_table("research_sessions")

    op.drop_index("ix_alerts_entity_id", table_name="alerts")
    op.drop_index("ix_alerts_enabled", table_name="alerts")
    op.drop_table("alerts")
