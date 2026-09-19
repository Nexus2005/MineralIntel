"""OpenAlex connector tests using a mocked HTTP transport.

These assertions pin the behaviour that matters for quota safety:

* HTTP 400 is **permanent** - retrying a malformed filter can never succeed.
* HTTP 429/5xx are **transient** - retrying can succeed, so they must be distinguishable.
"""

from __future__ import annotations

import httpx
import pytest

from app.services.ingestion.base import (
    PermanentSourceError,
    RateLimitedError,
    TransientSourceError,
)
from app.services.ingestion.openalex import OpenAlexConnector


def make_connector(handler, **kwargs) -> OpenAlexConnector:
    """Build a connector whose HTTP calls are served by `handler`."""
    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    kwargs.setdefault("request_interval_seconds", 0)  # keep tests fast
    return OpenAlexConnector(query="lithium extraction", api_key="test-key", client=client, **kwargs)


def test_fetch_page_sends_expected_query_parameters():
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(dict(request.url.params))
        return httpx.Response(200, json={"meta": {"count": 1}, "results": []})

    connector = make_connector(handler, country_code="IN", from_publication_date="2020-01-01")
    connector.fetch_page(cursor=None, limit=25)

    assert captured["filter"] == (
        "title_and_abstract.search:lithium extraction,"
        "institutions.country_code:IN,from_publication_date:2020-01-01"
    )
    assert captured["per-page"] == "25"
    assert captured["api_key"] == "test-key"
    assert "cursor" not in captured  # first request must not send a cursor


def test_fetch_page_caps_per_page_at_the_documented_maximum():
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(dict(request.url.params))
        return httpx.Response(200, json={"meta": {}, "results": []})

    make_connector(handler).fetch_page(cursor=None, limit=5000)
    assert captured["per-page"] == "100"


def test_fetch_page_sends_the_cursor_on_subsequent_pages():
    captured: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(dict(request.url.params))
        return httpx.Response(
            200, json={"meta": {"next_cursor": "CURSOR-2"}, "results": [{"id": "W1"}]}
        )

    page = make_connector(handler).fetch_page(cursor="CURSOR-1", limit=10)

    assert captured[0]["cursor"] == "CURSOR-1"
    assert page.next_cursor == "CURSOR-2"
    assert page.records == [{"id": "W1"}]


def test_fetch_page_reports_total_available():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"meta": {"count": 513}, "results": []})

    assert make_connector(handler).fetch_page(cursor=None, limit=1).total_available == 513


def test_bad_filter_is_permanent_and_must_not_be_retried():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": "Invalid filter: bogus_filter"})

    with pytest.raises(PermanentSourceError) as excinfo:
        make_connector(handler).fetch_page(cursor=None, limit=10)
    assert excinfo.value.permanent is True
    assert excinfo.value.status_code == 400


def test_quota_exhaustion_is_transient_with_retry_after():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "7"}, json={"error": "rate limited"})

    with pytest.raises(RateLimitedError) as excinfo:
        make_connector(handler).fetch_page(cursor=None, limit=10)

    assert excinfo.value.permanent is False
    assert excinfo.value.retry_after == 7.0


def test_server_error_is_transient():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="upstream down")

    with pytest.raises(TransientSourceError):
        make_connector(handler).fetch_page(cursor=None, limit=10)


def test_unauthorized_is_permanent():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid api key"})

    with pytest.raises(PermanentSourceError) as excinfo:
        make_connector(handler).fetch_page(cursor=None, limit=10)
    assert excinfo.value.status_code == 401


def test_network_failure_is_transient():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out")

    with pytest.raises(TransientSourceError):
        make_connector(handler).fetch_page(cursor=None, limit=10)


def test_non_json_response_is_transient():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>not json</html>")

    with pytest.raises(TransientSourceError):
        make_connector(handler).fetch_page(cursor=None, limit=10)


def test_permanent_and_transient_errors_are_distinguishable():
    """The runner's retry policy depends entirely on this distinction."""
    assert PermanentSourceError("x").permanent is True
    assert RateLimitedError("x").permanent is False
    assert TransientSourceError("x").permanent is False


def test_describe_config_records_the_effective_filter():
    connector = OpenAlexConnector(query="cobalt", country_code="IN", api_key="k")
    config = connector.describe_config(cli_limit=10)

    assert config["query"] == "cobalt"
    assert config["country_code"] == "IN"
    assert "institutions.country_code:IN" in config["filter"]
    assert "api_key" not in config  # secrets must never be persisted in source config
    assert config["cli_limit"] == 10