"""site_contents table for the CMS admin panel

Revision ID: c3f9a1d2e7b4
Revises: a17c4b9e2d31
Create Date: 2026-09-21 12:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c3f9a1d2e7b4"
down_revision: str | None = "a17c4b9e2d31"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "site_contents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section", sa.Text(), nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("value_type", sa.Text(), server_default=sa.text("'text'"), nullable=False),
        sa.Column("text_value", sa.Text(), nullable=True),
        sa.Column(
            "json_value",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=True,
        ),
        sa.Column("image_url", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("section", "key", name="uq_site_contents_section_key"),
        sa.CheckConstraint(
            "value_type IN ('text', 'html', 'image', 'json')",
            name="ck_site_contents_value_type",
        ),
    )
    op.create_index("ix_site_contents_section", "site_contents", ["section"])
    op.create_index("ix_site_contents_is_active", "site_contents", ["is_active"])


def downgrade() -> None:
    op.drop_index("ix_site_contents_is_active", table_name="site_contents")
    op.drop_index("ix_site_contents_section", table_name="site_contents")
    op.drop_table("site_contents")
