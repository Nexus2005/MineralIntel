"""Ingestion API tests: job listing, validation, and the duplicate-run guard.

These never trigger a real network fetch: the guard is checked before the
background thread starts, so a 409 is asserted by planting an active job row.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.core.db import SessionLocal, engine
from app.main import app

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
        {"query": "", "limit": 10},
        {"query": "lithium", "limit": 0},
        {"query": "lithium", "limit": 9999},
    ],
)
def test_run_validation_rejects_bad_input(payload):
    response = client.post("/api/v1/ingestion/run", json=payload)
    assert response.status_code == 422


def test_run_rejects_duplicate_active_job():
    """A queued/running job with the same key must block a second identical run."""
    from app.api.v1.ingestion import RunRequest
    from app.models import IngestionJob, Source
    from app.repositories.documents import get_or_create_source
    from app.services.ingestion.openalex import OpenAlexConnector

    payload = RunRequest(query="pytest duplicate guard", limit=3)
    connector = OpenAlexConnector(
        query=payload.query,
        api_key=settings.openalex_api_key,
        country_code=None,
        contact_email=settings.contact_email,
    )
    idempotency_key = f"openalex:{connector.build_filter()}:{payload.limit}"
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