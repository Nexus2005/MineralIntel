"""Imported source records: papers, patents, reports, projects, geological records.

Everything downstream depends on the provenance stored here. Two rules are
enforced by the schema itself:

1. `UNIQUE (source_id, source_record_id)` makes re-ingestion idempotent - the same
   upstream record cannot be stored twice.
2. The abstract is stored as plain text (reconstructed from OpenAlex's inverted
   index when present). It is frequently absent for closed-access records, so
   every consumer must null-check it.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

DOCUMENT_TYPES = ("patent", "paper", "report", "project", "geological", "dataset")
PROCESSING_STATUSES = ("pending", "processed", "failed", "skipped")

# Searchable text: title + abstract. `'english'` is passed as a constant regconfig so
# the expression is immutable, which is what allows it to be a stored generated column.
FTS_EXPRESSION = "to_tsvector('english', coalesce(title, '') || ' ' || coalesce(abstract, ''))"


class Document(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "documents"

    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sources.id", ondelete="CASCADE"), nullable=False
    )
    # Upstream identifier, e.g. "https://openalex.org/W4321597086" or a DOI.
    source_record_id: Mapped[str] = mapped_column(Text, nullable=False)
    document_type: Mapped[str] = mapped_column(Text, nullable=False)

    title: Mapped[str] = mapped_column(Text, nullable=False)
    abstract: Mapped[str | None] = mapped_column(Text)
    publication_date: Mapped[date | None] = mapped_column(Date)

    # Provenance
    source_url: Mapped[str | None] = mapped_column(Text)
    license: Mapped[str | None] = mapped_column(Text)
    attribution: Mapped[str | None] = mapped_column(Text)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Verbatim upstream payload, so a mapping mistake never means re-fetching.
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )

    # Normalisation / de-duplication
    content_hash: Mapped[str | None] = mapped_column(Text)
    normalized_title: Mapped[str | None] = mapped_column(Text)
    doi: Mapped[str | None] = mapped_column(Text)
    patent_number: Mapped[str | None] = mapped_column(Text)

    processing_status: Mapped[str] = mapped_column(
        Text, nullable=False, default="pending", server_default=text("'pending'")
    )
    processing_error: Mapped[str | None] = mapped_column(Text)

    # Maintained by PostgreSQL, not the application: a stored generated column.
    search_vector: Mapped[str | None] = mapped_column(
        TSVECTOR, Computed(FTS_EXPRESSION, persisted=True)
    )

    source: Mapped["Source"] = relationship(lazy="joined")  # noqa: F821

    __table_args__ = (
        UniqueConstraint("source_id", "source_record_id", name="uq_documents_source_record"),
        CheckConstraint(
            "document_type IN ('patent', 'paper', 'report', 'project', 'geological', 'dataset')",
            name="ck_documents_type",
        ),
        CheckConstraint(
            "processing_status IN ('pending', 'processed', 'failed', 'skipped')",
            name="ck_documents_processing_status",
        ),
        Index("ix_documents_normalized_title", "normalized_title"),
        Index("ix_documents_doi", "doi"),
        Index("ix_documents_patent_number", "patent_number"),
        Index("ix_documents_publication_date", "publication_date"),
        Index("ix_documents_content_hash", "content_hash"),
        Index("ix_documents_search_vector", "search_vector", postgresql_using="gin"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Document {self.document_type!r} {self.title[:40]!r}>"