"""Analytics and catalog endpoint tests against the real database.

These assert the *contract* the UI depends on rather than exact figures, because
the shared test database is also fed by real ingestion runs. What is asserted
tightly is the honesty machinery: filters are echoed, an empty scope is reported
as empty instead of a fabricated zero, and a malformed id degrades to "no
filter" rather than a 500.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.core.db import engine
from app.main import app

client = TestClient(app)

# Written deliberately differently from the repository query: EXISTS over the
# raw payloads instead of a LATERAL join with a jsonpath. If the two disagree,
# the endpoint is the one that is wrong.
EXPECTED_WITH_COUNTRY_SQL = """
SELECT count(*)
FROM documents d
WHERE EXISTS (
    SELECT 1
    FROM jsonb_array_elements(d.raw_metadata -> 'authorships') AS authorship
    WHERE jsonb_typeof(authorship -> 'countries') = 'array'
      AND jsonb_array_length(authorship -> 'countries') > 0
)
"""


@pytest.fixture(scope="module", autouse=True)
def require_database():
    try:
        with engine.connect() as connection:
            connection.execute(select(1))
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no reachable database: {type(exc).__name__}")


def test_overview_returns_kpis_and_coverage_notes():
    response = client.get("/api/v1/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["documents_total"] >= 0
    keys = {kpi["key"] for kpi in body["kpis"]}
    assert {"records", "minerals", "technologies", "organisations"} <= keys
    for kpi in body["kpis"]:
        # Every KPI states whether the corpus can support it, so the UI can
        # render "Not available" instead of a zero that reads like a fact.
        assert isinstance(kpi["available"], bool)
        assert kpi["value"] >= 0
    assert isinstance(body["review_queue"]["pending_relationships"], int)
    assert body["generated_at"]


def test_overview_record_type_counts_match_the_row_totals():
    body = client.get("/api/v1/overview").json()
    assert sum(item["count"] for item in body["records_by_type"]) <= body["documents_total"]


def test_facets_expose_filter_values_with_counts():
    response = client.get("/api/v1/facets")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["document_types"], list)
    assert all({"key", "label", "count"} <= set(item) for item in body["document_types"])
    assert all(set(item) == {"id", "name", "entity_type"} for item in body["minerals"])


def test_facets_offers_only_minerals_linked_to_a_record():
    """A facet with no records would let a user build a filter that always returns 0."""
    body = client.get("/api/v1/facets").json()
    minerals = body["minerals"]
    if not minerals:
        pytest.skip("no mineral entities linked to records in this database")
    detail = client.get(f"/api/v1/catalog/{minerals[0]['id']}")
    assert detail.status_code == 200
    assert detail.json()["counts"]["documents_total"] >= 1


def test_coverage_states_measured_gaps():
    body = client.get("/api/v1/coverage").json()
    assert body["documents_total"] >= 0
    # The two figures must reconcile: nothing may be counted twice or lost.
    assert (
        body["documents_with_abstract"] + body["documents_without_abstract"]
        == body["documents_total"]
    )
    assert body["links_with_evidence"] <= body["links_total"]
    assert isinstance(body["notes"], list)


def test_trends_echoes_filters_and_scope_note():
    response = client.get("/api/v1/trends", params={"group_by": "document_type"})
    assert response.status_code == 200
    body = response.json()
    assert body["filters"]["group_by"] == "document_type"
    assert set(body["range"]) == {"year_from", "year_to"}
    assert any("not " in note and "national" in note for note in body["notes"])


def test_trends_series_points_never_exceed_their_totals():
    body = client.get("/api/v1/trends", params={"group_by": "source"}).json()
    for series in body["series"]:
        assert sum(point["count"] for point in series["points"]) == series["dated_total"]
        assert series["dated_total"] <= series["total"]


def test_trends_year_filter_is_applied_to_every_point():
    body = client.get("/api/v1/trends", params={"year_from": 2000, "year_to": 2001}).json()
    assert body["filters"]["year_from"] == 2000
    for series in body["series"]:
        for point in series["points"]:
            assert 2000 <= point["year"] <= 2001


def test_trends_treats_a_malformed_entity_id_as_no_filter():
    response = client.get("/api/v1/trends", params={"mineral_id": "not-a-uuid"})
    assert response.status_code == 200
    assert response.json()["filters"]["mineral_id"] is None


def test_trends_rejects_an_unknown_group_by_value():
    response = client.get("/api/v1/trends", params={"group_by": "drop table"})
    assert response.status_code == 422


def test_mineral_list_rows_carry_measured_counts():
    response = client.get("/api/v1/minerals", params={"limit": 5})
    assert response.status_code == 200
    body = response.json()
    assert body["limit"] == 5
    assert body["total"] >= len(body["items"])
    for row in body["items"]:
        assert row["entity_type"] == "mineral"
        assert row["record_count"] >= 0
        # A record can mention an entity several times, never fewer.
        assert row["mention_count"] >= row["record_count"]


def test_catalog_surfaces_are_separated_by_entity_type():
    minerals = client.get("/api/v1/minerals").json()["items"]
    technologies = client.get("/api/v1/technologies").json()["items"]
    organisations = client.get("/api/v1/organisations").json()["items"]
    assert all(row["entity_type"] == "mineral" for row in minerals)
    assert all(row["entity_type"] == "technology" for row in technologies)
    assert all(row["entity_type"] == "institution" for row in organisations)


def test_catalog_detail_404_for_an_unknown_entity():
    response = client.get(f"/api/v1/catalog/{uuid.uuid4()}")
    assert response.status_code == 404


def test_catalog_detail_reports_counts_and_evidence_together():
    minerals = client.get("/api/v1/minerals", params={"limit": 1}).json()["items"]
    if not minerals:
        pytest.skip("no mineral entities in this database")
    body = client.get(f"/api/v1/catalog/{minerals[0]['id']}").json()
    assert body["counts"]["documents_total"] >= 0
    assert len(body["records"]) <= body["counts"]["documents_total"]
    assert set(body["counts"]) >= {"documents_total", "technologies", "minerals", "relationships"}
    # Evidence spans justify a link; when present they must carry a verbatim span
    # and the method that produced it.
    for span in body["evidence"]:
        assert span["evidence_text"]
        assert span["extraction_method"]


def test_map_countries_reports_scope_and_country_counts():
    response = client.get("/api/v1/map/countries")
    assert response.status_code == 200
    body = response.json()
    assert body["total_documents"] >= 0
    assert body["documents_with_country"] <= body["total_documents"]
    for country in body["countries"]:
        assert len(country["country_code"]) == 2
        assert country["country_code"].isupper()
        assert country["document_count"] >= 1
    assert body["filters"]["mineral_id"] is None
    assert body["notes"]


def test_map_countries_echoes_filters_and_respects_them():
    minerals = client.get("/api/v1/minerals", params={"limit": 1}).json()["items"]
    if not minerals:
        pytest.skip("no mineral entities in this database")
    mineral_id = minerals[0]["id"]

    unfiltered = client.get("/api/v1/map/countries").json()
    body = client.get("/api/v1/map/countries", params={"mineral_id": mineral_id}).json()

    assert body["filters"]["mineral_id"] == mineral_id
    assert body["total_documents"] <= unfiltered["total_documents"]

    # Counts OVERLAP: one record can list authors in several countries, so the
    # per-country counts sum to at least the documents-with-country figure and
    # quite possibly more (36 vs 23 on the development corpus). Each individual
    # country, however, can never exceed it.
    assert all(
        country["document_count"] <= body["documents_with_country"]
        for country in body["countries"]
    )
    ranked_total = sum(country["document_count"] for country in body["countries"])
    assert ranked_total >= body["documents_with_country"]


def test_map_countries_treats_a_malformed_entity_id_as_no_filter():
    """A stale bookmark must get a map, not a 500."""
    response = client.get("/api/v1/map/countries", params={"mineral_id": "not-a-uuid"})
    assert response.status_code == 200
    assert response.json()["filters"]["mineral_id"] is None


def test_map_countries_an_unknown_year_window_reports_an_empty_scope():
    """A valid window the corpus has nothing in must report an empty scope.

    The bounds stay inside the API's own accepted range (1500-2100): the point
    is an empty scope, not a rejected request.
    """
    body = client.get(
        "/api/v1/map/countries", params={"year_from": 2085, "year_to": 2090}
    ).json()
    assert body["total_documents"] == 0
    assert body["documents_with_country"] == 0
    assert body["countries"] == []
    assert any("No records match" in note for note in body["notes"])


def test_map_countries_with_country_matches_an_independent_count():
    """documents_with_country must equal a differently-written count of the rows
    that actually carry a country.

    This is the number the map uses to say how much of the scope is *not* drawn.
    A join that silently drops the country lateral keeps the scope total while
    looking correct, so it is cross-checked here with EXISTS over the raw
    payloads rather than trusting the endpoint's own query shape.
    """
    expected = engine.connect().execute(text(EXPECTED_WITH_COUNTRY_SQL)).scalar()
    body = client.get("/api/v1/map/countries").json()
    assert body["documents_with_country"] == expected, (
        "endpoint tally disagrees with a direct count of documents carrying a "
        f"country: {body['documents_with_country']} vs {expected}"
    )
    assert body["documents_with_country"] <= body["total_documents"]


def test_map_countries_rejects_an_out_of_range_year():
    """Years outside 1500-2100 are refused, not silently clamped."""
    response = client.get("/api/v1/map/countries", params={"year_from": 2101})
    assert response.status_code == 422

