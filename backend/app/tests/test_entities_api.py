"""Phase 5 persistence + API tests against the real test database.

Conventions follow test_records_api.py: a unique pytest-<hex> source per run so
the module is safe to run repeatedly against a shared database, module-scoped
seeding, and full cleanup in a finally block.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.db import SessionLocal, engine
from app.main import app
from app.models import Document, DocumentEntity, Entity, Source
from app.repositories import entities as entities_repo

client = TestClient(app)

SRC_NAME = f"pytest-entities-{uuid.uuid4().hex[:8]}"


@pytest.fixture(scope="module", autouse=True)
def seeded_corpus():
    """Two documents with known mineral mentions, created through the real ORM."""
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
    created_ids: list[str] = []
    try:
        session.add(source)
        session.flush()
        docs = [
            Document(
                source_id=source.id,
                source_record_id="ent-doc-a",
                document_type="paper",
                title="Direct BrineLithiumTest extraction from brines",
                abstract="BrineLithiumTest recovery using sorbents; cobalt is not mentioned here.",
            ),
            Document(
                source_id=source.id,
                source_record_id="ent-doc-b",
                document_type="paper",
                title="Cobalt supply chains",
                abstract="Cobalt refining routes and nickel impurities.",
            ),
        ]
        session.add_all(docs)
        session.commit()
        created_ids = [str(d.id) for d in docs]
        yield {"source_id": str(source.id), "document_ids": created_ids}
    finally:
        # Order matters: children first, then documents, then the source.
        session.execute(
            delete(DocumentEntity).where(
                DocumentEntity.document_id.in_(
                    select(Document.id).where(Document.source_id == source.id)
                )
            )
        )
        session.execute(delete(Document).where(Document.source_id == source.id))
        session.execute(delete(Entity).where(Entity.canonical_name == "BrineLithiumTest"))
        session.execute(delete(Entity).where(Entity.normalized_name == "case test entity"))
        session.execute(delete(Source).where(Source.name == SRC_NAME))
        session.commit()
        session.close()


@pytest.fixture()
def dictionary_entity():
    """An entity whose surface forms only the seeded corpus can match."""
    session = SessionLocal()
    try:
        entity, _ = entities_repo.get_or_create_entity(
            session,
            entity_type="mineral",
            canonical_name="BrineLithiumTest",
            aliases=["BrineLiTest"],
        )
        session.commit()
        yield str(entity.id)
    finally:
        session.close()


def _extract_document(corpus: dict, index: int) -> None:
    """Run real extraction over one seeded document and commit."""
    session = SessionLocal()
    try:
        document = session.get(Document, uuid.UUID(corpus["document_ids"][index]))
        entities_repo.extract_for_document(session, document)
        session.commit()
    finally:
        session.close()


class TestRepository:
    def test_extract_creates_links_and_marks_processed(self, seeded_corpus, dictionary_entity):
        session = SessionLocal()
        try:
            document = session.get(Document, uuid.UUID(seeded_corpus["document_ids"][0]))
            result = entities_repo.extract_for_document(session, document)
            session.commit()
            assert result["created"] >= 1
            assert document.processing_status == "processed"
        finally:
            session.close()

    def test_reextract_is_idempotent(self, seeded_corpus, dictionary_entity):
        _extract_document(seeded_corpus, 0)  # deterministic starting state
        session = SessionLocal()
        try:
            document = session.get(Document, uuid.UUID(seeded_corpus["document_ids"][0]))
            baseline = entities_repo.extract_for_document(session, document)
            again = entities_repo.extract_for_document(session, document)
            session.commit()
            assert baseline["existing"] >= 1  # links already persisted
            assert again["created"] == 0  # nothing new
            assert again["existing"] == baseline["created"] + baseline["existing"]
        finally:
            session.close()

    def test_get_or_create_resolves_by_normalized_name(self, seeded_corpus):
        session = SessionLocal()
        try:
            e1, created1 = entities_repo.get_or_create_entity(
                session, entity_type="mineral", canonical_name="Case Test Entity"
            )
            e2, created2 = entities_repo.get_or_create_entity(
                session, entity_type="mineral", canonical_name="  case   test entity "
            )
            session.commit()
            assert created1 is True
            assert created2 is False
            assert e1.id == e2.id
        finally:
            session.execute(delete(Entity).where(Entity.normalized_name == "case test entity"))
            session.commit()
            session.close()


class TestApi:
    def test_entities_list_includes_mentions(self, seeded_corpus, dictionary_entity):
        _extract_document(seeded_corpus, 0)
        response = client.get("/api/v1/entities", params={"q": "BrineLithiumTest"})
        assert response.status_code == 200
        body = response.json()
        assert body["total"] >= 1
        item = next(i for i in body["items"] if i["canonical_name"] == "BrineLithiumTest")
        assert item["entity_type"] == "mineral"
        assert item["mention_count"] >= 1

    def test_entity_detail_shape(self, seeded_corpus, dictionary_entity):
        _extract_document(seeded_corpus, 0)
        response = client.get(f"/api/v1/entities/{dictionary_entity}")
        assert response.status_code == 200
        body = response.json()
        assert body["canonical_name"] == "BrineLithiumTest"
        assert "BrineLiTest" in body["aliases"]
        assert body["mention_count"] >= 1

    def test_entity_documents_carries_evidence_spans(self, seeded_corpus, dictionary_entity):
        _extract_document(seeded_corpus, 0)
        response = client.get(f"/api/v1/entities/{dictionary_entity}/documents", params={"limit": 10})
        assert response.status_code == 200
        body = response.json()
        assert body["total"] >= 1
        first = body["items"][0]
        assert first["evidence_location"] in ("title", "abstract")
        assert first["evidence_text"] in ("BrineLithiumTest", "BrineLiTest")
        assert first["extraction_method"] == "dictionary"

    def test_unknown_entity_returns_404(self, seeded_corpus):
        response = client.get(f"/api/v1/entities/{uuid.uuid4()}")
        assert response.status_code == 404

    def test_entity_type_filter(self, seeded_corpus, dictionary_entity):
        response = client.get("/api/v1/entities", params={"entity_type": "mineral"})
        assert response.status_code == 200
        assert all(i["entity_type"] == "mineral" for i in response.json()["items"])