"""Editable site content (CMS).

One row per addressable content slot, addressed by ``(section, key)`` —
e.g. ``section='landing.hero', key='title'``. The frontend CMS admin panel
reads grouped content via ``GET /site-content`` and writes via
``PUT /site-content/bulk``; binary assets go through
``POST /site-content/image`` and are served from ``/static/uploads``.

Rendering rule: ``GET`` merges stored rows over the ``DEFAULT_CONTENT``
seed compiled into ``app.api.v1.site_content``, so the first load works
with an empty table. A stored row with ``is_active=False`` hides its
default slot.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

VALUE_TYPES = ("text", "html", "image", "json")


class SiteContent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "site_contents"

    section: Mapped[str] = mapped_column(Text, nullable=False)
    key: Mapped[str] = mapped_column(Text, nullable=False)
    value_type: Mapped[str] = mapped_column(
        Text, nullable=False, default="text", server_default=text("'text'")
    )
    text_value: Mapped[str | None] = mapped_column(Text)
    json_value: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True, default=dict, server_default=text("'{}'::jsonb")
    )
    image_url: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    __table_args__ = (
        UniqueConstraint("section", "key", name="uq_site_contents_section_key"),
        CheckConstraint(
            "value_type IN ('text', 'html', 'image', 'json')",
            name="ck_site_contents_value_type",
        ),
        Index("ix_site_contents_section", "section"),
        Index("ix_site_contents_is_active", "is_active"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<SiteContent {self.section!r} {self.key!r} type={self.value_type!r}>"

