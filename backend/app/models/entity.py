"""Canonical entities: minerals, technologies, institutions, projects, locations.

Entity resolution is normalised-name based, so `UNIQUE (entity_type, normalized_name)`
is what prevents "Lithium" and "lithium" becoming two nodes with two separate
neighbourhoods. Alternate surface forms live in `aliases`.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import CheckConstraint, Index, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

ENTITY_TYPES = (
    "mineral",
    "technology",
    "institution",
    "project",
    "location",
    "geological_record",
)


class Entity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "entities"

    entity_type: Mapped[str] = mapped_column(Text, nullable=False)
    canonical_name: Mapped[str] = mapped_column(Text, nullable=False)
    # Casefolded, whitespace-collapsed form used for matching.
    normalized_name: Mapped[str] = mapped_column(Text, nullable=False)
    # Known alternate surface forms, e.g. ["Li", "lithium carbonate"].
    aliases: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    # Non-identity attributes: symbol, ROR id, country, chemistry family, etc.
    entity_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )

    __table_args__ = (
        UniqueConstraint("entity_type", "normalized_name", name="uq_entities_type_normalized"),
        CheckConstraint(
            "entity_type IN ('mineral', 'technology', 'institution', 'project', "
            "'location', 'geological_record')",
            name="ck_entities_entity_type",
        ),
        Index("ix_entities_entity_type", "entity_type"),
        Index("ix_entities_canonical_name", "canonical_name"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Entity {self.entity_type!r} {self.canonical_name!r}>"