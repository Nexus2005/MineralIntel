"""CMS site-content API tests.

GET merges compiled defaults over DB rows (works with an empty table);
bulk upsert creates then updates; image upload validates type and size.
DB-backed tests skip cleanly when no database is reachable; defaults and
validation tests run without a database.
"""

from __future__ import annotations

import io
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.api.v1.site_content import ALLOWED_EXTENSIONS, DEFAULT_CONTENT  # noqa: E402
from app.api.v1.site_content import MAX_IMAGE_BYTES
from app.api.v1.site_defaults import DEFAULT_CONTENT as COMPILED_DEFAULTS
from app.core.db import SessionLocal, engine
from app.main import app
from app.models import SiteContent

client = TestClient(app)

SUFFIX = uuid.uuid4().hex[:8]
TEST_SECTION = f"pytest-cms-{SUFFIX}"


def _db_reachable() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(select(1))
        return True
    except Exception:  # noqa: BLE001
        return False


needs_db = pytest.mark.skipif(not _db_reachable(), reason="no reachable database")


def test_defaults_module_covers_required_sections():
    for section in (
        "landing.nav",
        "landing.hero",
        "landing.showcase",
        "landing.solutions",
        "landing.logos",
        "landing.testimonials",
        "landing.pricing",
        "landing.cta",
        "landing.footer",
        "login.water",
        "login.form",
        "about",
    ):
        assert section in COMPILED_DEFAULTS, f"missing defaults section {section}"
    assert DEFAULT_CONTENT is COMPILED_DEFAULTS


def test_get_returns_defaults_without_database(monkeypatch):
    from app.api.v1 import site_content as mod

    def _boom(session, section):
        raise RuntimeError("db down")

    monkeypatch.setattr(mod, "_fetch_rows", _boom)
    response = client.get("/api/v1/site-content")
    assert response.status_code == 200
    sections = response.json()["sections"]
    assert sections["landing.hero"]["title_html"]["text_value"] == (
        "Discover, connect, and understand <span>critical-mineral intelligence</span>"
    )
    assert sections["login.water"]["heading_html"]["text_value"] == (
        "Research deeper. <span>Connect the evidence.</span>"
    )


def test_image_upload_rejects_non_image():
    response = client.post(
        "/api/v1/site-content/image",
        files={"file": ("evil.exe", io.BytesIO(b"MZ"), "application/octet-stream")},
    )
    assert response.status_code == 422


def test_image_upload_rejects_oversize(monkeypatch):
    monkeypatch.setattr("app.api.v1.site_content.MAX_IMAGE_BYTES", 4)
    response = client.post(
        "/api/v1/site-content/image",
        files={"file": ("big.png", io.BytesIO(b"12345"), "image/png")},
    )
    assert response.status_code == 422


def test_image_upload_accepts_png(monkeypatch):
    """Uploads go to Supabase Storage (mocked), never local disk."""
    import app.core.storage as storage_mod

    def _fake_upload(object_path, data, content_type):
        assert object_path.startswith("uploads/") and object_path.endswith(".png")
        return "https://example.supabase.co/storage/v1/object/public/media/" + object_path

    monkeypatch.setattr(storage_mod, "upload_bytes", _fake_upload)
    payload = b"\x89PNG\r\n\x1a\n" + b"0" * 64
    response = client.post(
        "/api/v1/site-content/image",
        files={"file": ("logo.png", io.BytesIO(payload), "image/png")},
    )
    assert response.status_code == 201
    url = response.json()["url"]
    assert url.startswith("https://")
    assert url.endswith(".png")


def test_image_upload_storage_failure_is_502(monkeypatch):
    import app.core.storage as storage_mod

    def _boom(object_path, data, content_type):
        raise storage_mod.StorageError("supabase down")

    monkeypatch.setattr(storage_mod, "upload_bytes", _boom)
    response = client.post(
        "/api/v1/site-content/image",
        files={"file": ("logo.png", io.BytesIO(b"1234"), "image/png")},
    )
    assert response.status_code == 502


@needs_db
def test_bulk_upsert_creates_then_updates():
    created = client.put(
        "/api/v1/site-content/bulk",
        json={"items": [{"section": TEST_SECTION, "key": "title", "text_value": "v1"}]},
    )
    assert created.status_code == 200
    assert created.json()["total"] == 1
    updated = client.put(
        "/api/v1/site-content/bulk",
        json={"items": [{"section": TEST_SECTION, "key": "title", "text_value": "v2"}]},
    )
    assert updated.json()["items"][0]["text_value"] == "v2"
    try:
        fetched = client.get("/api/v1/site-content", params={"section": TEST_SECTION})
        assert fetched.json()["sections"][TEST_SECTION]["title"]["text_value"] == "v2"
        exported = client.get("/api/v1/site-content/export")
        assert any(
            i["section"] == TEST_SECTION and i["key"] == "title"
            for i in exported.json()["items"]
        )
    finally:
        with SessionLocal() as session:
            session.execute(delete(SiteContent).where(SiteContent.section == TEST_SECTION))
            session.commit()
    assert MAX_IMAGE_BYTES == 5 * 1024 * 1024
    assert ".png" in ALLOWED_EXTENSIONS
