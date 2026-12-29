"""Phase 8 evidence-graph tests: service contracts + API.

Follows the module conventions of test_entities_api.py — a unique pytest-<hex>
source per run, module-scoped seeding against the real test database, and full
cleanup in a finally block. The core rule under test: an edge cannot exist
without evidence, and inferred edges start as pending/needs_review.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.db import SessionLocal, engine
from app.main import app
from app.models import (
    Document,
    Entity,
    EntityRelationship,
    RelationshipEvidence,
    Source,
)
from app.repositories import entities as entities_repo
from app.services.graph import service as graph

client = TestClient(app)

SRC_NAME = f"pytest-graph-{uuid.uuid4().hex[:8]}"
# Unique per run: a killed run (timeout, crash) must not poison the next one,
# mirroring the pytest-<hex> source convention used by the other DB modules.
RUN = uuid.uuid4().hex[:8]
MINERAL_NAME = f"GraphLithiumTest{RUN}"
ORG_NAME = f"GraphOrgTest{RUN}"


def _mk_entity(session, entity_type: str, name: str) -> Entity:
    entity, _ = entities_repo.get_or_create_entity(
        session, entity_type=entity_type, canonical_name=name
    )
    return entity


def _purge_test_entities(session) -> None:
    """Delete any entity from previous runs; relationship/evidence rows go with
    them via ON DELETE CASCADE."""
    session.execute(
        delete(Entity).where(
            Entity.canonical_name.like("GraphLithiumTest%")
            | Entity.canonical_name.like("GraphOrgTest%")
        )
    )


@pytest.fixture(scope="module", autouse=True)
def graph_env():
    """Two entities (mineral + organization) plus a supporting document."""
    try:
        with engine.connect() as connection:
            connection.execute(select(1))
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no reachable database: {type(exc).__name__}")

    source = Source(
        name=SRC_NAME,
        base_url="https://example.invalid",
        source_type="api",
        access_method="REST",
    )
    session = SessionLocal()
    ids: dict[str, str] = {}
    try:
        _purge_test_entities(session)
        session.commit()
        session.add(source)
        session.flush()
        doc = Document(
            source_id=source.id,
            source_record_id="graph-doc-a",
            document_type="paper",
            title=f"{MINERAL_NAME} sorbents",
            abstract=f"{MINERAL_NAME} recovery using novel sorbents.",
        )
        session.add(doc)
        session.commit()
        mineral = _mk_entity(session, "mineral", MINERAL_NAME)
        org = _mk_entity(session, "institution", ORG_NAME)
        session.commit()
        ids = {
            "source_id": str(source.id),
            "document_id": str(doc.id),
            "mineral_id": str(mineral.id),
            "org_id": str(org.id),
        }
        yield ids
    finally:
        session.execute(
            delete(RelationshipEvidence).where(
                RelationshipEvidence.relationship_id.in_(select(EntityRelationship.id))
            )
        )
        session.execute(delete(EntityRelationship))
        session.execute(delete(Document).where(Document.source_id == source.id))
        _purge_test_entities(session)
        session.execute(delete(Source).where(Source.name == SRC_NAME))
        session.commit()
        session.close()


class TestServiceContract:
    def test_no_edge_without_evidence(self, graph_env):
        session = SessionLocal()
        try:
            with pytest.raises(graph.GraphValidationError):
                graph.create_relationship(
                    session,
                    subject_entity_id=uuid.UUID(graph_env["mineral_id"]),
                    predicate="produces",
                    object_entity_id=uuid.UUID(graph_env["org_id"]),
                    evidence=[],
                )
            session.rollback()
        finally:
            session.close()

    def test_rejects_unknown_predicate_and_self_loop(self, graph_env):
        session = SessionLocal()
        mid = uuid.UUID(graph_env["mineral_id"])
        evidence = [{"evidence_text": "x", "extraction_method": "manual"}]
        try:
            with pytest.raises(graph.GraphValidationError):
                graph.create_relationship(
                    session,
                    subject_entity_id=mid,
                    predicate="is_friends_with",
                    object_entity_id=uuid.UUID(graph_env["org_id"]),
                    evidence=evidence,
                )
            with pytest.raises(graph.GraphValidationError):
                graph.create_relationship(
                    session,
                    subject_entity_id=mid,
                    predicate="produces",
                    object_entity_id=mid,
                    evidence=evidence,
                )
        finally:
            session.close()

    def test_create_with_evidence_is_pending_and_idempotent(self, graph_env):
        session = SessionLocal()
        try:
            rel, created = graph.create_relationship(
                session,
                subject_entity_id=uuid.UUID(graph_env["org_id"]),
                predicate="produces",
                object_entity_id=uuid.UUID(graph_env["mineral_id"]),
                relationship_type="inferred",
                confidence=0.8,
                evidence=[
                    {
                        "document_id": uuid.UUID(graph_env["document_id"]),
                        "evidence_text": f"{ORG_NAME} produces {MINERAL_NAME} sorbents",
                        "evidence_location": "abstract",
                        "extraction_method": "rule",
                    }
                ],
            )
            session.commit()
            assert created is True, "fresh entities this run must produce a new edge"
            assert rel.status == "pending"
            assert rel.relationship_type == "inferred"
            ev_rows = graph.relationship_evidence(session, rel.id)
            assert len(ev_rows) == 1
            assert ev_rows[0].review_status == "needs_review"
            assert ev_rows[0].document_id == uuid.UUID(graph_env["document_id"])

            # Re-run: same triple returns the existing edge, no duplicate.
            rel2, created2 = graph.create_relationship(
                session,
                subject_entity_id=uuid.UUID(graph_env["org_id"]),
                predicate="produces",
                object_entity_id=uuid.UUID(graph_env["mineral_id"]),
                evidence=[{"evidence_text": "again", "extraction_method": "manual"}],
            )
            session.commit()
            assert created2 is False
            assert rel2.id == rel.id
            assert len(graph.relationship_evidence(session, rel.id)) == 1
        finally:
            session.close()

    def test_review_promotes_edge_and_evidence(self, graph_env):
        session = SessionLocal()
        try:
            rel, created = graph.create_relationship(
                session,
                subject_entity_id=uuid.UUID(graph_env["mineral_id"]),
                predicate="used_in",
                object_entity_id=uuid.UUID(graph_env["org_id"]),
                relationship_type="explicit",
                evidence=[{"evidence_text": "explicit claim", "extraction_method": "manual"}],
            )
            session.commit()
            assert created is True, "fresh entities this run must produce a new edge"
            assert rel.status == "active"  # explicit edges start active

            reviewed = graph.set_relationship_status(session, rel.id, status="rejected")
            assert reviewed.status == "rejected"
            ev = graph.relationship_evidence(session, rel.id)
            assert ev[0].review_status == "rejected"
        finally:
            session.close()

    def test_neighborhood_is_bounded(self, graph_env):
        session = SessionLocal()
        try:
            # Self-sufficient: earlier tests reject/expire their edges, so this
            # test creates its own two live edges before walking.
            for predicate, subj, obj in (
                ("collaborates_with", "org_id", "mineral_id"),
                ("located_in", "mineral_id", "org_id"),
            ):
                graph.create_relationship(
                    session,
                    subject_entity_id=uuid.UUID(graph_env[subj]),
                    predicate=predicate,
                    object_entity_id=uuid.UUID(graph_env[obj]),
                    relationship_type="explicit",
                    evidence=[{"evidence_text": f"{predicate} note", "extraction_method": "manual"}],
                )
            session.commit()
            hood = graph.entity_neighborhood(
                session, uuid.UUID(graph_env["org_id"]), depth=2, max_nodes=10
            )
            names = [n["canonical_name"] for n in hood.nodes]
            assert MINERAL_NAME in names
            assert ORG_NAME in names
            assert len(hood.edges) >= 2
            deep = graph.entity_neighborhood(session, uuid.UUID(graph_env["org_id"]), depth=99)
            assert deep is not None  # depth clamped, no explosion
        finally:
            session.close()


class TestApi:
    def test_create_and_list_relationship(self, graph_env):
        payload = {
            "subject_entity_id": graph_env["org_id"],
            "predicate": "supplies",
            "object_entity_id": graph_env["mineral_id"],
            "relationship_type": "inferred",
            "confidence": 0.7,
            "evidence": [
                {
                    "evidence_text": "GraphOrgTest supplies GraphLithiumTest compounds",
                    "document_id": graph_env["document_id"],
                    "evidence_location": "abstract",
                    "extraction_method": "rule",
                }
            ],
        }
        response = client.post("/api/v1/graph/relationships", json=payload)
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["predicate"] == "supplies"
        assert body["status"] == "pending"

        # Duplicate triple → 409, not a second edge.
        dup = client.post("/api/v1/graph/relationships", json=payload)
        assert dup.status_code == 409

        listed = client.get("/api/v1/graph/relationships", params={"predicate": "supplies"})
        assert listed.status_code == 200
        assert any(i["id"] == body["id"] for i in listed.json()["items"])

    def test_create_requires_evidence(self, graph_env):
        payload = {
            "subject_entity_id": graph_env["mineral_id"],
            "predicate": "used_in",
            "object_entity_id": graph_env["org_id"],
            "evidence": [],
        }
        response = client.post("/api/v1/graph/relationships", json=payload)
        assert response.status_code == 422

    def test_relationship_detail_carries_evidence(self, graph_env):
        payload = {
            "subject_entity_id": graph_env["mineral_id"],
            "predicate": "processed_by",
            "object_entity_id": graph_env["org_id"],
            "evidence": [
                {
                    "evidence_text": "processed by GraphOrgTest",
                    "extraction_method": "manual",
                }
            ],
        }
        created = client.post("/api/v1/graph/relationships", json=payload).json()
        detail = client.get(f"/api/v1/graph/relationships/{created['id']}")
        assert detail.status_code == 200
        body = detail.json()
        assert len(body["evidence"]) == 1
        assert body["evidence"][0]["evidence_text"] == "processed by GraphOrgTest"
        assert body["evidence"][0]["review_status"] == "needs_review"

    def test_review_endpoint_updates_status(self, graph_env):
        payload = {
            "subject_entity_id": graph_env["org_id"],
            "predicate": "funded_by",
            "object_entity_id": graph_env["mineral_id"],
            "evidence": [{"evidence_text": "funding note", "extraction_method": "manual"}],
        }
        created = client.post("/api/v1/graph/relationships", json=payload).json()
        patch = client.patch(
            f"/api/v1/graph/relationships/{created['id']}/status", json={"status": "active"}
        )
        assert patch.status_code == 200
        assert patch.json()["status"] == "active"

        bad = client.patch(
            f"/api/v1/graph/relationships/{created['id']}/status", json={"status": "bogus"}
        )
        assert bad.status_code == 422

    def test_neighborhood_endpoint(self, graph_env):
        response = client.get(
            f"/api/v1/graph/entities/{graph_env['org_id']}/neighborhood",
            params={"depth": 1},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["root"]["id"] == graph_env["org_id"]
        assert len(body["nodes"]) >= 2
        assert len(body["edges"]) >= 3

    def test_neighborhood_unknown_entity_404(self, graph_env):
        response = client.get(f"/api/v1/graph/entities/{uuid.uuid4()}/neighborhood")
        assert response.status_code == 404

    def test_detail_unknown_relationship_404(self, graph_env):
        response = client.get(f"/api/v1/graph/relationships/{uuid.uuid4()}")
        assert response.status_code == 404
