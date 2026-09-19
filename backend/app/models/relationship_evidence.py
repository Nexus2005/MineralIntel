"""Evidence supporting an entity-to-entity relationship.

A relationship with no row here must not be drawn in the evidence graph. One
relationship may be supported by several documents; each contributes its own
verbatim span and extraction method.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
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


class RelationshipEvidence(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "relationship_evidence"

    relationship_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("entity_relationships.id", ondelete="CASCADE"),
        nullable=False,
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL")
    )

    evidence_text: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_location: Mapped[str | None] = mapped_column(Text)
    extraction_method: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(
        Text, nullable=False, default="needs_review", server_default=text("'needs_review'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    relationship: Mapped["EntityRelationship"] = relationship()  # noqa: F821

    __table_args__ = (
        UniqueConstraint(
            "relationship_id",
            "document_id",
            "evidence_location",
            name="uq_relationship_evidence_rel_doc_location",
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint(
            "extraction_method IN ('dictionary', 'rule', 'ner', 'llm', 'manual')",
            name="ck_relationship_evidence_extraction_method",
        ),
        CheckConstraint(
            "review_status IN ('auto', 'needs_review', 'verified', 'rejected')",
            name="ck_relationship_evidence_review_status",
        ),
        Index("ix_relationship_evidence_relationship_id", "relationship_id"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<RelationshipEvidence {self.extraction_method} doc={self.document_id}>"