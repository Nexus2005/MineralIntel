"""Supabase Storage for CMS media (logos, videos, images).

All admin uploads live in a public ``media`` bucket — update means upsert,
delete removes the object. Nothing is written to local disk.
"""

from __future__ import annotations

import urllib.parse

import httpx

from app.core.config import settings


class StorageError(RuntimeError):
    """Supabase Storage is unreachable or rejected the operation."""


def configured() -> bool:
    return bool(settings.supabase_url and settings.supabase_secret_key)


def _base() -> str:
    return f"{settings.supabase_url.rstrip('/')}/storage/v1"


def _headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {
        "apikey": settings.supabase_secret_key,
        "Authorization": f"Bearer {settings.supabase_secret_key}",
    }
    if extra:
        headers.update(extra)
    return headers


def public_url(object_path: str) -> str:
    quoted = "/".join(urllib.parse.quote(part) for part in object_path.split("/"))
    return f"{_base()}/object/public/{settings.media_bucket}/{quoted}"


def ensure_bucket() -> None:
    """Create the public media bucket if it does not exist yet."""
    if not configured():
        raise StorageError("Supabase storage is not configured (SUPABASE_URL / SUPABASE_SECRET_KEY)")
    with httpx.Client(timeout=20) as client:
        response = client.post(
            f"{_base()}/bucket",
            headers=_headers({"Content-Type": "application/json"}),
            json={"name": settings.media_bucket, "public": True},
        )
        if response.status_code in (200, 201):
            return
        # Already exists (or a race created it) — force it public and move on.
        update = client.put(
            f"{_base()}/bucket/{settings.media_bucket}",
            headers=_headers({"Content-Type": "application/json"}),
            json={"public": True},
        )
        if update.status_code not in (200, 201, 204):
            raise StorageError(f"could not prepare media bucket: {update.text[:200]}")


def upload_bytes(object_path: str, data: bytes, content_type: str) -> str:
    """Upload (upsert) bytes to the bucket; returns the public URL."""
    ensure_bucket()
    with httpx.Client(timeout=60) as client:
        response = client.post(
            f"{_base()}/object/{settings.media_bucket}/{object_path}",
            headers=_headers({"Content-Type": content_type, "x-upsert": "true"}),
            content=data,
        )
    if response.status_code not in (200, 201):
        raise StorageError(f"upload failed ({response.status_code}): {response.text[:200]}")
    return public_url(object_path)


def delete_objects(object_paths: list[str]) -> None:
    """Remove objects from the bucket; missing paths are ignored."""
    if not object_paths:
        return
    if not configured():
        raise StorageError("Supabase storage is not configured (SUPABASE_URL / SUPABASE_SECRET_KEY)")
    with httpx.Client(timeout=20) as client:
        # NB: httpx delete() accepts no body — use request() instead.
        response = client.request(
            "DELETE",
            f"{_base()}/object/{settings.media_bucket}",
            headers=_headers({"Content-Type": "application/json"}),
            json={"prefixes": object_paths},
        )
    if response.status_code not in (200, 201, 204):
        raise StorageError(f"delete failed ({response.status_code}): {response.text[:200]}")
