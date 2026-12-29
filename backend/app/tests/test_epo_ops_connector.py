"""EPO OPS connector tests — request shape, XML parsing and error classification.

Every test uses a mocked HTTP transport, so nothing here spends the account's
Fair-use allowance. The XML fixtures are trimmed copies of **real** OPS payloads
captured during live verification (2026-09-22), including the multi-language
titles and the ``ops:``/``exchange`` namespace split that a naive parser misses.

Properties asserted:
* auth is OAuth2 client-credentials with Basic key:secret, and the token is
  cached so N records do not cost N token requests;
* a page costs one search plus one enrichment per reference (the honest price of
  a real title — OPS search returns references only);
* the English title wins when OPS sends de/fr/en;
* a record with no title is refused rather than stored titleless;
* 404 means "empty result" on search and "document not in OPS" on a publication;
* XML faults (``CLIENT.CQLSyntax``) surface as permanent errors naming the code.
"""

from __future__ import annotations

import httpx
import pytest

from app.services.ingestion.base import (
    PermanentSourceError,
    RateLimitedError,
    TransientSourceError,
)
from app.services.ingestion.epo_ops import (
    AUTH_URL,
    MIN_REQUEST_INTERVAL_SECONDS,
    PUBLICATION_URL,
    SEARCH_URL,
    EpoOpsConnector,
)

SEARCH_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<ops:world-patent-data xmlns="http://www.epo.org/exchange" xmlns:ops="http://ops.epo.org">
  <ops:biblio-search total-result-count="59025" publications-count="2">
    <ops:query syntax="CQL">ti = "lithium ion battery"</ops:query>
    <ops:range begin="1" end="2"/>
    <ops:search-result>
      <ops:publication-reference system="ops.epo.org" family-id="98981463">
        <document-id document-id-type="docdb">
          <country>EP</country><doc-number>4807797</doc-number><kind>A1</kind>
        </document-id>
      </ops:publication-reference>
      <ops:publication-reference system="ops.epo.org" family-id="101217928">
        <document-id document-id-type="docdb">
          <country>WO</country><doc-number>2026186807</doc-number><kind>A1</kind>
        </document-id>
      </ops:publication-reference>
    </ops:search-result>
  </ops:biblio-search>
</ops:world-patent-data>
"""

DOCUMENT_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<ops:world-patent-data xmlns="http://www.epo.org/exchange" xmlns:ops="http://ops.epo.org">
  <exchange-documents>
    <exchange-document system="ops.epo.org" family-id="98981463"
                       country="EP" doc-number="4807797" kind="A1">
      <bibliographic-data>
        <publication-reference>
          <document-id document-id-type="docdb">
            <country>EP</country><doc-number>4807797</doc-number><kind>A1</kind>
            <date>20260916</date>
          </document-id>
        </publication-reference>
        <classifications-ipcr>
          <classification-ipcr sequence="1"><text>H01M 10/ 0562 A I </text></classification-ipcr>
          <classification-ipcr sequence="2"><text>H01M 4/ 131 A I </text></classification-ipcr>
        </classifications-ipcr>
        <invention-title lang="de">POSITIVELEKTRODENVERBUNDMATERIAL EINER BATTERIE</invention-title>
        <invention-title lang="fr">MATERIAU COMPOSITE D'ELECTRODE POSITIVE</invention-title>
        <invention-title lang="en">POSITIVE ELECTRODE COMPOSITE MATERIAL</invention-title>
        <parties>
          <applicants>
            <applicant><applicant-name><name>HON HAI PREC IND CO LTD [TW]</name></applicant-name></applicant>
          </applicants>
          <inventors>
            <inventor><inventor-name><name>HUNG CHEN-TSUNG [TW]</name></inventor-name></inventor>
          </inventors>
        </parties>
      </bibliographic-data>
      <abstract lang="en">
        <p>A positive electrode composite material of a lithium ion battery.</p>
      </abstract>
    </exchange-document>
  </exchange-documents>
</ops:world-patent-data>
"""

AUTH_JSON = {
    "access_token": "PAEdiAtGxy7BztRqBfqz0ZQgAIHf",
    "token_type": "Bearer",
    "expires_in": "1199",
    "api_product_list": ["ops-prod"],
}

FAULT_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<fault xmlns="http://ops.epo.org">
  <code>CLIENT.CQLSyntax</code>
  <message>The query provided is invalid. CQL expression has invalid syntax.</message>
</fault>
"""


def _connector(**overrides) -> EpoOpsConnector:
    defaults = {
        "query": "lithium ion battery",
        "consumer_key": "key",
        "consumer_secret": "secret",
        "country": "EP",
    }
    defaults.update(overrides)
    return EpoOpsConnector(**defaults)


def _routed(handler, *, auth=None, search=None, publication=None) -> httpx.Client:
    """A mock transport that routes by URL so tests never hit the network."""

    def route(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.startswith(AUTH_URL):
            return auth(request) if auth else httpx.Response(200, json=AUTH_JSON)
        if url.startswith(SEARCH_URL):
            return search(request) if search else httpx.Response(200, content=SEARCH_XML)
        if url.startswith(PUBLICATION_URL):
            return (
                publication(request)
                if publication
                else httpx.Response(200, content=DOCUMENT_XML)
            )
        return handler(request) if handler else httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(route))


def _no_sleep(recorded: list[float]):
    def _sleep(seconds: float) -> None:
        recorded.append(seconds)

    return _sleep

# ------------------------------------------------------------------- query


def test_build_cql_searches_title_or_abstract_with_country_filter():
    connector = _connector()
    assert connector.build_cql() == '(ti="lithium ion battery" or ab="lithium ion battery") and pn=EP'


def test_build_cql_without_country_has_no_publication_prefix():
    connector = _connector(country=None)
    assert connector.build_cql() == '(ti="lithium ion battery" or ab="lithium ion battery")'


def test_build_cql_strips_embedded_quotes():
    """A quote inside the query would break the CQL literal; it is neutralised."""
    connector = _connector(query='lithium "ion" battery', country=None)
    assert '"ion"' not in connector.build_cql()
    assert connector.build_cql() == '(ti="lithium ion battery" or ab="lithium ion battery")'


# -------------------------------------------------------------------- auth


def test_access_token_uses_basic_auth_and_is_cached_across_calls():
    calls = {"auth": 0, "search": 0}

    def auth(request: httpx.Request) -> httpx.Response:
        calls["auth"] += 1
        assert request.headers["Authorization"].startswith("Basic ")
        assert request.content == b"grant_type=client_credentials"
        return httpx.Response(200, json=AUTH_JSON)

    def search(request: httpx.Request) -> httpx.Response:
        calls["search"] += 1
        assert request.headers["Authorization"] == f"Bearer {AUTH_JSON['access_token']}"
        return httpx.Response(200, content=SEARCH_XML)

    connector = _connector(
        client=_routed(None, auth=auth, search=search), sleep_fn=_no_sleep([])
    )
    connector.search(offset=0, count=2)
    connector.search(offset=2, count=2)
    # One token for two search pages: the token is cached, not re-requested.
    assert calls == {"auth": 1, "search": 2}


def test_missing_credentials_are_refused_before_any_request():
    with pytest.raises(PermanentSourceError) as excinfo:
        EpoOpsConnector(query="lithium", consumer_key="key", consumer_secret="")
    assert "EPO_OPS_CONSUMER_SECRET" in str(excinfo.value)


def test_auth_401_names_both_credential_variables():
    connector = _connector(
        client=_routed(
            None, auth=lambda r: httpx.Response(401, content=FAULT_XML)
        ),
        sleep_fn=_no_sleep([]),
    )
    with pytest.raises(PermanentSourceError) as excinfo:
        connector.access_token()
    message = str(excinfo.value)
    assert "EPO_OPS_CONSUMER_KEY" in message and "EPO_OPS_CONSUMER_SECRET" in message


# ------------------------------------------------------------------- fetch


def test_fetch_page_costs_one_search_plus_one_enrichment_per_record():
    seen = {"search": 0, "publication": 0, "range": None, "docdb": []}

    def search(request: httpx.Request) -> httpx.Response:
        seen["search"] += 1
        seen["range"] = request.url.params.get("Range")
        seen["q"] = request.url.params.get("q")
        return httpx.Response(200, content=SEARCH_XML)

    def publication(request: httpx.Request) -> httpx.Response:
        seen["publication"] += 1
        seen["docdb"].append(str(request.url).rsplit("/", 2)[-2])
        return httpx.Response(200, content=DOCUMENT_XML)

    connector = _connector(
        client=_routed(None, search=search, publication=publication),
        sleep_fn=_no_sleep([]),
    )
    page = connector.fetch_page(cursor=None, limit=2)

    assert seen["search"] == 1
    assert seen["publication"] == 2  # one bibliographic call per reference
    assert seen["range"] == "1-2"
    assert "(ti=" in seen["q"]  # CQL, not a bare string
    assert seen["docdb"] == ["EP.4807797.A1", "WO.2026186807.A1"]
    assert page.total_available == 59025
    assert len(page.records) == 2
    assert page.next_cursor == "2"


def test_fetch_page_enrichment_can_be_disabled():
    connector = _connector(
        enrich=False,
        client=_routed(
            None,
            publication=lambda r: pytest.fail("no enrichment expected"),
        ),
        sleep_fn=_no_sleep([]),
    )
    page = connector.fetch_page(cursor=None, limit=2)
    assert len(page.records) == 2
    assert page.records[0]["country"] == "EP"  # a reference, not a document


def test_next_cursor_advances_when_more_results_remain():
    connector = _connector(client=_routed(None), sleep_fn=_no_sleep([]))
    # total-result-count is 59025 in the fixture, so 2 returned means more remain.
    assert connector.fetch_page(cursor=None, limit=2).next_cursor == "2"


def test_search_404_is_an_empty_page_not_an_error():
    connector = _connector(
        client=_routed(None, search=lambda r: httpx.Response(404, content=b"")),
        sleep_fn=_no_sleep([]),
    )
    page = connector.fetch_page(cursor=None, limit=2)
    assert page.records == [] and page.total_available == 0 and page.next_cursor is None


def test_publication_404_marks_the_record_unavailable_and_the_mapper_refuses_it():
    connector = _connector(
        client=_routed(
            None,
            publication=lambda r: httpx.Response(404, content=b"not found"),
        ),
        sleep_fn=_no_sleep([]),
    )
    page = connector.fetch_page(cursor=None, limit=2)
    assert all("not found in OPS" in record["unavailable"] for record in page.records)
    with pytest.raises(PermanentSourceError) as excinfo:
        connector.map_record(page.records[0])
    assert "titleless" in str(excinfo.value)

# ------------------------------------------------------------------ parsing


def test_parse_document_prefers_the_english_title_and_reads_real_paths():
    parsed = EpoOpsConnector.parse_document(DOCUMENT_XML)
    assert parsed["country"] == "EP"
    assert parsed["doc_number"] == "4807797"
    assert parsed["kind"] == "A1"
    assert parsed["family_id"] == "98981463"
    assert parsed["title"] == "POSITIVE ELECTRODE COMPOSITE MATERIAL"
    assert parsed["title_langs"] == ["de", "fr", "en"]
    assert "positive electrode composite material" in (parsed["abstract"] or "").lower()
    assert parsed["abstract_lang"] == "en"
    assert parsed["publication_date"] == "20260916"
    assert parsed["applicants"] == ["HON HAI PREC IND CO LTD [TW]"]
    assert parsed["inventors"] == ["HUNG CHEN-TSUNG [TW]"]
    assert parsed["ipcr"] == ["H01M 10/ 0562 A I", "H01M 4/ 131 A I"]


def test_parse_document_survives_a_payload_without_an_exchange_document():
    parsed = EpoOpsConnector.parse_document(
        b'<world-patent-data xmlns="http://www.epo.org/exchange"/>'
    )
    assert "unavailable" in parsed


def test_parse_document_classifies_malformed_xml_as_permanent():
    """Well-formedness is not retryable, so it must not escape as a parser error."""
    with pytest.raises(PermanentSourceError) as excinfo:
        EpoOpsConnector.parse_document(b"<ops:world-patent-data/>")
    assert "not valid XML" in str(excinfo.value)


def test_parse_document_records_a_missing_abstract_but_keeps_the_title():
    payload = DOCUMENT_XML.replace(
        b"""      <abstract lang="en">
        <p>A positive electrode composite material of a lithium ion battery.</p>
      </abstract>
""",
        b"",
    )
    parsed = EpoOpsConnector.parse_document(payload)
    assert parsed["title"] == "POSITIVE ELECTRODE COMPOSITE MATERIAL"
    assert parsed["abstract"] is None


# ------------------------------------------------------------------ mapping


def test_map_record_produces_a_patent_with_provenance():
    record = EpoOpsConnector.parse_document(DOCUMENT_XML)
    connector = _connector()
    mapped = connector.map_record(record)
    assert mapped.source_record_id == "epo:EP.4807797.A1"
    assert mapped.values["document_type"] == "patent"
    assert mapped.values["title"] == "POSITIVE ELECTRODE COMPOSITE MATERIAL"
    assert mapped.values["patent_number"] == "EP4807797"
    assert mapped.values["publication_date"].isoformat() == "2026-09-16"
    assert mapped.values["source_url"].endswith("pn%3DEP4807797")
    assert mapped.values["raw_metadata"]["family_id"] == "98981463"
    assert mapped.values["raw_metadata"]["source"] == "epo_ops"
    assert mapped.notes == []  # everything present: no invented caveats


def test_map_record_notes_a_non_english_publication():
    payload = DOCUMENT_XML.replace(
        b'<invention-title lang="en">POSITIVE ELECTRODE COMPOSITE MATERIAL</invention-title>',
        b"",
    )
    record = EpoOpsConnector.parse_document(payload)
    mapped = _connector().map_record(record)
    assert any("no English title" in note for note in mapped.notes)


def test_map_record_refuses_a_record_without_a_country_or_doc_number():
    with pytest.raises(PermanentSourceError):
        _connector().map_record({"doc_number": "4807797"})


# ------------------------------------------------------------------- errors


def test_cql_syntax_fault_is_permanent_and_names_the_code():
    connector = _connector(
        client=_routed(None, search=lambda r: httpx.Response(400, content=FAULT_XML)),
        sleep_fn=_no_sleep([]),
    )
    with pytest.raises(PermanentSourceError) as excinfo:
        connector.search(offset=0, count=2)
    message = str(excinfo.value)
    assert "CLIENT.CQLSyntax" in message and "search" in message


def test_429_is_retryable():
    connector = _connector(
        client=_routed(
            None,
            search=lambda r: httpx.Response(
                429, text="throttled", headers={"Retry-After": "9"}
            ),
        ),
        sleep_fn=_no_sleep([]),
    )
    with pytest.raises(RateLimitedError):
        connector.search(offset=0, count=2)


@pytest.mark.parametrize("status", [401, 403, 500, 503])
def test_status_classification(status):
    """4xx credential/plan problems are permanent; 5xx is retryable."""
    connector = _connector(
        client=_routed(
            None,
            search=lambda r: httpx.Response(status, content=FAULT_XML),
        ),
        sleep_fn=_no_sleep([]),
    )
    expected = PermanentSourceError if status in (401, 403) else TransientSourceError
    with pytest.raises(expected):
        connector.search(offset=0, count=2)


# --------------------------------------------------------------- discipline


def test_throttle_floor_cannot_be_configured_to_burst():
    fast = EpoOpsConnector(
        query="lithium",
        consumer_key="k",
        consumer_secret="s",
        request_interval_seconds=0.01,
    )
    assert fast.request_interval_seconds == MIN_REQUEST_INTERVAL_SECONDS
    assert EpoOpsConnector(
        query="lithium", consumer_key="k", consumer_secret="s", request_interval_seconds=5.0
    ).request_interval_seconds == 5.0


def test_throttle_sleeps_between_requests():
    slept: list[float] = []
    connector = _connector(client=_routed(None), sleep_fn=_no_sleep(slept))
    connector.search(offset=0, count=2)
    connector.search(offset=2, count=2)
    assert slept and slept[0] == pytest.approx(MIN_REQUEST_INTERVAL_SECONDS)


def test_page_size_is_capped_at_the_documented_range_ceiling():
    connector = _connector(page_size=500)
    assert connector.page_size == 100


def test_describe_config_reports_credentials_present_without_leaking_them():
    config = _connector(consumer_key="super-key", consumer_secret="super-secret").describe_config()
    assert config["credentials_configured"] is True
    assert "super-key" not in str(config) and "super-secret" not in str(config)
