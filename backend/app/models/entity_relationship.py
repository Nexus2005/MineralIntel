"""Typed relationships between entities.

The governing rule of the whole project lives here: **similarity is not
relationship**. Two documents mentioning the same mineral does not establish a
collaboration, a deposit or a commercial link. An edge may only exist when it has
a predicate, evidence and a review status - never because of co-occurrence.
"""

from __future__ import annotations

import uuid
from datetime import datetime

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

RELATIONSHIP_TYPES = ("explicit", "inferred", "review_required")
RELATIONSHIP_STATUSES = ("active", "rejected", "pending")


class EntityRelationship(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "entity_relationships"

    subject_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )
    # Controlled predicate, e.g. "uses_technology", "developed_by", "located_in".
    predicate: Mapped[str] = mapped_column(Text, nullable=False)
    object_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )

    relationship_type: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="pending", server_default=text("'pending'")
    )
    confidence: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    subject: Mapped["Entity"] = relationship(  # noqa: F821
        foreign_keys=[subject_entity_id], lazy="joined"
    )
    object: Mapped["Entity"] = relationship(  # noqa: F821
        foreign_keys=[object_entity_id], lazy="joined"
    )

    __table_args__ = (
        UniqueConstraint(
            "subject_entity_id",
            "predicate",
            "object_entity_id",
            name="uq_entity_relationships_triple",
        ),
        CheckConstraint(
            "relationship_type IN ('explicit', 'inferred', 'review_required')",
            name="ck_entity_relationships_type",
        ),
        CheckConstraint(
            "status IN ('active', 'rejected', 'pending')",
            name="ck_entity_relationships_status",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_entity_relationships_confidence_range",
        ),
        CheckConstraint(
            "subject_entity_id <> object_entity_id",
            name="ck_entity_relationships_no_self_loop",
        ),
        Index("ix_entity_relationships_subject", "subject_entity_id"),
        Index("ix_entity_relationships_object", "object_entity_id"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<EntityRelationship {self.predicate} ({self.relationship_type})>"