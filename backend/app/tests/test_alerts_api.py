"""Alerts API tests.

The behaviour under test is the *honesty contract*, not just CRUD:

* an alert that could never evaluate is rejected instead of stored;
* ``last_checked_at`` is absent until a request actually evaluates the alert;
* ``scheduling_active`` is false everywhere, because no scheduler exists.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.db import SessionLocal, engine
from app.main import app
from app.models import Alert, Document, DocumentEntity, Entity, Source
from app.repositories import entities as entities_repo

client = TestClient(app)

MINERAL_NAME = "AlertProbeMineral"
SRC_NAME = f"pytest-alerts-{uuid.uuid4().hex[:8]}"
KEYWORD = f"alertprobekeyword{uuid.uuid4().hex[:6]}"


@pytest.fixture(scope="module", autouse=True)
def seeded_alert_corpus():
    try:
        with engine.connect() as connection:
            connection.execute(select(1))
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no reachable database: {type(exc).__name__}")

    session = SessionLocal()
    source = Source(
        name=SRC_NAME,
        base_url="https://example.invalid",
        source_type="api",
        access_method="REST",
    )
    try:
        session.add(source)
        session.flush()
        document = Document(
            source_id=source.id,
            source_record_id="alert-doc-a",
            document_type="paper",
            title=f"{MINERAL_NAME} recovery from spent catalysts",
            abstract=f"Study covering {MINERAL_NAME} recovery, indexed under {KEYWORD}.",
        )
        session.add(document)
        session.commit()

        mineral, _ = entities_repo.get_or_create_entity(
            session, entity_type="mineral", canonical_name=MINERAL_NAME
        )
        session.add(
            DocumentEntity(
                document_id=document.id,
                entity_id=mineral.id,
                mention_type="explicit",
                extraction_method="dictionary",
                evidence_text=MINERAL_NAME,
                evidence_location="title",
                review_status="auto",
                confidence=0.95,
            )
        )
        session.commit()
        yield {"mineral_id": str(mineral.id), "document_id": str(document.id)}
    finally:
        session.execute(delete(Alert).where(Alert.name.like("pytest-alert-%")))
        session.execute(
            delete(DocumentEntity).where(
                DocumentEntity.document_id.in_(
                    select(Document.id).where(Document.source_id == source.id)
                )
            )
        )
        session.execute(delete(Document).where(Document.source_id == source.id))
        session.execute(delete(Entity).where(Entity.canonical_name == MINERAL_NAME))
        session.execute(delete(Source).where(Source.name == SRC_NAME))
        session.commit()
        session.close()


@pytest.fixture()
def query_alert():
    """A text-backed alert, removed after the test that created it."""
    response = client.post(
        "/api/v1/alerts",
        json={
            "name": f"pytest-alert-query-{uuid.uuid4().hex[:6]}",
            "alert_type": "query",
            "query": KEYWORD,
            "document_types": ["paper"],
            "frequency": "manual",
            "enabled": True,
        },
    )
    assert response.status_code == 201
    body = response.json()
    yield body
    client.delete(f"/api/v1/alerts/{body['id']}")


def test_new_alert_has_never_been_checked(query_alert):
    """Nothing may look like it has been monitored before it actually was."""
    assert query_alert["last_checked_at"] is None
    assert query_alert["scheduling_active"] is False
    assert "no scheduler" in query_alert["note"].lower()


def test_listing_alerts_states_that_nothing_is_scheduled():
    body = client.get("/api/v1/alerts").json()
    assert body["scheduling_active"] is False
    assert body["total"] == len(body["items"])
    assert any("no scheduler" in note.lower() for note in body["notes"])


def test_check_runs_the_match_and_timestamps_the_evaluation(query_alert):
    response = client.post(f"/api/v1/alerts/{query_alert['id']}/check")
    assert response.status_code == 200
    body = response.json()
    assert body["last_checked_at"] is not None
    assert body["match_count"] >= 1
    assert body["preview"], "the seeded record matches this query"
    assert body["preview"][0]["reason"]
    assert body["scheduling_active"] is False


def test_entity_alert_matches_through_the_evidence_links(seeded_alert_corpus):
    created = client.post(
        "/api/v1/alerts",
        json={
            "name": f"pytest-alert-entity-{uuid.uuid4().hex[:6]}",
            "alert_type": "mineral",
            "entity_id": seeded_alert_corpus["mineral_id"],
            "frequency": "weekly",
            "enabled": True,
        },
    )
    assert created.status_code == 201
    alert = created.json()
    try:
        checked = client.post(f"/api/v1/alerts/{alert['id']}/check").json()
        assert checked["match_count"] >= 1
        assert checked["entity_name"] == MINERAL_NAME
        # The reason quotes the stored span, so a match is never asserted bare.
        assert "stored evidence" in checked["preview"][0]["reason"]
    finally:
        client.delete(f"/api/v1/alerts/{alert['id']}")


def test_query_alert_without_a_query_is_rejected():
    response = client.post(
        "/api/v1/alerts",
        json={"name": "pytest-alert-empty", "alert_type": "query", "query": "   "},
    )
    assert response.status_code == 422


def test_entity_alert_of_the_wrong_entity_type_is_rejected(seeded_alert_corpus):
    response = client.post(
        "/api/v1/alerts",
        json={
            "name": "pytest-alert-wrong-type",
            "alert_type": "technology",
            "entity_id": seeded_alert_corpus["mineral_id"],
        },
    )
    assert response.status_code == 422
    assert "expects a 'technology' entity" in response.json()["detail"]


def test_entity_alert_with_an_unknown_entity_is_rejected():
    response = client.post(
        "/api/v1/alerts",
        json={
            "name": "pytest-alert-missing-entity",
            "alert_type": "mineral",
            "entity_id": str(uuid.uuid4()),
        },
    )
    assert response.status_code == 422


def test_alert_can_be_disabled_edited_and_deleted(query_alert):
    patched = client.patch(
        f"/api/v1/alerts/{query_alert['id']}",
        json={"enabled": False, "frequency": "daily"},
    )
    assert patched.status_code == 200
    body = patched.json()
    assert body["enabled"] is False
    assert body["frequency"] == "daily"
    # A disabled alert still reports its live count, but shows no preview rows.
    assert body["preview"] == []
    assert client.post(f"/api/v1/alerts/{query_alert['id']}/check").status_code == 409
    assert client.delete(f"/api/v1/alerts/{query_alert['id']}").json()["deleted"] is True
    assert client.get(f"/api/v1/alerts/{query_alert['id']}").status_code == 404


def test_unknown_alert_operations_return_404():
    missing = uuid.uuid4()
    assert client.get(f"/api/v1/alerts/{missing}").status_code == 404
    patch_response = client.patch(
        f"/api/v1/alerts/{missing}", json={"name": "unknown-alert-probe"}
    )
    assert patch_response.status_code == 404
    assert client.delete(f"/api/v1/alerts/{missing}").status_code == 404


def test_alert_name_length_is_validated():
    response = client.post(
        "/api/v1/alerts",
        json={"name": "x", "alert_type": "query", "query": "lithium"},
    )
    assert response.status_code == 422

