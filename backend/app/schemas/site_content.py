"""CMS site-content payloads.

The CMS edits text slots verbatim — no field is invented. ``SiteContentOut``
is what ``GET /site-content`` returns per slot; ``SiteContentUpdate`` is one
row of the bulk upsert body (``section`` + ``key`` identify the slot, every
other field is optional so a partial edit never clears an omitted value).
"""

from __future__ import annotations

from typing import Any

from pydantic import Field

from app.schemas.common import ApiModel


class SiteContentOut(ApiModel):
    """One content slot, merged default + stored row."""

    id: str | None = None
    section: str
    key: str
    value_type: str = "text"
    text_value: str | None = None
    json_value: dict[str, Any] | list[Any] | None = None
    image_url: str | None = None
    sort_order: int = 0
    is_active: bool = True


class SiteContentUpdate(ApiModel):
    """One row of the bulk upsert body. ``section`` + ``key`` address the slot."""

    section: str = Field(min_length=1, max_length=200)
    key: str = Field(min_length=1, max_length=200)
    value_type: str | None = Field(
        default=None, pattern="^(text|html|image|json)$"
    )
    text_value: str | None = None
    json_value: dict[str, Any] | list[Any] | None = None
    image_url: str | None = None
    sort_order: int | None = None
    is_active: bool | None = None


class SiteContentBulkUpdate(ApiModel):
    items: list[SiteContentUpdate] = Field(min_length=1, max_length=200)


class SiteImageOut(ApiModel):
    url: str

