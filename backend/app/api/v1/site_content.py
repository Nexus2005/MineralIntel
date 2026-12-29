"""CMS site-content API: grouped read, bulk upsert, image upload, export."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.site_defaults import DEFAULT_CONTENT
from app.core import storage
from app.core.db import get_session
from app.models.site_content import VALUE_TYPES, SiteContent
from app.schemas.site_content import SiteContentBulkUpdate

router = APIRouter(tags=["site-content"])

STATIC_DIR = Path(__file__).resolve().parents[3] / "static"
UPLOAD_DIR = STATIC_DIR / "uploads"

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


def _row_to_slot(row: SiteContent) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "section": row.section,
        "key": row.key,
        "value_type": row.value_type,
        "text_value": row.text_value,
        "json_value": row.json_value,
        "image_url": row.image_url,
        "sort_order": row.sort_order,
        "is_active": row.is_active,
    }


def _merged_content(
    rows: list[SiteContent], section: str | None = None
) -> dict[str, dict[str, dict[str, Any]]]:
    sections = [section] if section else list(DEFAULT_CONTENT)
    merged: dict[str, dict[str, dict[str, Any]]] = {}
    for sec in sections:
        merged[sec] = dict(DEFAULT_CONTENT.get(sec, {}))
    for row in rows:
        if section is not None and row.section != section:
            continue
        if not row.is_active:
            merged.setdefault(row.section, {}).pop(row.key, None)
            continue
        merged.setdefault(row.section, {})[row.key] = _row_to_slot(row)
    return merged


def _fetch_rows(session: Session, section: str | None) -> list[SiteContent]:
    stmt = select(SiteContent).order_by(SiteContent.section, SiteContent.sort_order)
    if section:
        stmt = stmt.where(SiteContent.section == section)
    return list(session.scalars(stmt).all())


@router.get("/site-content")
def get_site_content(
    section: str | None = Query(default=None, max_length=200),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    try:
        rows = _fetch_rows(session, section)
    except Exception:  # noqa: BLE001 - CMS must never break public pages
        rows = []
    return {"sections": _merged_content(rows, section)}


@router.put("/site-content/bulk")
def bulk_upsert(
    payload: SiteContentBulkUpdate, session: Session = Depends(get_session)
) -> dict[str, Any]:
    saved: list[dict[str, Any]] = []
    for item in payload.items:
        data = item.model_dump(exclude_unset=True)
        value_type = data.get("value_type") or "text"
        if value_type not in VALUE_TYPES:
            raise HTTPException(status_code=422, detail=f"unknown value_type {value_type!r}")
        existing = session.scalar(
            select(SiteContent).where(
                SiteContent.section == item.section, SiteContent.key == item.key
            )
        )
        if existing is None:
            row = SiteContent(
                section=item.section,
                key=item.key,
                value_type=value_type,
                text_value=data.get("text_value"),
                json_value=data.get("json_value"),
                image_url=data.get("image_url"),
                sort_order=data.get("sort_order") or 0,
                is_active=data.get("is_active", True),
            )
            session.add(row)
            session.flush()
        else:
            if "value_type" in data and data["value_type"] is not None:
                existing.value_type = data["value_type"]
            for field in ("text_value", "json_value", "image_url", "sort_order", "is_active"):
                if field in data and data[field] is not None:
                    setattr(existing, field, data[field])
            row = existing
        saved.append(_row_to_slot(row))
    session.commit()
    return {"total": len(saved), "items": saved}


@router.post("/site-content/image", status_code=201)
def upload_image(file: UploadFile = File(...)) -> dict[str, Any]:
    """CMS image upload — stored in Supabase Storage, never local disk."""
    filename = (file.filename or "").lower()
    ext = Path(filename).suffix
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail="unsupported image type; allowed: png, jpg, jpeg, webp, svg",
        )
    blob = file.file.read()
    if len(blob) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=422, detail="image exceeds 5MB limit")
    name = f"uploads/{uuid.uuid4().hex}{ext}"
    try:
        url = storage.upload_bytes(name, blob, file.content_type or "application/octet-stream")
    except storage.StorageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"url": url}


@router.get("/site-content/export")
def export_content(session: Session = Depends(get_session)) -> dict[str, Any]:
    rows = _fetch_rows(session, None)
    return {"total": len(rows), "items": [_row_to_slot(r) for r in rows]}

