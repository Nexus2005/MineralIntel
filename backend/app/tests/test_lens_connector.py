"""Lens Patents connector tests — mapping and error classification only.

Every test runs against a mocked HTTP transport, so nothing here spends the
trial quota (10 requests/minute, 1,000/month — verified 2026-09-22). The
properties asserted are the ones the platform depends on:

* the request is a POST with a ``Bearer`` Authorization header and an
  Elasticsearch-style bool query with the jurisdiction filter applied;
* patent records map onto ``document_type='patent'`` with a deterministic
  ``lens_id`` source id and a ``patent_number`` of ``<jurisdiction>-<doc_number>``;
* a missing abstract becomes a **note**, never invented text;
* 404 means "no results" (documented Lens semantics) and is an empty page;
* 429 becomes ``RateLimitedError`` while 400/401 become
  ``PermanentSourceError`` (never retried) and 5xx is retryable;
* the connector's throttle floor is 6.5 seconds and configuration cannot lower it.
"""

from __future__ import annotations

import json

import httpx
import pytest

from app.services.ingestion.base import (
    PermanentSourceError,
    RateLimitedError,
    TransientSourceError,
)
from app.services.ingestion.lens import (
    MIN_REQUEST_INTERVAL_SECONDS,
    LensPatentConnector,
)

LENS_RECORD = {
    "lens_id": "063-229-537-064-153",
    "jurisdiction": "IN",
    "doc_number": "202431039149",
    "kind": "A",
    "date_published": "2024-05-31",
    "publication_type": "PATENT_APPLICATION",
    "biblio": {
        "publication_reference": {
            "jurisdiction": "IN",
            "doc_number": "202431039149",
            "kind": "A",
            "date": "2024-05-31",
        },
        "invention_title": [
            {"text": "Online health monitoring in lithium-ion batteries", "lang": "en"}
        ],
        "parties": {
            "applicants": [{"extracted_name": {"value": "JADAVPUR UNIV"}}],
            "inventors": [{"extracted_name": {"value": "SOME INVENTOR"}}],
        },
    },
    "abstract": [{"text": "A battery monitoring method for electric vehicles.", "lang": "en"}],
}


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _ok(body: dict) -> httpx.Client:
    return _client(lambda request: httpx.Response(200, json=body))


def _no_sleep(recorded: list[float]):
    def _sleep(seconds: float) -> None:
        recorded.append(seconds)

    return _sleep

# ------------------------------------------------------------------- request


def test_build_body_sends_bool_query_with_jurisdiction_filter():
    connector = LensPatentConnector(query="lithium extraction", jurisdiction="in")
    body = connector.build_body(offset=0)
    qb = body["query"]["bool"]
    # should-over-title/abstract inside must, jurisdiction term in filter —
    # exactly the structure of the Lens docs' bool examples.
    outer = qb["must"][0]["bool"]
    assert [q["match"] for q in outer["should"]] == [
        {"title": "lithium extraction"},
        {"abstract": "lithium extraction"},
    ]
    assert qb["filter"] == [{"term": {"jurisdiction": "IN"}}]
    assert body["size"] > 0 and body["from"] == 0
    assert body["sort"] == [{"date_published": "desc"}]
    assert "lens_id" in body["include"] and "biblio.invention_title" in body["include"]


def test_fetch_page_posts_bearer_json_and_reads_the_data_envelope():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers.get("Authorization")
        seen["content_type"] = request.headers.get("Content-Type")
        seen["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"total": 106, "data": [LENS_RECORD]})

    connector = LensPatentConnector(
        query="lithium", api_token="lens-token", client=_client(handler)
    )
    page = connector.fetch_page(cursor=None, limit=1)
    assert seen["auth"] == "Bearer lens-token"
    assert seen["content_type"] == "application/json"
    assert seen["body"]["query"]["bool"]["must"][0]["bool"]["should"]
    assert "filter" not in seen["body"]["query"]["bool"]  # no country filter was passed
    assert page.total_available == 106
    assert len(page.records) == 1
    assert page.next_cursor == "1"


def test_fetch_page_stops_when_the_last_page_is_reached():
    body = {"total": 3, "data": [LENS_RECORD]}
    connector = LensPatentConnector(
        query="lithium",
        api_token="t",
        client=_ok(body),
        sleep_fn=_no_sleep([]),
    )
    page = connector.fetch_page(cursor="2", limit=1)
    assert page.next_cursor is None  # 2 + 1 == total: nothing more to fetch


def test_fetch_page_asks_for_the_requested_limit_not_the_whole_page():
    """A small ``limit`` must shrink the request's ``size``.

    The trial plan budgets 100,000 *records* per month; asking for 2 and
    receiving 100 would quietly spend 50x the need.
    """
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["size"] = json.loads(request.content.decode("utf-8"))["size"]
        return httpx.Response(200, json={"total": 1274, "data": [LENS_RECORD]})

    connector = LensPatentConnector(
        query="lithium", api_token="t", client=_client(handler), sleep_fn=_no_sleep([])
    )
    page = connector.fetch_page(cursor=None, limit=2)
    assert seen["size"] == 2
    assert page.total_available == 1274
    # The default (no explicit limit) still uses the configured page size.
    assert LensPatentConnector(query="lithium", api_token="t").build_body(offset=0)[
        "size"
    ] == 50


def test_offset_beyond_10000_stops_without_a_request():
    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover
        raise AssertionError("no request should be sent past the offset cap")

    connector = LensPatentConnector(
        query="lithium", api_token="t", client=_client(handler)
    )
    page = connector.fetch_page(cursor="10000", limit=50)
    assert page.records == [] and page.next_cursor is None

# --------------------------------------------------------------------- mapping


def test_map_record_produces_a_patent_with_provenance():
    connector = LensPatentConnector(query="lithium", api_token="t")
    mapped = connector.map_record(LENS_RECORD)
    assert mapped.source_record_id == "063-229-537-064-153"
    assert mapped.values["document_type"] == "patent"
    assert mapped.values["title"].startswith("Online health monitoring")
    assert mapped.values["abstract"] == "A battery monitoring method for electric vehicles."
    assert mapped.values["publication_date"].isoformat() == "2024-05-31"
    assert mapped.values["patent_number"] == "IN-202431039149"
    assert mapped.values["source_url"] == "https://www.lens.org/lens/patent/063-229-537-064-153"
    assert mapped.values["raw_metadata"]["applicants"] == ["JADAVPUR UNIV"]
    assert mapped.values["raw_metadata"]["source"] == "lens"


def test_missing_abstract_is_a_note_not_invented_text():
    record = {**LENS_RECORD, "abstract": None}
    connector = LensPatentConnector(query="lithium", api_token="t")
    mapped = connector.map_record(record)
    assert mapped.values["abstract"] is None
    assert any("no abstract" in note for note in mapped.notes)


def test_missing_title_and_parties_do_not_crash_the_mapper():
    record = {
        "lens_id": "020-016-842-150-235",
        "jurisdiction": "IN",
        "doc_number": "202331000000",
        "date_published": "2023-02-24",
        "biblio": {"invention_title": [{"text": ""}], "parties": {}},
        "abstract": None,
    }
    connector = LensPatentConnector(query="lithium", api_token="t")
    mapped = connector.map_record(record)
    assert mapped.values["title"] == "Untitled patent"
    assert any("no applicant" in note for note in mapped.notes)

# --------------------------------------------------------------------- errors


def test_404_is_an_empty_result_not_an_error():
    connector = LensPatentConnector(
        query="lithium",
        api_token="t",
        client=_client(lambda r: httpx.Response(404, text="no results")),
        sleep_fn=_no_sleep([]),
    )
    page = connector.fetch_page(cursor=None, limit=10)
    assert page.records == [] and page.total_available is None


def test_429_is_retryable_and_carries_the_retry_after_hint():
    connector = LensPatentConnector(
        query="lithium",
        api_token="t",
        client=_client(
            lambda r: httpx.Response(
                429, text="rate limited", headers={"x-rate-limit-retry-after-seconds": "17"}
            )
        ),
        sleep_fn=_no_sleep([]),
    )
    with pytest.raises(RateLimitedError) as excinfo:
        connector.fetch_page(cursor=None, limit=10)
    assert excinfo.value.retry_after == 17.0


@pytest.mark.parametrize("status", [400, 401, 403, 415])
def test_client_errors_are_permanent(status):
    connector = LensPatentConnector(
        query="lithium",
        api_token="t",
        client=_client(lambda r: httpx.Response(status, text="bad")),
        sleep_fn=_no_sleep([]),
    )
    with pytest.raises(PermanentSourceError):
        connector.fetch_page(cursor=None, limit=10)


def test_5xx_is_retryable():
    connector = LensPatentConnector(
        query="lithium",
        api_token="t",
        client=_client(lambda r: httpx.Response(503, text="busy")),
        sleep_fn=_no_sleep([]),
    )
    with pytest.raises(TransientSourceError):
        connector.fetch_page(cursor=None, limit=10)


def test_missing_token_is_refused_before_any_request():
    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover
        raise AssertionError("no request should be sent without a token")

    connector = LensPatentConnector(query="lithium", client=_client(handler))
    with pytest.raises(PermanentSourceError) as excinfo:
        connector.fetch_page(cursor=None, limit=10)
    assert "LENS_API_TOKEN" in str(excinfo.value)

# --------------------------------------------------------------- discipline


def test_throttle_floor_cannot_be_configured_below_6_5_seconds():
    fast = LensPatentConnector(query="lithium", request_interval_seconds=0.1)
    assert fast.request_interval_seconds == MIN_REQUEST_INTERVAL_SECONDS
    slow = LensPatentConnector(query="lithium", request_interval_seconds=9.0)
    assert slow.request_interval_seconds == 9.0


def test_throttle_sleeps_between_requests():
    slept: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"total": 2, "data": []})

    connector = LensPatentConnector(
        query="lithium",
        api_token="t",
        client=_client(handler),
        sleep_fn=_no_sleep(slept),
    )
    connector.fetch_page(cursor=None, limit=1)
    connector.fetch_page(cursor="0", limit=1)
    assert slept and slept[0] == pytest.approx(MIN_REQUEST_INTERVAL_SECONDS)


def test_query_is_required():
    with pytest.raises(PermanentSourceError):
        LensPatentConnector(query="   ")
