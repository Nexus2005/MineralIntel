"""Read API tests: search, document detail, sources, metrics.

These exercise real endpoints against the test database. Seeded rows are unique per
run and cleaned up, so the module is safe to run repeatedly against a shared DB.
"""

from __future__ import annotations

import datetime
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.db import SessionLocal, engine
from app.main import app
from app.models import Source
from app.services.ingestion.base import FetchPage, MappedRecord
from app.services.ingestion.runner import IngestionRunner

client = TestClient(app)

API_SOURCE = f"pytest-api-{uuid.uuid4().hex[:8]}"


@pytest.fixture(scope="module", autouse=True)
def seeded_documents():
    try:
        with engine.connect() as connection:
            connection.execute(select(1))
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no reachable database: {type(exc).__name__}")

    class _Connector:
        name = API_SOURCE
        base_url = "https://example.invalid"
        source_type = "api"
        access_method = "REST"

        def __init__(self, records):
            self.records = records

        def fetch_page(self, *, cursor, limit):
            return FetchPage(records=self.records, next_cursor=None)

        def map_record(self, record):
            # raw_metadata is a JSONB column: only JSON-native values may go in it.
            # The real OpenAlex connector guarantees this because upstream JSON is
            # stored verbatim; this fixture emulates that by stringifying the date.
            upstream = dict(record)
            if isinstance(upstream.get("publication_date"), datetime.date):
                upstream["publication_date"] = upstream["publication_date"].isoformat()
            return MappedRecord(
                source_record_id=record["id"],
                values={
                    "document_type": "paper",
                    "title": record["title"],
                    "abstract": record.get("abstract"),
                    "publication_date": record.get("publication_date"),
                    "source_url": f"https://example.invalid/{record['id']}",
                    "raw_metadata": {"upstream": upstream},
                },
            )

    records = [
        {
            "id": "doc-fts-a",
            "title": "Ultrasound-assisted extraction of lithium from Spodumene",
            "abstract": "A novel extraction method improving lithium recovery yield.",
            "publication_date": datetime.date(2024, 3, 1),
        },
        {
            "id": "doc-fts-b",
            "title": "Cobalt recycling pathways in India",
            "abstract": "Assessment of cobalt recovery from battery waste streams.",
            "publication_date": datetime.date(2025, 7, 15),
        },
    ]
    with SessionLocal() as session:
        runner = IngestionRunner(session, _Connector(records))
        result = runner.run(config={"pytest": "api"})
        assert result.status == "succeeded", result.summary
    yield
    with SessionLocal() as session:
        source = session.scalar(select(Source).where(Source.name == API_SOURCE))
        if source is not None:
            session.delete(source)
            session.commit()


def test_search_finds_seeded_record_by_keyword():
    response = client.get("/api/v1/search", params={"q": "spodumene lithium"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert any("Spodumene" in item["title"] for item in body["items"])


def test_search_returns_results_only_from_matching_query():
    response = client.get("/api/v1/search", params={"q": "cobalt recycling"})
    body = response.json()
    assert body["total"] >= 1
    assert all("cobalt" in (item["title"] + (item["abstract"] or "")).lower() for item in body["items"])


def test_document_type_filter():
    response = client.get("/api/v1/search", params={"document_type": "paper", "q": "lithium"})
    assert response.status_code == 200
    assert all(item["document_type"] == "paper" for item in response.json()["items"])


def test_document_detail_404_for_unknown_id():
    response = client.get(f"/api/v1/documents/{uuid.uuid4()}")
    assert response.status_code == 404


def test_document_detail_returns_provenance():
    # Scope to this module's source: the shared dev DB also holds real OpenAlex
    # records that legitimately match the same keywords.
    search_response = client.get(
        "/api/v1/search", params={"q": "spodumene", "source": API_SOURCE}
    )
    items = search_response.json()["items"]
    assert items, "seeded record not found in scoped search"
    document_id = items[0]["id"]
    response = client.get(f"/api/v1/documents/{document_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["source"]["name"] == API_SOURCE
    assert body["source_url"].startswith("https://example.invalid/")
    assert "raw_metadata" in body


def test_sources_lists_the_api_source_with_job_status():
    response = client.get("/api/v1/sources")
    assert response.status_code == 200
    items = response.json()["items"]
    source = next(s for s in items if s["name"] == API_SOURCE)
    assert source["document_count"] >= 2
    assert source["last_job"]["status"] == "succeeded"


def test_metrics_counts_are_consistent_with_search():
    metrics_response = client.get("/api/v1/metrics")
    search_response = client.get("/api/v1/search", params={"q": "lithium"})
    assert metrics_response.status_code == 200
    assert metrics_response.json()["documents_total"] >= search_response.json()["total"]


def test_search_rejects_invalid_sort_key():
    response = client.get("/api/v1/search", params={"sort": "DROP TABLE"})
    assert response.status_code == 422
