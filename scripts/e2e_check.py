r"""End-to-end API probe for a running MineralIntel stack.

Exercises every backend route group against a live server (default
http://127.0.0.1:8000) and prints one verdict line per check. The probe is
honest by design: write paths create their own rows and delete them again, so
the database is left as it was found.

A check that cannot assert anything because the corpus genuinely lacks data
(an empty graph, zero search hits) is [warn], never silent; a wrong response
shape or an unexpected status code is [fail] and makes the exit code 1.

Usage:
    backend\.venv\Scripts\python.exe scripts\e2e_check.py
    backend\.venv\Scripts\python.exe scripts\e2e_check.py --base-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import uuid
from typing import Any

import httpx

RESEARCH_STATUSES = {"completed", "insufficient_evidence", "ai_unavailable", "failed"}
ASSISTANT_STATUSES = {"answered", "insufficient_evidence", "ai_unavailable", "error"}


class Probe:
    """Collects [ok]/[warn]/[fail] verdicts and prints them as they happen."""

    def __init__(self) -> None:
        self.passed = 0
        self.warned = 0
        self.failed = 0

    def ok(self, text: str) -> None:
        print(f"[ok]   {text}")
        self.passed += 1

    def warn(self, text: str) -> None:
        print(f"[warn] {text}")
        self.warned += 1

    def fail(self, text: str) -> None:
        print(f"[fail] {text}")
        self.failed += 1

    def expect(self, condition: bool, ok_text: str, fail_text: str) -> bool:
        if condition:
            self.ok(ok_text)
        else:
            self.fail(fail_text)
        return condition


def describe(body: Any, limit: int = 6) -> str:
    """Compact key list of a JSON payload, for one-line evidence."""
    if isinstance(body, dict):
        keys = ", ".join(list(body.keys())[:limit])
        extra = "" if len(body) <= limit else ", ..."
        return f"keys: {keys}{extra}"
    return type(body).__name__


def main() -> int:
    parser = argparse.ArgumentParser(description="MineralIntel e2e API probe")
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000",
        help="API base URL (default: http://127.0.0.1:8000)",
    )
    args = parser.parse_args()

    probe = Probe()
    print(f"MineralIntel e2e probe -> {args.base_url}\n")

    try:
        client = httpx.Client(base_url=args.base_url, timeout=90.0)
        client.get("/api/v1/health").raise_for_status()
    except httpx.HTTPError as exc:
        probe.fail(f"API unreachable at {args.base_url}: {exc}")
        print(f"\n{probe.passed} passed, {probe.warned} warnings, {probe.failed} failed")
        return 1

    analytics_probe(client, probe)
    research_session_roundtrip(client, probe)
    alerts_roundtrip(client, probe)
    catalog_entities_assistant_probe(client, probe)
    graph_probe(client, probe)

    print(f"\n{probe.passed} passed, {probe.warned} warnings, {probe.failed} failed")
    return 1 if probe.failed else 0


# ---------------------------------------------------------------------------
# Read surfaces: analytics, gaps, search, documents, sources
# ---------------------------------------------------------------------------


def analytics_probe(client: httpx.Client, probe: Probe) -> None:
    print("-- health, metrics, analytics, gaps, search --")
    health = client.get("/api/v1/health").json()
    probe.expect(
        health.get("status") == "ok",
        f"health -> status={health.get('status')}",
        "health is not ok",
    )

    db = client.get("/api/v1/health/db").json()
    probe.expect(
        db.get("status") == "ok",
        f"health/db -> {db.get('database')} {db.get('server_version')}",
        f"health/db degraded: {describe(db)}",
    )

    metrics = client.get("/api/v1/metrics").json()
    total = metrics.get("documents_total", 0)
    probe.expect(
        isinstance(total, int) and total >= 0,
        f"metrics -> documents_total={total}",
        f"metrics malformed: {describe(metrics)}",
    )

    facets = client.get("/api/v1/facets").json()
    expected_facets = {
        "document_types",
        "sources",
        "years",
        "minerals",
        "technologies",
        "organisations",
    }
    probe.expect(
        expected_facets.issubset(facets),
        f"facets -> {sorted(facets)}",
        f"facets missing keys: {describe(facets)}",
    )

    overview = client.get("/api/v1/overview").json()
    probe.expect(
        "kpis" in overview and "records_by_type" in overview,
        "overview -> kpis + records_by_type",
        f"overview malformed: {describe(overview)}",
    )

    coverage = client.get("/api/v1/coverage").json()
    probe.expect(
        "documents_total" in coverage and "sources" in coverage,
        "coverage -> documents_total + sources",
        f"coverage malformed: {describe(coverage)}",
    )

    trends = client.get("/api/v1/trends", params={"group_by": "document_type"}).json()
    series = trends.get("series", [])
    probe.expect(
        isinstance(series, list),
        f"trends(document_type) -> {len(series)} series, total={trends.get('total_records')}",
        f"trends malformed: {describe(trends)}",
    )

    trends_mineral = client.get("/api/v1/trends", params={"group_by": "mineral"}).json()
    probe.expect(
        isinstance(trends_mineral.get("series"), list),
        f"trends(mineral) -> {len(trends_mineral.get('series', []))} series",
        f"trends(mineral) malformed: {describe(trends_mineral)}",
    )

    gaps = client.get("/api/v1/gaps").json()
    probe.expect(
        "kpis" in gaps and "heatmap" in gaps,
        "gaps -> kpis + heatmap",
        f"gaps malformed: {describe(gaps)}",
    )

    heatmap = client.get("/api/v1/gaps/heatmap").json()
    probe.expect(
        bool(heatmap),
        f"gaps/heatmap -> {describe(heatmap, 8)}",
        "gaps/heatmap returned an empty payload",
    )

    combos = client.get("/api/v1/gaps/combinations").json()
    probe.expect(
        "items" in combos,
        f"gaps/combinations -> {len(combos.get('items', []))} combinations",
        f"gaps/combinations malformed: {describe(combos)}",
    )

    overlaps = client.get("/api/v1/gaps/overlaps").json()
    probe.expect(
        "items" in overlaps,
        f"gaps/overlaps -> {len(overlaps.get('items', []))} pairs",
        f"gaps/overlaps malformed: {describe(overlaps)}",
    )

    hits = client.get("/api/v1/search", params={"q": "lithium", "limit": 5}).json()
    items = hits.get("items", [])
    probe.expect(
        hits.get("total", 0) > 0 and len(items) > 0,
        f"search(q=lithium) -> total={hits.get('total')}",
        "search(q=lithium) returned no documents",
    )

    unfiltered = client.get("/api/v1/search", params={"limit": 1}).json()
    if unfiltered.get("items"):
        probe.ok(f"search(no query) -> total={unfiltered.get('total')}")
    else:
        probe.warn("search(no query) is empty - the corpus has no records")

    document_id: str | None = None
    if items:
        document_id = items[0]["id"]
    elif unfiltered.get("items"):
        document_id = unfiltered["items"][0]["id"]

    if document_id:
        detail = client.get(f"/api/v1/documents/{document_id}")
        if probe.expect(
            detail.status_code == 200,
            "documents/{id} -> 200",
            f"documents/{document_id} -> {detail.status_code}",
        ):
            body = detail.json()
            probe.expect(
                bool(body.get("title")) and "source" in body,
                f"document detail carries title + source ('{str(body.get('title'))[:48]}')",
                "document detail missing title or source",
            )
    else:
        probe.warn("no document id available - skipping document detail check")

    sources = client.get("/api/v1/sources").json()
    probe.expect(
        "items" in sources,
        f"sources -> {len(sources.get('items', []))} sources",
        f"sources malformed: {describe(sources)}",
    )

    # -- global activity map --
    map_body = client.get("/api/v1/map/countries").json()
    total_documents = map_body.get("total_documents", 0)
    with_country = map_body.get("documents_with_country", 0)
    countries = map_body.get("countries", [])
    probe.expect(
        with_country <= total_documents,
        f"map/countries -> {with_country} of {total_documents} record(s) carry a country",
        f"map/countries inconsistent: {with_country} > {total_documents}",
    )
    probe.expect(
        all(
            len(row["country_code"]) == 2 and row["country_code"].isupper()
            for row in countries
        ),
        f"map/countries -> {len(countries)} code(s), all ISO-2 uppercase",
        f"map/countries has a malformed code: {describe(countries[:3])}",
    )
    probe.expect(
        bool(map_body.get("notes")),
        "map/countries states what the geography is not",
        "map/countries returned no explanatory notes",
    )

    minerals = client.get("/api/v1/minerals", params={"limit": 1}).json()
    if minerals.get("items"):
        mineral_id = minerals["items"][0]["id"]
        scoped = client.get("/api/v1/map/countries", params={"mineral_id": mineral_id}).json()
        probe.expect(
            scoped.get("filters", {}).get("mineral_id") == mineral_id,
            "map/countries echoes the mineral filter it applied",
            f"map/countries did not echo the filter: {scoped.get('filters')}",
        )
    else:
        probe.warn("no minerals in the catalog - skipping the scoped map check")

    stale = client.get("/api/v1/map/countries", params={"mineral_id": "not-a-uuid"})
    probe.expect(
        stale.status_code == 200 and stale.json().get("filters", {}).get("mineral_id") is None,
        "map/countries treats a malformed entity id as no filter (200)",
        f"map/countries -> {stale.status_code} on a malformed id",
    )

    empty = client.get("/api/v1/map/countries", params={"year_from": 2085, "year_to": 2090}).json()
    probe.expect(
        empty.get("total_documents") == 0 and empty.get("countries") == [],
        "map/countries reports an empty scope honestly (no records in 2085-2090)",
        f"map/countries invented data for an empty scope: {describe(empty)}",
    )


# ---------------------------------------------------------------------------
# Write paths, cleaned up after themselves
# ---------------------------------------------------------------------------


def research_session_roundtrip(client: httpx.Client, probe: Probe) -> None:
    print("-- research sessions (create -> reopen -> delete) --")
    payload = {
        "question": "What evidence exists about lithium extraction and recycling?",
        "analysis_mode": "evidence_review",
        "max_records": 5,
        "use_ai": False,
    }
    created = client.post("/api/v1/research/sessions", json=payload)
    if not probe.expect(
        created.status_code == 200,
        "POST /research/sessions -> 200",
        f"POST /research/sessions -> {created.status_code}: {created.text[:200]}",
    ):
        return
    body = created.json()
    status = body.get("status")
    session_id = body.get("id")
    evidence_count = body.get("evidence_count")
    ai_used = body.get("ai_used")
    probe.expect(
        status in RESEARCH_STATUSES,
        f"session status={status} (evidence={evidence_count}, ai_used={ai_used})",
        f"session status '{status}' is not one of {sorted(RESEARCH_STATUSES)}",
    )
    if status == "failed":
        probe.warn(f"session reports failed: {body.get('messages')}")
    if status == "insufficient_evidence":
        probe.warn("session reports insufficient_evidence (the scope returned no records)")
    probe.expect(
        body.get("scheduling_active") is False,
        "session payload states scheduling_active=false",
        f"scheduling_active is not false: {body.get('scheduling_active')}",
    )

    reopened = client.get(f"/api/v1/research/sessions/{session_id}")
    if probe.expect(
        reopened.status_code == 200,
        "reopen session -> 200",
        f"reopen session -> {reopened.status_code}",
    ):
        probe.expect(
            reopened.json().get("question") == payload["question"],
            "reopened report keeps the stored question",
            "reopened question differs from the stored one",
        )

    listed = client.get("/api/v1/research/sessions", params={"limit": 5}).json()
    probe.expect(
        "items" in listed and listed.get("total", 0) >= 1,
        f"sessions list -> total={listed.get('total')}",
        f"sessions list malformed: {describe(listed)}",
    )

    deleted = client.delete(f"/api/v1/research/sessions/{session_id}")
    gone = client.get(f"/api/v1/research/sessions/{session_id}")
    probe.expect(
        deleted.status_code == 200 and gone.status_code == 404,
        "delete session -> gone (404 on reopen)",
        f"session cleanup failed ({deleted.status_code}/{gone.status_code})",
    )


def alerts_roundtrip(client: httpx.Client, probe: Probe) -> None:
    print("-- alerts (create -> check -> patch -> delete) --")
    listing = client.get("/api/v1/alerts").json()
    probe.expect(
        listing.get("scheduling_active") is False,
        f"alerts list states scheduling_active=false (total={listing.get('total')})",
        f"alerts list scheduling_active is not false: {describe(listing)}",
    )

    missing = client.get(f"/api/v1/alerts/{uuid.uuid4()}")
    probe.expect(
        missing.status_code == 404,
        "unknown alert -> 404",
        f"unknown alert returned {missing.status_code}",
    )

    created = client.post(
        "/api/v1/alerts",
        json={"name": "e2e probe alert", "alert_type": "query", "query": "cobalt"},
    )
    if not probe.expect(
        created.status_code == 201,
        "POST /alerts -> 201",
        f"POST /alerts -> {created.status_code}: {created.text[:200]}",
    ):
        return
    body = created.json()
    alert_id = body.get("id")
    probe.expect(
        body.get("enabled") is True,
        "created alert is enabled",
        "created alert is not enabled",
    )

    detail = client.get(f"/api/v1/alerts/{alert_id}")
    probe.expect(
        detail.status_code == 200,
        "alert detail -> 200",
        f"alert detail -> {detail.status_code}",
    )

    checked = client.post(f"/api/v1/alerts/{alert_id}/check")
    if probe.expect(
        checked.status_code == 200,
        "POST /alerts/{id}/check -> 200",
        f"check -> {checked.status_code}: {checked.text[:200]}",
    ):
        result = checked.json()
        matches = result.get("matches", result.get("match_count"))
        last_checked = result.get("last_checked_at")
        probe.ok(f"check evaluated now: matches={matches} last_checked_at={last_checked}")

    disabled = client.patch(f"/api/v1/alerts/{alert_id}", json={"enabled": False})
    if probe.expect(
        disabled.status_code == 200,
        "PATCH enabled=false -> 200",
        f"PATCH -> {disabled.status_code}: {disabled.text[:200]}",
    ):
        probe.expect(
            disabled.json().get("enabled") is False,
            "patched alert is disabled",
            "patched alert still reports enabled",
        )

    checked_disabled = client.post(f"/api/v1/alerts/{alert_id}/check")
    probe.expect(
        checked_disabled.status_code == 409,
        "check on disabled alert -> 409 (never silently evaluated)",
        f"check on disabled alert returned {checked_disabled.status_code}",
    )

    deleted = client.delete(f"/api/v1/alerts/{alert_id}")
    gone = client.get(f"/api/v1/alerts/{alert_id}")
    probe.expect(
        deleted.status_code == 200 and gone.status_code == 404,
        "delete alert -> gone (404 on reopen)",
        f"alert cleanup failed ({deleted.status_code}/{gone.status_code})",
    )


# ---------------------------------------------------------------------------
# Catalog, entities, assistant, graph
# ---------------------------------------------------------------------------


def catalog_entities_assistant_probe(client: httpx.Client, probe: Probe) -> None:
    print("-- catalog, entities, assistant --")
    for path in ("/api/v1/minerals", "/api/v1/technologies", "/api/v1/organisations"):
        response = client.get(path, params={"limit": 3})
        if probe.expect(
            response.status_code == 200,
            f"{path} -> 200",
            f"{path} -> {response.status_code}: {response.text[:200]}",
        ):
            body = response.json()
            probe.expect(
                "items" in body and "applied_entity_type" in body,
                f"{path} -> {len(body.get('items', []))} items (total={body.get('total')})",
                f"{path} malformed: {describe(body)}",
            )

    entities = client.get("/api/v1/entities", params={"limit": 5}).json()
    items = entities.get("items", [])
    probe.expect(
        "items" in entities,
        f"entities -> total={entities.get('total')}",
        f"entities malformed: {describe(entities)}",
    )

    if items:
        entity = items[0]
        entity_id = entity["id"]
        detail = client.get(f"/api/v1/entities/{entity_id}")
        detail_ok = detail.status_code == 200
        name_matches = detail.json().get("canonical_name") == entity["canonical_name"]
        probe.expect(
            detail_ok and name_matches,
            f"entity detail -> {entity['entity_type']} '{entity['canonical_name']}'",
            f"entity detail -> {detail.status_code}",
        )
        docs = client.get(f"/api/v1/entities/{entity_id}/documents", params={"limit": 3}).json()
        probe.expect(
            "items" in docs,
            f"entity documents -> total={docs.get('total')}",
            f"entity documents malformed: {describe(docs)}",
        )
    else:
        probe.warn("no entities in the corpus - skipping entity detail checks")

    ask = client.post(
        "/api/v1/assistant/ask",
        json={"question": "What does the indexed corpus say about lithium extraction?"},
    )
    if not probe.expect(
        ask.status_code == 200,
        f"POST /assistant/ask -> {ask.status_code}",
        f"assistant -> {ask.status_code}: {ask.text[:200]}",
    ):
        return
    body = ask.json()
    status = body.get("status")
    if status == "answered":
        citations = body.get("citations", [])
        probe.expect(
            len(citations) > 0,
            f"assistant answered with {len(citations)} citations",
            "assistant claims 'answered' with zero citations",
        )
    elif status in ASSISTANT_STATUSES:
        fallback = str(body.get("message"))[:100]
        probe.warn(f"assistant status={status} (honest fallback): {fallback}")
    else:
        probe.fail(f"assistant status '{status}' is not one of {sorted(ASSISTANT_STATUSES)}")


def graph_probe(client: httpx.Client, probe: Probe) -> None:
    print("-- graph --")
    rels = client.get("/api/v1/graph/relationships", params={"limit": 5}).json()
    items = rels.get("items", [])
    probe.expect(
        "items" in rels,
        f"graph/relationships -> total={rels.get('total')}",
        f"graph/relationships malformed: {describe(rels)}",
    )

    if items:
        detail = client.get(f"/api/v1/graph/relationships/{items[0]['id']}")
        detail_ok = detail.status_code == 200
        has_evidence = "evidence" in detail.json()
        predicate = items[0]["predicate"]
        probe.expect(
            detail_ok and has_evidence,
            f"relationship detail -> 200 with evidence (predicate={predicate})",
            f"relationship detail -> {detail.status_code}",
        )
    else:
        probe.warn("no relationships in the graph yet - skipping relationship detail check")

    minerals = client.get("/api/v1/minerals", params={"limit": 1}).json()
    if minerals.get("items"):
        entity_id = minerals["items"][0]["id"]
        hood = client.get(f"/api/v1/graph/entities/{entity_id}/neighborhood", params={"depth": 1})
        if probe.expect(
            hood.status_code == 200,
            "neighborhood -> 200",
            f"neighborhood -> {hood.status_code}: {hood.text[:200]}",
        ):
            body = hood.json()
            node_count = len(body.get("nodes", []))
            edge_count = len(body.get("edges", []))
            probe.expect(
                "nodes" in body and "edges" in body,
                f"neighborhood -> {node_count} nodes / {edge_count} edges",
                f"neighborhood malformed: {describe(body)}",
            )
    else:
        probe.warn("no minerals in the catalog - skipping neighborhood check")


if __name__ == "__main__":
    raise SystemExit(main())
