"""Integration tests against a real PostgreSQL database.

These are the Phase 1 acceptance tests. They are skipped automatically (rather
than failed) when no database is reachable, so the unit suite still runs on a
machine without PostgreSQL - but when a database is present they prove the whole
chain: ORM -> migration -> real SQL -> generated full-text index.

Run with:  backend\\.venv\\Scripts\\python.exe -m pytest -q
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.core.db import SessionLocal, engine
from app.models import Document, Source

MARKER = "pytest-integration"
OPENALEX_ID = "https://openalex.org/W4321597086"


@pytest.fixture(scope="module")
def session():
    try:
        with engine.connect() as connection:
            connection.execute(text("select 1"))
    except Exception as exc:  # noqa: BLE001 - any failure means "no database here"
        pytest.skip(f"no reachable database: {type(exc).__name__}")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def seeded(session):
    """Create a real source + document, then remove them again."""
    source = Source(
        name=f"{MARKER}-{uuid.uuid4()}",
        source_type="api",
        base_url="https://api.openalex.org",
        access_method="REST",
    )
    session.add(source)
    session.flush()

    document = Document(
        source_id=source.id,
        source_record_id=OPENALEX_ID,
        document_type="paper",
        title="Environmental impact of direct lithium extraction from brines",
        abstract="Direct lithium extraction from brine is compared with evaporation ponds.",
        source_url="https://doi.org/10.1038/s43017-022-00387-5",
        doi="10.1038/s43017-022-00387-5",
        # Verbatim upstream payload must survive the round trip.
        raw_metadata={"id": OPENALEX_ID, "type": "review", "publication_year": 2023},
    )
    session.add(document)
    session.commit()

    try:
        yield source, document
    finally:
        session.delete(document)
        session.delete(source)
        session.commit()


def test_document_round_trip_preserves_provenance(session, seeded):
    _, document = seeded
    session.expire_all()

    stored = session.get(Document, document.id)

    assert stored is not None
    assert stored.source_record_id == OPENALEX_ID
    assert stored.document_type == "paper"
    assert stored.doi == "10.1038/s43017-022-00387-5"
    assert stored.source_url == "https://doi.org/10.1038/s43017-022-00387-5"
    assert stored.raw_metadata["publication_year"] == 2023
    assert stored.processing_status == "pending"  # server default applied
    assert stored.created_at is not None


def test_duplicate_source_record_is_rejected(session, seeded):
    """Re-running an ingestion job must not be able to duplicate a record."""
    source, document = seeded
    duplicate = Document(
        source_id=source.id,
        source_record_id=document.source_record_id,
        document_type="paper",
        title="A different title, same upstream identifier",
    )
    session.add(duplicate)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_generated_full_text_index_matches_title_and_abstract(session, seeded):
    """The tsvector column is maintained by PostgreSQL, so this proves the
    generated-column expression and the GIN index actually work."""
    _, document = seeded
    query = func.plainto_tsquery("english", "lithium extraction")

    matched_ids = session.execute(
        select(Document.id).where(Document.search_vector.op("@@")(query))
    ).scalars().all()

    assert document.id in matched_ids


def test_entity_resolution_uniqueness_is_enforced(session):
    """(entity_type, normalized_name) must be unique, otherwise 'Lithium' and
    'lithium' would become two separate graph nodes."""
    from app.models import Entity

    name = f"{MARKER}-{uuid.uuid4()}"
    first = Entity(entity_type="mineral", canonical_name=name, normalized_name=name)
    second = Entity(entity_type="mineral", canonical_name=name, normalized_name=name)
    session.add_all([first, second])
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()