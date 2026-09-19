"""Links between a document and an entity, each carrying its own evidence.

This table is the reason the platform can be trusted: a link is never asserted
without the text that supports it and the method that produced it.

`mention_type` and `review_status` keep three classes of link separate:
  - explicit        : the source itself states the link
  - inferred        : derived by normalisation/matching, must be labelled
  - needs_review    : ambiguous, queued for a human
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPrimaryKeyMixin

MENTION_TYPES = ("explicit", "inferred")
EXTRACTION_METHODS = ("dictionary", "rule", "ner", "llm", "manual")
REVIEW_STATUSES = ("auto", "needs_review", "verified", "rejected")


class DocumentEntity(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "document_entities"

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )

    mention_type: Mapped[str] = mapped_column(Text, nullable=False)
    # The verbatim span that justifies this link, plus where it came from
    # (e.g. "title", "abstract", "claims:12").
    evidence_text: Mapped[str | None] = mapped_column(Text)
    evidence_location: Mapped[str | None] = mapped_column(Text)
    extraction_method: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float)
    review_status: Mapped[str] = mapped_column(
        Text, nullable=False, default="auto", server_default=text("'auto'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    entity: Mapped["Entity"] = relationship(lazy="joined")  # noqa: F821
    document: Mapped["Document"] = relationship()  # noqa: F821

    __table_args__ = (
        # NULLS NOT DISTINCT (PostgreSQL 15+): without it, rows whose
        # evidence_location is NULL would each be considered unique and the same
        # link could be inserted repeatedly by a retried job.
        UniqueConstraint(
            "document_id",
            "entity_id",
            "evidence_location",
            name="uq_document_entities_doc_entity_location",
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint(
            "mention_type IN ('explicit', 'inferred')", name="ck_document_entities_mention_type"
        ),
        CheckConstraint(
            "extraction_method IN ('dictionary', 'rule', 'ner', 'llm', 'manual')",
            name="ck_document_entities_extraction_method",
        ),
        CheckConstraint(
            "review_status IN ('auto', 'needs_review', 'verified', 'rejected')",
            name="ck_document_entities_review_status",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_document_entities_confidence_range",
        ),
        Index("ix_document_entities_document_id", "document_id"),
        Index("ix_document_entities_entity_id", "entity_id"),
        Index("ix_document_entities_review_status", "review_status"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<DocumentEntity {self.mention_type} conf={self.confidence}>"


# Kept for reference in migrations/docs.
_ = Any