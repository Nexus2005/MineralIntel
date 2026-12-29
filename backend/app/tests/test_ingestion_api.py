"""Ingestion API tests: job listing, validation, and the duplicate-run guard.

These never trigger a real network fetch: the guard is checked before the
background thread starts, so a 409 is asserted by planting an active job row.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.core.db import SessionLocal, engine
from app.main import app
from app.services.ingestion.registry import SOURCE_KEYS

client = TestClient(app)


@pytest.fixture(autouse=True)
def require_database():
    try:
        with engine.connect() as connection:
            connection.execute(select(1))
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no reachable database: {type(exc).__name__}")


def test_jobs_endpoint_returns_items():
    response = client.get("/api/v1/ingestion/jobs", params={"limit": 5})
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["items"], list)
    assert len(body["items"]) <= 5
    if body["items"]:
        job = body["items"][0]
        # Counters must be present so the UI never has to invent them.
        for key in (
            "id",
            "status",
            "records_fetched",
            "records_created",
            "records_failed",
            "created_at",
        ):
            assert key in job


def test_jobs_limit_is_bounded():
    assert client.get("/api/v1/ingestion/jobs", params={"limit": 0}).status_code == 422
    assert client.get("/api/v1/ingestion/jobs", params={"limit": 500}).status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {"source": "openalex", "query": "lithium", "limit": 0},
        {"source": "openalex", "query": "lithium", "limit": 9999},
        {"source": "openalex", "query": "lithium", "limit": 10, "pages": 0},
    ],
)
def test_run_validation_rejects_bad_input(payload):
    # Pydantic rejects these before any dispatch or network access.
    response = client.post("/api/v1/ingestion/run", json=payload)
    assert response.status_code == 422


def test_run_request_model_admits_every_registered_source():
    """Every registry key must survive request validation without special-casing."""
    from app.api.v1.ingestion import RunRequest

    for source_key in SOURCE_KEYS:
        request = RunRequest(source=source_key, query="lithium", limit=2, pages=1)
        assert request.source == source_key


def test_run_rejects_unknown_source_before_any_dispatch():
    response = client.post(
        "/api/v1/ingestion/run",
        json={"source": "not-a-source", "query": "lithium", "limit": 5},
    )
    assert response.status_code == 404
    assert "not-a-source" in response.json()["detail"]


def test_run_refuses_unbounded_arxiv(monkeypatch):
    """arXiv without a query or categories is refused 422 - before any fetch."""
    monkeypatch.setattr(settings, "arxiv_categories", "")
    response = client.post(
        "/api/v1/ingestion/run", json={"source": "arxiv", "query": "", "limit": 5}
    )
    assert response.status_code == 422
    assert "arXiv" in response.json()["detail"]


def test_sources_endpoint_lists_every_source_with_status_and_notes():
    """The sources listing is the UI's source of truth: items + notes, no secrets."""
    response = client.get("/api/v1/ingestion/sources")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["notes"], list) and body["notes"]
    items = body["items"]
    assert {row["key"] for row in items} == set(SOURCE_KEYS)
    for row in items:
        assert isinstance(row["configured"], bool)
        assert row["label"] and row["note"]
        assert row["document_type"] and row["env_vars"] is not None
        if not row["configured"]:
            # An unconfigured row must name the variable to set; it must never
            # carry the credential value itself.
            assert row["detail"]
            assert not any(str(v) in json.dumps(row) for v in (settings.openalex_api_key or "", settings.kaggle_api_token or "") if v)


def test_run_rejects_duplicate_active_job():
    """A queued/running job with the same key must block a second identical run."""
    from app.api.v1.ingestion import RunRequest
    from app.models import IngestionJob, Source
    from app.repositories.documents import get_or_create_source
    from app.services.ingestion.openalex import OpenAlexConnector

    payload = RunRequest(source="openalex", query="pytest duplicate guard", limit=3, pages=1)
    connector = OpenAlexConnector(
        query=payload.query,
        api_key=settings.openalex_api_key,
        country_code=None,
        contact_email=settings.contact_email,
    )
    idempotency_key = f"openalex:{connector.build_filter()}:{payload.limit}:{payload.pages}"
    connector.close()

    with SessionLocal() as session:
        existing = session.scalar(
            select(IngestionJob).where(IngestionJob.idempotency_key == idempotency_key)
        )
        if existing is not None:
            session.delete(existing)
            session.commit()

        source, _ = get_or_create_source(
            session,
            name=f"pytest-guard-{uuid.uuid4().hex[:6]}",
            base_url="https://example.invalid",
            source_type="api",
            access_method="REST",
            config={},
        )
        job = IngestionJob(
            source_id=source.id,
            status="running",
            started_at=datetime.now(timezone.utc),
            idempotency_key=idempotency_key,
        )
        session.add(job)
        session.commit()
        source_id = source.id

    try:
        response = client.post(
            "/api/v1/ingestion/run",
            json={"query": payload.query, "limit": payload.limit},
        )
        assert response.status_code == 409
        assert "already" in response.json()["detail"].lower()
    finally:
        with SessionLocal() as session:
            source = session.get(Source, source_id)
            if source is not None:
                session.delete(source)
                session.commit()


def test_run_requires_api_key(monkeypatch):
    monkeypatch.setattr(settings, "openalex_api_key", "")
    response = client.post(
        "/api/v1/ingestion/run", json={"query": "lithium extraction", "limit": 5}
    )
    assert response.status_code == 503
    assert "OPENALEX_API_KEY" in response.json()["detail"]