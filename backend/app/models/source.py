"""Configured evidence sources.

A `Source` row is a declaration that we are permitted to retrieve records from a
given place, and how. It stores non-secret configuration only: credentials are
read from the environment at request time and never persisted here.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Source(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "sources"

    name: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    # 'api' = documented HTTP interface, 'bulk' = downloadable dump, 'import' = file import
    source_type: Mapped[str] = mapped_column(Text, nullable=False)
    base_url: Mapped[str | None] = mapped_column(Text)
    access_method: Mapped[str | None] = mapped_column(Text)
    # Non-secret settings only: default filters, page sizes, polite-pool contact email.
    config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    last_ingested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(
            "source_type IN ('api', 'bulk', 'import')", name="ck_sources_source_type"
        ),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Source name={self.name!r} type={self.source_type!r}>"


# Referenced for type completeness: URL/id carried on documents use UUID columns.
_ = (uuid, UUID)