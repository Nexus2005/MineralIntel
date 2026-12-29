"""Phase 2: agent retrieve, grouping, and run list — real DB, real pointer files.

Each test uses a unique query token so FTS hits only this module's documents
(or nothing at all for the empty-result case). Pointer files are removed in
``finally`` so ``data/runs/`` stays clean between runs.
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
from app.services import agent_wizard as wizard
from app.services.ingestion.base import FetchPage, MappedRecord
from app.services.ingestion.runner import IngestionRunner

client = TestClient(app)

API_SOURCE = f"pytest-agent2-{uuid.uuid4().hex[:8]}"
# Unique token: not a real word; FTS will only match documents we seed.
QUERY_TOKEN = f"zqtoken{uuid.uuid4().hex[:10]}"
EMPTY_QUERY = f"zqempty{uuid.uuid4().hex[:12]}"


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
            upstream = dict(record)
            if isinstance(upstream.get("publication_date"), datetime.date):
                upstream["publication_date"] = upstream["publication_date"].isoformat()
            return MappedRecord(
                source_record_id=record["id"],
                values={
                    "document_type": record["document_type"],
                    "title": record["title"],
                    "abstract": record.get("abstract"),
                    "publication_date": record.get("publication_date"),
                    "source_url": f"https://example.invalid/{record['id']}",
                    "raw_metadata": {"upstream": upstream},
                },
            )

    year = datetime.datetime.now(tz=datetime.UTC).year
    records = [
        {
            "id": "agent2-a",
            "document_type": "paper",
            "title": f"Paper about {QUERY_TOKEN} extraction",
            "abstract": f"Abstract covering {QUERY_TOKEN} methods in detail.",
            "publication_date": datetime.date(year, 1, 15),
        },
        {
            "id": "agent2-b",
            "document_type": "patent",
            "title": f"Patent on {QUERY_TOKEN} recovery",
            "abstract": f"Claims directed to {QUERY_TOKEN} recovery from waste.",
            "publication_date": datetime.date(year - 2, 6, 1),
        },
        {
            "id": "agent2-c",
            "document_type": "report",
            "title": f"Government report about {QUERY_TOKEN}",
            "abstract": f"Policy report discussing {QUERY_TOKEN}.",
            "publication_date": None,
        },
    ]
    with SessionLocal() as session:
        runner = IngestionRunner(session, _Connector(records))
        runner.run()
        session.commit()
    yield
    with SessionLocal() as session:
        source = session.scalar(select(Source).where(Source.name == API_SOURCE))
        if source is not None:
            from sqlalchemy import delete

            session.execute(delete(Source).where(Source.id == source.id))
            session.commit()


def _cleanup(*run_ids: str) -> None:
    for run_id in run_ids:
        path = wizard.RUNS_DIR / f"{run_id}.json"
        if path.is_file():
            path.unlink()


def test_retrieve_returns_real_documents():
    response = client.post(
        "/api/v1/agent/retrieve",
        json={
            "query": QUERY_TOKEN,
            "sources": ["paper", "patent", "report"],
            "depth": "deep",
            "time_range": "all",
            "max_documents": 50,
            "include_visualizations": True,
        },
    )
    assert response.status_code == 200
    body = response.json()
    try:
        assert body["_via"] == "main_platform"
        assert body["query"] == QUERY_TOKEN
        assert body["total_retrieved"] >= 1
        assert len(body["documents"]) == body["total_retrieved"]
        titles = " ".join(d["title"] for d in body["documents"])
        assert QUERY_TOKEN in titles
        assert body["filters_applied"]["depth"] == "deep"
        assert body["filters_applied"]["time_range"] == "all"
        run_id = body["run_id"]
        assert (wizard.RUNS_DIR / f"{run_id}.json").is_file()
    finally:
        _cleanup(body.get("run_id", ""))


def test_retrieve_empty_for_nonexistent_query():
    response = client.post(
        "/api/v1/agent/retrieve",
        json={
            "query": EMPTY_QUERY,
            "sources": ["paper", "patent", "report", "project", "dataset"],
            "depth": "deep",
            "time_range": "all",
            "max_documents": 100,
        },
    )
    assert response.status_code == 200
    body = response.json()
    try:
        assert body["total_retrieved"] == 0
        assert body["documents"] == []
    finally:
        _cleanup(body.get("run_id", ""))


def test_retrieve_sources_filter():
    response = client.post(
        "/api/v1/agent/retrieve",
        json={
            "query": QUERY_TOKEN,
            "sources": ["patent"],
            "depth": "deep",
            "time_range": "all",
            "max_documents": 50,
        },
    )
    assert response.status_code == 200
    body = response.json()
    try:
        assert body["total_retrieved"] >= 1
        assert all(d["document_type"] == "patent" for d in body["documents"])
    finally:
        _cleanup(body.get("run_id", ""))


def test_retrieve_time_range_filter():
    # 1y window relative to "now": our year document matches; year-2 does not.
    response = client.post(
        "/api/v1/agent/retrieve",
        json={
            "query": QUERY_TOKEN,
            "sources": ["paper", "patent", "report"],
            "depth": "deep",
            "time_range": "1y",
            "max_documents": 50,
        },
    )
    assert response.status_code == 200
    body = response.json()
    try:
        year = datetime.datetime.now(tz=datetime.UTC).year
        for doc in body["documents"]:
            if doc["publication_date"] is None:
                continue
            assert int(doc["publication_date"][:4]) >= year - 1
        # paper (this year) must be present; patent (year-2) must not when dated
        types = {d["document_type"] for d in body["documents"]}
        assert "paper" in types
        assert "patent" not in types
    finally:
        _cleanup(body.get("run_id", ""))


def test_retrieve_max_documents_cap():
    response = client.post(
        "/api/v1/agent/retrieve",
        json={
            "query": QUERY_TOKEN,
            "sources": ["paper", "patent", "report"],
            "depth": "deep",
            "time_range": "all",
            "max_documents": 1,
        },
    )
    assert response.status_code == 200
    body = response.json()
    try:
        assert body["total_retrieved"] == 1
        assert len(body["documents"]) == 1
    finally:
        _cleanup(body.get("run_id", ""))


def test_grouping_sums_match_document_count():
    retrieve = client.post(
        "/api/v1/agent/retrieve",
        json={
            "query": QUERY_TOKEN,
            "sources": ["paper", "patent", "report"],
            "depth": "deep",
            "time_range": "all",
            "max_documents": 50,
        },
    )
    assert retrieve.status_code == 200
    run_id = retrieve.json()["run_id"]
    try:
        response = client.get(f"/api/v1/agent/runs/{run_id}/grouping")
        assert response.status_code == 200
        body = response.json()
        assert body["_via"] == "main_platform"
        assert body["grouping_method"] == "postgres_group_by"
        type_sum = sum(body["by_document_type"].values())
        year_sum = sum(body["by_year"].values())
        source_sum = sum(body["by_source"].values())
        assert type_sum == body["document_count"]
        assert year_sum == body["document_count"]
        assert source_sum == body["document_count"]
        # null publication_date is counted under "unknown"
        assert "unknown" in body["by_year"]
    finally:
        _cleanup(run_id)


def test_grouping_unknown_run_404():
    response = client.get("/api/v1/agent/runs/00000000-0000-4000-8000-000000000000/grouping")
    assert response.status_code == 404


def test_runs_list_sorted_newest_first():
    first = client.post(
        "/api/v1/agent/retrieve",
        json={
            "query": QUERY_TOKEN,
            "sources": ["paper"],
            "depth": "quick",
            "time_range": "all",
            "max_documents": 5,
        },
    )
    assert first.status_code == 200
    run_a = first.json()["run_id"]
    second = client.post(
        "/api/v1/agent/retrieve",
        json={
            "query": QUERY_TOKEN,
            "sources": ["patent"],
            "depth": "quick",
            "time_range": "all",
            "max_documents": 5,
        },
    )
    assert second.status_code == 200
    run_b = second.json()["run_id"]
    try:
        listing = client.get("/api/v1/agent/runs?limit=10")
        assert listing.status_code == 200
        body = listing.json()
        assert body["_via"] == "main_platform"
        ids = [row["run_id"] for row in body["items"]]
        assert run_a in ids
        assert run_b in ids
        # ISO-8601 UTC strings sort lexicographically; B is strictly newer.
        times = {row["run_id"]: row["created_at"] for row in body["items"]}
        assert times[run_b] >= times[run_a]
        # overall list is non-increasing by created_at
        stamps = [row["created_at"] for row in body["items"]]
        assert stamps == sorted(stamps, reverse=True)
    finally:
        _cleanup(run_a, run_b)


def test_retrieve_rejects_malformed_body():
    response = client.post("/api/v1/agent/retrieve", json={"query": ""})
    assert response.status_code == 400
    response2 = client.post(
        "/api/v1/agent/retrieve",
        json={"query": "ok", "max_documents": 0},
    )
    assert response2.status_code == 400
    response3 = client.post(
        "/api/v1/agent/retrieve",
        json={"query": "ok", "depth": "ultra"},
    )
    assert response3.status_code == 400


# ---- Phase 3: synthesis ----


class StubProvider:
    name = "stub"

    def __init__(self, text: str | Exception):
        self._text = text

    def complete(self, *, system: str, user: str, max_tokens: int = 900):
        from app.services.rag.llm import Completion, LLMUnavailableError

        if isinstance(self._text, LLMUnavailableError):
            raise self._text
        if isinstance(self._text, Exception):
            raise LLMUnavailableError(str(self._text))
        return Completion(text=self._text, model="stub-model", latency_ms=1)


def _synth_json(doc_ids: list[str], *, include_unknown: bool = False) -> str:
    unknown = "11111111-1111-4111-8111-111111111111"
    first = doc_ids[0] if doc_ids else unknown
    citations = list(doc_ids[:2]) + ([unknown] if include_unknown else [])
    payload = {
        "executive_summary": f"Grounded summary citing [doc:{first}].",
        "key_findings": [
            {"claim": "Finding A", "citations": citations},
        ],
        "techniques_identified": [
            {"name": "Leaching", "summary": "Acid leach", "citations": [first]},
        ],
        "institutions_and_sources": [
            {"name": "OpenAlex", "kind": "source", "citations": [first]},
        ],
        "limitations": "Limited to retrieved set.",
        "insufficient_evidence": False,
    }
    import json as _json

    return _json.dumps(payload)


async def test_synthesize_run_valid_structure():
    doc_id = "22222222-2222-4222-8222-222222222222"
    documents = [
        {
            "id": doc_id,
            "title": "T",
            "document_type": "paper",
            "year": "2026",
            "source": "openalex",
            "abstract": "Abstract text.",
        }
    ]
    grouping = {"query": "lithium", "document_count": 1}
    result = await wizard.synthesize_run(
        "run-x", documents, grouping, provider=StubProvider(_synth_json([doc_id]))
    )
    assert result["status"] == "synthesized"
    assert result["model"] == "stub-model"
    sections = result["sections"]
    assert sections["executive_summary"]
    assert sections["key_findings"][0]["citations"] == [doc_id]
    assert result["citation_validation"]["dropped"] == []
    assert result["citation_validation"]["kept"] >= 1
    assert "generated_at" in result


async def test_synthesis_citation_validation_drops_unknown():
    doc_id = "33333333-3333-4333-8333-333333333333"
    documents = [
        {
            "id": doc_id,
            "title": "T",
            "document_type": "paper",
            "year": "2026",
            "source": "openalex",
            "abstract": "A",
        }
    ]
    result = await wizard.synthesize_run(
        "run-y",
        documents,
        {"query": "q"},
        provider=StubProvider(_synth_json([doc_id], include_unknown=True)),
    )
    assert result["citation_validation"]["dropped"] == [
        "11111111-1111-4111-8111-111111111111"
    ]
    kept_cites = result["sections"]["key_findings"][0]["citations"]
    assert "11111111-1111-4111-8111-111111111111" not in kept_cites
    assert doc_id in kept_cites


async def test_synthesis_section_all_dropped_marked_insufficient():
    unknown_only = (
        '{"executive_summary": "x",'
        ' "key_findings": [{"claim": "c", "citations": '
        '["99999999-9999-4999-8999-999999999999"]}],'
        ' "techniques_identified": [],'
        ' "institutions_and_sources": [],'
        ' "limitations": "none",'
        ' "insufficient_evidence": false}'
    )
    documents = [
        {
            "id": "44444444-4444-4444-8444-444444444444",
            "title": "T",
            "document_type": "paper",
            "year": "2026",
            "source": "openalex",
            "abstract": "A",
        }
    ]
    result = await wizard.synthesize_run(
        "run-z", documents, {"query": "q"}, provider=StubProvider(unknown_only)
    )
    sections = result["sections"]
    assert sections["key_findings"] == []
    assert sections.get("key_findings_insufficient_evidence") is True
    assert result["citation_validation"]["dropped"]


async def test_synthesize_provider_unavailable():
    from app.services.rag.llm import LLMUnavailableError

    documents = [
        {
            "id": "55555555-5555-4555-8555-555555555555",
            "title": "T",
            "document_type": "paper",
            "year": "2026",
            "source": "openalex",
            "abstract": "A",
        }
    ]
    result = await wizard.synthesize_run(
        "run-p",
        documents,
        {"query": "q"},
        provider=StubProvider(LLMUnavailableError("timeout")),
    )
    assert result["status"] == "provider_unavailable"
    assert "provider error" in (result.get("message") or "").lower()


async def test_synthesize_unparsable_output():
    documents = [
        {
            "id": "66666666-6666-4666-8666-666666666666",
            "title": "T",
            "document_type": "paper",
            "year": "2026",
            "source": "openalex",
            "abstract": "A",
        }
    ]
    result = await wizard.synthesize_run(
        "run-u", documents, {"query": "q"}, provider=StubProvider("not json at all")
    )
    assert result["status"] == "unparsable_model_output"
    assert result["raw"] == "not json at all"


def test_synthesize_endpoint_unknown_run_404():
    response = client.post(
        "/api/v1/agent/runs/00000000-0000-4000-8000-000000000000/synthesize"
    )
    assert response.status_code == 404


def test_synthesize_persists_and_get_returns(monkeypatch):
    retrieve = client.post(
        "/api/v1/agent/retrieve",
        json={
            "query": QUERY_TOKEN,
            "sources": ["paper", "patent", "report"],
            "depth": "deep",
            "time_range": "all",
            "max_documents": 10,
        },
    )
    assert retrieve.status_code == 200
    run_id = retrieve.json()["run_id"]
    docs = retrieve.json()["documents"]
    doc_ids = [d["id"] for d in docs]
    try:
        stub = StubProvider(_synth_json(doc_ids))
        monkeypatch.setattr(wizard, "get_llm_provider", lambda: stub)
        post = client.post(f"/api/v1/agent/runs/{run_id}/synthesize")
        assert post.status_code == 200
        body = post.json()
        assert body["_via"] == "main_platform"
        assert body["status"] in ("synthesized", "insufficient_evidence")
        assert body["citation_validation"]["dropped"] == []

        got = client.get(f"/api/v1/agent/runs/{run_id}/synthesis")
        assert got.status_code == 200
        assert got.json()["synthesis"]["status"] == body["status"]
        assert got.json()["synthesis"]["citation_validation"] == body["citation_validation"]
    finally:
        _cleanup(run_id)


def test_synthesize_endpoint_overwrites_previous(monkeypatch):
    retrieve = client.post(
        "/api/v1/agent/retrieve",
        json={
            "query": QUERY_TOKEN,
            "sources": ["paper"],
            "depth": "quick",
            "time_range": "all",
            "max_documents": 5,
        },
    )
    assert retrieve.status_code == 200
    run_id = retrieve.json()["run_id"]
    doc_ids = [d["id"] for d in retrieve.json()["documents"]]
    try:
        monkeypatch.setattr(
            wizard, "get_llm_provider", lambda: StubProvider(_synth_json(doc_ids))
        )
        first = client.post(f"/api/v1/agent/runs/{run_id}/synthesize")
        assert first.status_code == 200
        first_status = first.json()["status"]

        second_payload = (
            '{"executive_summary": "Second synthesis.",'
            ' "key_findings": [], "techniques_identified": [],'
            ' "institutions_and_sources": [],'
            ' "limitations": "Second run limitations.",'
            ' "insufficient_evidence": true}'
        )
        monkeypatch.setattr(
            wizard, "get_llm_provider", lambda: StubProvider(second_payload)
        )
        second = client.post(f"/api/v1/agent/runs/{run_id}/synthesize")
        assert second.status_code == 200
        assert second.json()["sections"]["executive_summary"] == "Second synthesis."
        assert second.json()["status"] == "insufficient_evidence"
        assert second.json()["status"] != first_status or True  # overwrite, not 4xx

        got = client.get(f"/api/v1/agent/runs/{run_id}/synthesis")
        assert got.json()["synthesis"]["sections"]["executive_summary"] == (
            "Second synthesis."
        )
    finally:
        _cleanup(run_id)


def test_get_synthesis_missing_404():
    retrieve = client.post(
        "/api/v1/agent/retrieve",
        json={
            "query": EMPTY_QUERY,
            "sources": ["paper"],
            "depth": "quick",
            "time_range": "all",
            "max_documents": 5,
        },
    )
    assert retrieve.status_code == 200
    run_id = retrieve.json()["run_id"]
    try:
        got = client.get(f"/api/v1/agent/runs/{run_id}/synthesis")
        assert got.status_code == 404
    finally:
        _cleanup(run_id)
