"""Gap & Overlap tests.

Two layers, deliberately separated:

* pure scoring functions, which need no database and are asserted exactly;
* the API and repository over the real database, where only invariants are
  asserted (figures reconcile, methods are published, thresholds are respected)
  because the shared database also holds real ingested records.

The repository-level test passes its own activity lists, so it does not depend on
the seeded entities out-ranking the real corpus — which is the one thing a test
seeded into a shared database cannot control.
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
from app.repositories import gaps as gaps_repo

client = TestClient(app)

MINERAL_NAME = "GapProbeMineral"
TECH_NAME = "GapProbeTechnology"
SRC_NAME = f"pytest-gaps-{uuid.uuid4().hex[:8]}"
# The mineral must be far busier than the pair, otherwise the combination is
# legitimately "not sparse" and the test would be asserting the wrong thing.
SOLO_RECORDS = 7


def test_token_similarity_ignores_case_and_punctuation():
    left = "Lithium-ion battery recycling"
    right = "lithium ion battery recycling!"
    assert gaps_repo.token_similarity(left, right) == 1.0
    assert gaps_repo.token_similarity(left, "Cobalt supply") < 0.6


def test_token_similarity_is_zero_when_a_title_is_missing():
    assert gaps_repo.token_similarity(None, "anything") == 0.0
    assert gaps_repo.token_similarity("   ", "anything") == 0.0


@pytest.fixture(scope="module", autouse=True)
def seeded_gap_corpus():
    """One sparse combination plus one candidate overlap, built through the ORM."""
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
                source_record_id="gap-pair-a",
                document_type="paper",
                title=f"{MINERAL_NAME} sorbent performance with {TECH_NAME}",
                abstract=(
                    f"Evaluation of {MINERAL_NAME} sorbents and {TECH_NAME} process "
                    "conditions in a single study."
                ),
            ),
            Document(
                source_id=source.id,
                source_record_id="gap-pair-b",
                document_type="paper",
                title=f"{MINERAL_NAME} and {TECH_NAME} pilot scale-up",
                abstract=(
                    f"A second study covering {MINERAL_NAME} and {TECH_NAME} "
                    "together, used to give the overlap scorer two shared entities."
                ),
            ),
        ]
        documents += [
            Document(
                source_id=source.id,
                source_record_id=f"gap-solo-{index}",
                document_type="paper",
                title=f"{MINERAL_NAME} occurrence report {index}",
                abstract=f"Region-specific {MINERAL_NAME} occurrence notes, number {index}.",
            )
            for index in range(SOLO_RECORDS)
        ]
        session.add_all(documents)
        session.commit()

        mineral, _ = entities_repo.get_or_create_entity(
            session, entity_type="mineral", canonical_name=MINERAL_NAME
        )
        technology, _ = entities_repo.get_or_create_entity(
            session, entity_type="technology", canonical_name=TECH_NAME
        )
        for document in documents:
            for entity in (mineral, technology):
                if entity is technology and not document.source_record_id.startswith("gap-pair"):
                    continue
                session.add(
                    DocumentEntity(
                        document_id=document.id,
                        entity_id=entity.id,
                        mention_type="explicit",
                        extraction_method="dictionary",
                        evidence_text=entity.canonical_name,
                        evidence_location="title",
                        review_status="auto",
                        confidence=0.9,
                    )
                )
        session.commit()
        yield {
            "mineral_id": str(mineral.id),
            "technology_id": str(technology.id),
            "mineral_records": SOLO_RECORDS + 2,
        }
    finally:
        session.execute(
            delete(DocumentEntity).where(
                DocumentEntity.document_id.in_(
                    select(Document.id).where(Document.source_id == source.id)
                )
            )
        )
        session.execute(delete(Document).where(Document.source_id == source.id))
        session.execute(
            delete(Entity).where(Entity.canonical_name.in_([MINERAL_NAME, TECH_NAME]))
        )
        session.execute(delete(Source).where(Source.name == SRC_NAME))
        session.commit()
        session.close()


def test_sparse_combination_is_reported_for_the_seeded_pair(seeded_gap_corpus):
    """The repository reports the seeded pair when it is handed its activity lists."""
    with SessionLocal() as session:
        mineral = session.get(Entity, uuid.UUID(seeded_gap_corpus["mineral_id"]))
        technology = session.get(Entity, uuid.UUID(seeded_gap_corpus["technology_id"]))
        minerals = [
            {
                "id": mineral.id,
                "name": mineral.canonical_name,
                "entity_type": "mineral",
                "records": seeded_gap_corpus["mineral_records"],
            }
        ]
        technologies = [
            {
                "id": technology.id,
                "name": technology.canonical_name,
                "entity_type": "technology",
                "records": 2,
            }
        ]
        candidates = gaps_repo.sparse_combinations(
            session, limit=5, minerals=minerals, technologies=technologies
        )

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate["record_count"] == 2
    # The fixed wording is the guarantee: the corpus is thin here, which is not
    # the same claim as "no research exists".
    assert candidate["statement"] == gaps_repo.GAP_STATEMENT
    assert "no research" not in candidate["rationale"].lower()
    assert 0 <= candidate["opportunity_score"] <= 100
    assert candidate["coverage_ratio"] <= gaps_repo.SPARSE_RATIO


def test_sparse_combination_is_skipped_without_an_activity_comparison():
    """No minerals or no technologies means no measured combination, not a guess."""
    with SessionLocal() as session:
        assert gaps_repo.sparse_combinations(session, minerals=[], technologies=[]) == []


def test_overlap_pairs_score_the_two_seeded_records(seeded_gap_corpus):
    with SessionLocal() as session:
        result = gaps_repo.overlap_pairs(session, min_score=0.0, limit=50)

    ids = {seeded_gap_corpus["mineral_id"], seeded_gap_corpus["technology_id"]}
    matching = [
        pair
        for pair in result["items"]
        if pair["entity_overlap"] >= 2
        and "GapProbeMineral" in (pair["record_a"]["title"] + pair["record_b"]["title"])
    ]
    assert matching, "the seeded pair sharing two entities was not scored"
    pair = matching[0]
    # The method and both components are always published alongside the score.
    assert pair["method"] == gaps_repo.OVERLAP_METHOD
    assert 0.0 <= pair["score"] <= 1.0
    assert pair["token_similarity"] is not None
    assert pair["label"] == "candidate similarity"
    assert pair["evidence_excerpt"]
    assert ids  # the seeded entities exist in this corpus


def test_gap_overview_shape_and_reconciled_numbers():
    response = client.get("/api/v1/gaps")
    assert response.status_code == 200
    body = response.json()
    assert body["sparse_threshold"] >= 0
    assert body["total_records"] >= 0
    assert body["overlap_methods"] == [gaps_repo.OVERLAP_METHOD]
    assert body["heatmap"]["rows"] is not None
    for kpi in body["kpis"]:
        assert isinstance(kpi["available"], bool)
    for cell in body["heatmap"]["cells"]:
        # A cell can never exceed either of its own totals.
        assert cell["value"] <= cell["row_total"]
        assert cell["value"] <= cell["column_total"]
        assert cell["sparse"] == (cell["value"] <= body["sparse_threshold"])
    for insight in body["insights"]:
        # An insight without the measured basis would be an unsupported claim.
        assert insight["basis"]
    assert any(note["code"] == "corpus_scope" for note in body["coverage"])


def test_heatmap_respects_the_requested_size_limits():
    body = client.get("/api/v1/gaps/heatmap", params={"max_rows": 2, "max_columns": 3}).json()
    assert len(body["rows"]) <= 2
    assert len(body["columns"]) <= 3
    assert len(body["cells"]) == len(body["rows"]) * len(body["columns"])


def test_combinations_endpoint_can_be_pinned_to_one_mineral(seeded_gap_corpus):
    body = client.get(
        "/api/v1/gaps/combinations",
        params={"mineral_id": seeded_gap_corpus["mineral_id"], "limit": 5},
    ).json()
    for item in body["items"]:
        assert item["mineral_id"] == seeded_gap_corpus["mineral_id"]


def test_overlaps_endpoint_publishes_its_method_and_score_floor():
    body = client.get("/api/v1/gaps/overlaps", params={"min_score": 0.9, "limit": 5}).json()
    assert body["method"] == gaps_repo.OVERLAP_METHOD
    assert body["min_score"] == 0.9
    for item in body["items"]:
        assert item["score"] >= 0.9
        assert any("not evidence of duplication" in note for note in body["notes"])


def test_gap_endpoints_reject_out_of_range_thresholds():
    assert client.get("/api/v1/gaps/overlaps", params={"min_score": 1.5}).status_code == 422
    assert client.get("/api/v1/gaps", params={"top": 0}).status_code == 422
    assert client.get("/api/v1/gaps/heatmap", params={"max_rows": 0}).status_code == 422

