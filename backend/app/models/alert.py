"""Saved alert definitions (Alerts, Beta).

Scope note, encoded rather than promised: this table stores *what the user wants
watched*. It deliberately has no schedule column and no queue table, because the
platform runs no scheduler and no background worker — matches are computed on
request. ``last_checked_at`` is therefore written only when a request actually
evaluated the alert, so the timestamp cannot be mistaken for evidence of a
monitor that does not exist.

An alert either carries a free-text ``query`` (matched against the PostgreSQL
full-text index) or a ``entity_id`` (matched through ``document_entities``,
where every link has a verbatim span). It never stores a precomputed hit list,
so it can never go stale or invent matches.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

ALERT_TYPES = ("query", "mineral", "technology", "organisation")
ALERT_FREQUENCIES = ("manual", "daily", "weekly")


class Alert(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "alerts"

    name: Mapped[str] = mapped_column(Text, nullable=False)
    alert_type: Mapped[str] = mapped_column(
        Text, nullable=False, default="query", server_default=text("'query'")
    )
    # Free-text query for alert_type='query'; NULL for entity-backed alerts.
    query: Mapped[str | None] = mapped_column(Text)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE")
    )
    # Narrowing the match to specific record types, e.g. ["patent", "paper"].
    document_types: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    frequency: Mapped[str] = mapped_column(
        Text, nullable=False, default="manual", server_default=text("'manual'")
    )
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    # Set only when an API request actually ran this alert's match query.
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    entity: Mapped["Entity | None"] = relationship(lazy="joined")  # noqa: F821

    __table_args__ = (
        CheckConstraint(
            "alert_type IN ('query', 'mineral', 'technology', 'organisation')",
            name="ck_alerts_alert_type",
        ),
        CheckConstraint(
            "frequency IN ('manual', 'daily', 'weekly')", name="ck_alerts_frequency"
        ),
        # An alert with neither a query nor an entity could never match anything,
        # so the schema refuses to store one.
        CheckConstraint(
            "(query IS NOT NULL AND length(btrim(query)) > 0) OR entity_id IS NOT NULL",
            name="ck_alerts_has_target",
        ),
        Index("ix_alerts_enabled", "enabled"),
        Index("ix_alerts_entity_id", "entity_id"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Alert {self.alert_type!r} {self.name!r} enabled={self.enabled}>"
