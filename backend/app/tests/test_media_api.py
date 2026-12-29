"""Admin media library tests.

Validation runs without a database; the full upload -> list -> delete cycle
needs one (Supabase Storage itself is always mocked — no real bucket writes).
"""

from __future__ import annotations

import io
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.db import SessionLocal, engine
from app.main import app
from app.models import SiteContent

client = TestClient(app)

SUFFIX = uuid.uuid4().hex[:8]
TEST_SLOT = f"pytest-logo-{SUFFIX}.png"


def _db_reachable() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(select(1))
        return True
    except Exception:  # noqa: BLE001
        return False


needs_db = pytest.mark.skipif(not _db_reachable(), reason="no reachable database")


def _mock_storage(monkeypatch):
    import app.core.storage as storage_mod

    uploaded: dict[str, bytes] = {}

    def _fake_upload(object_path, data, content_type):
        uploaded[object_path] = data
        return f"https://example.supabase.co/storage/v1/object/public/media/{object_path}"

    def _fake_delete(object_paths):
        for path in object_paths:
            uploaded.pop(path, None)

    monkeypatch.setattr(storage_mod, "upload_bytes", _fake_upload)
    monkeypatch.setattr(storage_mod, "delete_objects", _fake_delete)
    return uploaded


def test_media_rejects_bad_extension():
    response = client.post(
        "/api/v1/media",
        data={"slot": "logo.png"},
        files={"file": ("evil.exe", io.BytesIO(b"MZ"), "application/octet-stream")},
    )
    assert response.status_code == 422


def test_media_rejects_traversal_slot():
    response = client.post(
        "/api/v1/media",
        data={"slot": "../secret.png"},
        files={"file": ("a.png", io.BytesIO(b"1234"), "image/png")},
    )
    assert response.status_code == 422


def test_media_rejects_kind_mismatch():
    response = client.post(
        "/api/v1/media",
        data={"slot": "logo.png"},
        files={"file": ("clip.mp4", io.BytesIO(b"ftyp"), "video/mp4")},
    )
    assert response.status_code == 422


@needs_db
def test_media_accepts_same_kind_different_extension(monkeypatch):
    """A .png logo may replace an .svg slot (Supabase serves the true type)."""
    uploaded = _mock_storage(monkeypatch)
    slot = f"pytest-kind-{SUFFIX}.svg"
    try:
        created = client.post(
            "/api/v1/media",
            data={"slot": slot},
            files={"file": ("logo.png", io.BytesIO(b"\x89PNG" + b"0" * 16), "image/png")},
        )
        assert created.status_code == 201
        assert f"landing/{slot}" in uploaded
    finally:
        # Delete ONLY this test's rows — never the whole section.
        with SessionLocal() as session:
            session.execute(
                delete(SiteContent).where(
                    SiteContent.section == "media.assets",
                    SiteContent.key == slot,
                )
            )
            session.commit()


def test_media_rejects_oversize(monkeypatch):
    monkeypatch.setattr("app.api.v1.media.MAX_MEDIA_BYTES", 4)
    response = client.post(
        "/api/v1/media",
        data={"slot": "logo.png"},
        files={"file": ("logo.png", io.BytesIO(b"12345"), "image/png")},
    )
    assert response.status_code == 422


def test_media_delete_missing_is_404():
    response = client.delete("/api/v1/media/does-not-exist.png")
    assert response.status_code == 404


@needs_db
def test_media_upload_list_delete_cycle(monkeypatch):
    uploaded = _mock_storage(monkeypatch)
    try:
        created = client.post(
            "/api/v1/media",
            data={"slot": TEST_SLOT},
            files={"file": ("logo.png", io.BytesIO(b"\x89PNG" + b"0" * 32), "image/png")},
        )
        assert created.status_code == 201
        body = created.json()
        assert body["key"] == TEST_SLOT
        assert body["url"].startswith("https://")
        assert f"landing/{TEST_SLOT}" in uploaded

        listed = client.get("/api/v1/media")
        assert listed.status_code == 200
        keys = [item["key"] for item in listed.json()["items"]]
        assert TEST_SLOT in keys

        removed = client.delete(f"/api/v1/media/{TEST_SLOT}")
        assert removed.status_code == 200
        assert f"landing/{TEST_SLOT}" not in uploaded

        listed_again = client.get("/api/v1/media")
        assert TEST_SLOT not in [i["key"] for i in listed_again.json()["items"]]
    finally:
        # Delete ONLY this test's rows — never the whole section, or real
        # admin uploads mapped in media.assets would be wiped.
        with SessionLocal() as session:
            session.execute(
                delete(SiteContent).where(
                    SiteContent.section == "media.assets",
                    SiteContent.key == TEST_SLOT,
                )
            )
            session.commit()


@needs_db
def test_media_standalone_upload(monkeypatch):
    _mock_storage(monkeypatch)
    key = ""
    try:
        created = client.post(
            "/api/v1/media",
            files={"file": ("clip.mp4", io.BytesIO(b"ftyp" + b"0" * 32), "video/mp4")},
        )
        assert created.status_code == 201
        assert created.json()["kind"] == "video"
        key = created.json()["key"]
        assert client.delete(f"/api/v1/media/{key}").status_code == 200
    finally:
        if key:
            with SessionLocal() as session:
                session.execute(
                    delete(SiteContent).where(
                        SiteContent.section == "media.assets",
                        SiteContent.key == key,
                    )
                )
                session.commit()
