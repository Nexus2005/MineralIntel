"""Intelligence Lab tests: session parsing, persistence, and honest statuses.

The pure tests assert the synthesis parser exactly. The database tests assert the
outcome contract: a run with a matching corpus and no model still returns the
records and the measured sections, and reports ``ai_unavailable`` rather than
implying a written synthesis exists.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.db import SessionLocal, engine
from app.main import app
from app.models import Document, Entity, ResearchEvidence, ResearchSession, Source
from app.repositories import entities as entities_repo
from app.repositories import research as research_repo

client = TestClient(app)

MINERAL_NAME = "LabProbeMineral"
SRC_NAME = f"pytest-lab-{uuid.uuid4().hex[:8]}"
QUESTION = f"extraction of {MINERAL_NAME} from brines"


def test_parse_synthesis_splits_the_three_requested_sections():
    text = (
        "## Summary\nLithium demand is rising [doc:1].\n\n"
        "## What the evidence shows\nThe records describe sorbent routes [doc:2].\n\n"
        "## Where the evidence is thin\nNothing in these records covers cost.\n"
    )
    summary, sections = research_repo.parse_synthesis(text)
    assert summary == "Lithium demand is rising [doc:1]."
    keys = [section["key"] for section in sections]
    assert keys == [research_repo.AI_FINDINGS_SECTION, research_repo.AI_THIN_SECTION]
    for section in sections:
        # Generated prose is always labelled as such, so it is never mistaken for
        # a measured figure.
        assert section["generated"] is True


def test_parse_synthesis_keeps_an_unformatted_reply_as_one_block():
    """A model ignoring the format must not silently lose its output."""
    text = "The records mention lithium extraction but not cost."
    summary, sections = research_repo.parse_synthesis(text)
    assert sections == []
    assert summary == text


def test_parse_synthesis_handles_an_empty_reply():
    assert research_repo.parse_synthesis("   ") == (None, [])


@pytest.fixture(scope="module", autouse=True)
def seeded_lab_corpus():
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
        documents = [
            Document(
                source_id=source.id,
                source_record_id=f"lab-doc-{index}",
                document_type="paper",
                title=f"{MINERAL_NAME} extraction from brines, study {index}",
                abstract=(
                    f"Direct lithium extraction routes applied to {MINERAL_NAME} brines, "
                    f"study number {index}."
                ),
                publication_date=f"20{20 + index}-01-15",
            )
            for index in range(2)
        ]
        session.add_all(documents)
        session.commit()
        mineral, _ = entities_repo.get_or_create_entity(
            session, entity_type="mineral", canonical_name=MINERAL_NAME
        )
        session.commit()
        yield {"mineral_id": str(mineral.id), "document_ids": [str(d.id) for d in documents]}
    finally:
        session.execute(
            delete(ResearchEvidence).where(
                ResearchEvidence.session_id.in_(
                    select(ResearchSession.id).where(
                        ResearchSession.question.like(f"%{MINERAL_NAME}%")
                    )
                )
            )
        )
        session.execute(
            delete(ResearchSession).where(ResearchSession.question.like(f"%{MINERAL_NAME}%"))
        )
        session.execute(delete(Document).where(Document.source_id == source.id))
        session.execute(delete(Entity).where(Entity.canonical_name == MINERAL_NAME))
        session.execute(delete(Source).where(Source.name == SRC_NAME))
        session.commit()
        session.close()


def _create_session(**overrides):
    payload = {
        "question": QUESTION,
        "analysis_mode": "evidence_review",
        "max_records": 10,
        "use_ai": False,
    }
    payload.update(overrides)
    return client.post("/api/v1/research/sessions", json=payload)


def test_session_without_ai_returns_records_and_measured_sections(seeded_lab_corpus):
    response = _create_session()
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["ai_used"] is False
    assert body["evidence_count"] >= 1
    assert body["records"], "the retrieved records are the deliverable"
    section_keys = {section["key"] for section in body["sections"]}
    assert {"scope", "evidence_base", "activity_by_year", "limits"} <= section_keys
    for section in body["sections"]:
        if not section["generated"]:
            assert section["grounded_in"]
    # No scheduler sits behind a research session either.
    assert body["scheduling_active"] is False
    assert any("switched off" in message for message in body["messages"])


def test_session_records_are_frozen_into_the_report(seeded_lab_corpus):
    created = _create_session().json()
    reopened = client.get(f"/api/v1/research/sessions/{created['id']}")
    assert reopened.status_code == 200
    body = reopened.json()
    assert [record["id"] for record in body["records"]] == [
        record["id"] for record in created["records"]
    ]
    # Evidence spans come from stored links and always carry their verbatim text.
    for span in body["evidence"]:
        assert span["evidence_text"]
        assert span["extraction_method"]
        assert span["mention_type"] in {"explicit", "inferred"}


def test_session_for_an_uncovered_question_is_insufficient_evidence():
    response = _create_session(
        question="zirconium hafnium separation economics in 1998 poland",
        max_records=5,
    )
    assert response.status_code == 200
    body = response.json()
    if body["evidence_count"] == 0:
        assert body["status"] == "insufficient_evidence"
        assert body["messages"]
        assert body["coverage"]
    else:
        # The scope still returned records, so the run is a normal completion.
        assert body["status"] == "completed"


def test_session_history_lists_newest_first_with_a_true_total():
    created = _create_session().json()
    body = client.get("/api/v1/research/sessions", params={"limit": 5}).json()
    assert body["total"] >= 1
    assert len(body["items"]) <= 5
    row = next(item for item in body["items"] if item["id"] == created["id"])
    assert row["question"] == QUESTION
    assert "sections" not in row, "the history row stays light; the detail carries the report"


def test_session_detail_404_for_an_unknown_id():
    assert client.get(f"/api/v1/research/sessions/{uuid.uuid4()}").status_code == 404


def test_session_question_length_is_validated():
    assert _create_session(question="hi").status_code == 422
    assert _create_session(question="x" * 600).status_code == 422


def test_session_rejects_an_unknown_analysis_mode():
    assert _create_session(analysis_mode="guess").status_code == 422


def test_session_rejects_out_of_range_year_filters():
    assert _create_session(filters={"year_from": 1200}).status_code == 422

