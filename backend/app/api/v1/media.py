"""Admin media library: upload / replace / delete logos and videos.

Files live in Supabase Storage (public ``media`` bucket), never on local
disk. Each override is tracked as a ``media.assets`` site-content row so the
mapping survives restarts and is editable like any other CMS slot:

- ``slot`` uploads (e.g. ``main.mp4``) replace a well-known landing asset and
  are served from ``/landing/<slot>`` via redirect.
- standalone uploads (no ``slot``) are stored under ``uploads/`` and listed
  for reuse.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from mimetypes import guess_type
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import storage
from app.core.db import get_session
from app.models.site_content import SiteContent

router = APIRouter(tags=["media"])

MEDIA_SECTION = "media.assets"

ALLOWED_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif",
    ".mp4", ".webm",
}
VIDEO_EXTENSIONS = {".mp4", ".webm"}
MAX_MEDIA_BYTES = 50 * 1024 * 1024

# Slot keys are plain landing-asset filenames (no directories, no traversal).
SAFE_SLOT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ \-()]*\.[A-Za-z0-9]+$")


def _kind_for(ext: str) -> str:
    return "video" if ext in VIDEO_EXTENSIONS else "image"


def _read_limited(file: UploadFile, limit: int) -> bytes:
    chunks: list[bytes] = []
    received = 0
    while True:
        piece = file.file.read(1024 * 1024)
        if not piece:
            break
        received += len(piece)
        if received > limit:
            raise HTTPException(status_code=422, detail="file exceeds 50MB limit")
        chunks.append(piece)
    return b"".join(chunks)


def _row_to_item(row: SiteContent) -> dict[str, Any]:
    payload = row.json_value or {}
    return {
        "key": row.key,
        "url": row.image_url,
        "kind": payload.get("kind", "image"),
        "object_path": payload.get("object_path"),
        "bytes": payload.get("bytes"),
        "updated_at": payload.get("updated_at"),
    }


@router.get("/media")
def list_media(session: Session = Depends(get_session)) -> dict[str, Any]:
    rows = session.scalars(
        select(SiteContent)
        .where(SiteContent.section == MEDIA_SECTION)
        .order_by(SiteContent.key)
    ).all()
    return {"items": [_row_to_item(row) for row in rows]}


@router.post("/media", status_code=201)
def upload_media(
    file: UploadFile = File(...),
    slot: str | None = Form(default=None),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    filename = (file.filename or "").strip()
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail="unsupported file type; allowed: png, jpg, jpeg, webp, svg, gif, mp4, webm",
        )
    blob = _read_limited(file, MAX_MEDIA_BYTES)

    if slot is not None:
        slot = slot.strip()
        slot_ext = Path(slot).suffix.lower()
        if (
            not SAFE_SLOT.match(slot)
            or slot_ext not in ALLOWED_EXTENSIONS
            or _kind_for(slot_ext) != _kind_for(ext)
        ):
            raise HTTPException(
                status_code=422,
                detail="slot must be the landing filename being replaced (image for image, video for video)",
            )
        key = slot
        object_path = f"landing/{slot}"
    else:
        key = f"upload:{uuid.uuid4().hex}{ext}"
        object_path = f"uploads/{uuid.uuid4().hex}{ext}"

    content_type = file.content_type or guess_type(filename)[0] or "application/octet-stream"
    try:
        url = storage.upload_bytes(object_path, blob, content_type)
    except storage.StorageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    payload = {
        "kind": _kind_for(ext),
        "object_path": object_path,
        "bytes": len(blob),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    existing = session.scalar(
        select(SiteContent).where(
            SiteContent.section == MEDIA_SECTION, SiteContent.key == key
        )
    )
    if existing is None:
        session.add(
            SiteContent(
                section=MEDIA_SECTION,
                key=key,
                value_type="json",
                json_value=payload,
                image_url=url,
                sort_order=0,
                is_active=True,
            )
        )
    else:
        existing.value_type = "json"
        existing.json_value = payload
        existing.image_url = url
        existing.is_active = True
    session.commit()
    return {"key": key, "url": url, "kind": payload["kind"]}


@router.delete("/media/{key}")
def delete_media(key: str, session: Session = Depends(get_session)) -> dict[str, Any]:
    row = session.scalar(
        select(SiteContent).where(
            SiteContent.section == MEDIA_SECTION, SiteContent.key == key
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="media item not found")
    object_path = (row.json_value or {}).get("object_path")
    try:
        if object_path:
            storage.delete_objects([object_path])
    except storage.StorageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    session.execute(
        delete(SiteContent).where(
            SiteContent.section == MEDIA_SECTION, SiteContent.key == key
        )
    )
    session.commit()
    return {"deleted": key}
