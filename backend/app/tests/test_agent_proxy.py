"""Agent client + proxy tests.

Uses httpx.MockTransport so no live Intelligent Layer is required. The proxy
tests patch the client module's coroutines to assert pass-through and the
typed error mapping.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import intelligent_layer as il
from app.services.intelligent_layer import client as il_client

client = TestClient(app)

HEALTH_BODY = {"status": "up", "env": "development"}


def _transport(handler) -> httpx.MockTransport:
    return httpx.MockTransport(handler)


async def test_client_health_success():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/health"
        return httpx.Response(200, json=HEALTH_BODY)

    original = il_client.httpx.AsyncClient

    class PatchedClient(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = _transport(handler)
            super().__init__(*args, **kwargs)

    il_client.httpx.AsyncClient = PatchedClient  # type: ignore[misc]
    try:
        body = await il_client.health()
    finally:
        il_client.httpx.AsyncClient = original  # type: ignore[misc]
    assert body == HEALTH_BODY


async def test_client_health_unreachable():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    original = il_client.httpx.AsyncClient

    class PatchedClient(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = _transport(handler)
            super().__init__(*args, **kwargs)

    il_client.httpx.AsyncClient = PatchedClient  # type: ignore[misc]
    try:
        with pytest.raises(il.IntelligentLayerUnreachableError):
            await il_client.health()
    finally:
        il_client.httpx.AsyncClient = original  # type: ignore[misc]


def test_proxy_health_success(monkeypatch):
    async def fake_health() -> dict[str, Any]:
        return dict(HEALTH_BODY)

    monkeypatch.setattr(il, "health", fake_health)
    response = client.get("/api/v1/agent/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "up"
    assert body["reachable"] is True
    assert body["_via"] == "intelligent_layer"


def test_proxy_health_unreachable_503(monkeypatch):
    async def fake_health() -> dict[str, Any]:
        raise il.IntelligentLayerUnreachableError(
            "Intelligent Layer is unreachable",
            detail="ConnectError: connection refused",
        )

    monkeypatch.setattr(il, "health", fake_health)
    response = client.get("/api/v1/agent/health")
    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "intelligent_layer_unreachable"
    assert "connection refused" in body["error"]["detail"]


def test_proxy_patterns_passes_query(monkeypatch):
    captured: dict[str, Any] = {}

    async def fake_list(status, limit, offset):
        captured.update({"status": status, "limit": limit, "offset": offset})
        return {
            "status_filter": status,
            "count": 0,
            "items": [],
        }

    monkeypatch.setattr(il, "list_patterns", fake_list)
    response = client.get(
        "/api/v1/agent/patterns?status=pending&limit=10&offset=5"
    )
    assert response.status_code == 200
    assert captured == {"status": "pending", "limit": 10, "offset": 5}
    assert response.json()["_via"] == "intelligent_layer"


def test_proxy_patch_pattern_passes_body(monkeypatch):
    captured: dict[str, Any] = {}

    async def fake_update(id: str, status: str):
        captured.update({"id": id, "status": status})
        return {
            "id": id,
            "status": status,
            "source_count": 2,
        }

    monkeypatch.setattr(il, "update_pattern", fake_update)
    response = client.patch(
        "/api/v1/agent/patterns/abc-123",
        json={"status": "verified"},
    )
    assert response.status_code == 200
    assert captured == {"id": "abc-123", "status": "verified"}
    body = response.json()
    assert body["status"] == "verified"
    assert body["_via"] == "intelligent_layer"
