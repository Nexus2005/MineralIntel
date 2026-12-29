"""Connector tests for the sources added 2026-09-21.

Every test uses a mocked HTTP transport, so the suite proves the *mapping and
error-classification* logic without spending anyone's quota. The properties that
matter and are asserted here:

* each source maps its own record shape onto the constrained ``documents`` domain
  (document_type stays inside the allowed set);
* a missing abstract produces a **note**, not a failure, and never invented text;
* a rate limit becomes ``RateLimitedError`` (retryable) while a bad request
  becomes ``PermanentSourceError`` (never retried);
* arXiv enforces its documented 3-second floor even if configuration asks for less;
* data.gov.in produces a deterministic id, so re-ingestion is idempotent.
"""

from __future__ import annotations

import httpx
import pytest

from app.services.ingestion.arxiv import MIN_REQUEST_INTERVAL_SECONDS, ArxivConnector
from app.services.ingestion.base import (
    PermanentSourceError,
    RateLimitedError,
    TransientSourceError,
)
from app.services.ingestion.cordis import CordisConnector
from app.services.ingestion.datagovin import DataGovInConnector
from app.services.ingestion.kaggle import KaggleConnector
from app.services.ingestion.registry import (
    SOURCE_KEYS,
    SourceNotConfigured,
    build_connector,
    get_spec,
    source_status,
)
from app.services.ingestion.semantic_scholar import SemanticScholarConnector

ALLOWED_TYPES = {"patent", "paper", "report", "project", "geological", "dataset"}

ARXIV_FEED = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:arxiv="http://arxiv.org/schemas/atom"
      xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">
  <opensearch:totalResults>42</opensearch:totalResults>
  <entry>
    <id>http://arxiv.org/abs/2401.01234v1</id>
    <published>2024-01-02T00:00:00-05:00</published>
    <updated>2024-01-03T00:00:00-05:00</updated>
    <title>Lithium recovery from brine   using membranes</title>
    <summary>We study selective lithium recovery.</summary>
    <author><name>A. Researcher</name></author>
    <author><name>B. Scientist</name></author>
    <arxiv:primary_category term="cond-mat.mtrl-sci"/>
    <category term="cond-mat.mtrl-sci"/>
    <link href="http://arxiv.org/abs/2401.01234v1" rel="alternate"/>
    <link title="pdf" href="http://arxiv.org/pdf/2401.01234v1" rel="related"/>
  </entry>
</feed>
"""


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


# --------------------------------------------------------------------- arXiv


def _fake_sleep(recorded: list[float]):
    def _sleep(seconds: float) -> None:
        recorded.append(seconds)
    return _sleep


def test_arxiv_requires_a_scope():
    """An unbounded arXiv fetch must be refused before any request is sent."""
    connector = ArxivConnector(query="", categories=[])
    with pytest.raises(PermanentSourceError):
        connector.build_search_query()


def test_arxiv_enforces_the_documented_three_second_floor():
    """Configuration may ask for a faster cadence; the floor wins."""
    fast = ArxivConnector(query="lithium", request_interval_seconds=0.1)
    assert fast.request_interval_seconds == MIN_REQUEST_INTERVAL_SECONDS
    slow = ArxivConnector(query="lithium", request_interval_seconds=5.0)
    assert slow.request_interval_seconds == 5.0


def test_arxiv_parses_the_atom_feed_and_maps_to_a_paper():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["search_query"]
        return httpx.Response(200, text=ARXIV_FEED)

    connector = ArxivConnector(query="lithium", client=_client(handler))
    connector._throttle = lambda: None  # type: ignore[method-assign]
    page = connector.fetch_page(cursor=None, limit=10)

    assert page.total_available == 42
    assert len(page.records) == 1
    record = page.records[0]
    assert record["id"] == "2401.01234v1"

    mapped = connector.map_record(record)
    assert mapped.values["document_type"] in ALLOWED_TYPES
    assert mapped.values["document_type"] == "paper"
    # Whitespace inside the Atom title is normalised, not stored verbatim.
    assert mapped.values["title"] == "Lithium recovery from brine using membranes"
    assert mapped.values["publication_date"].isoformat() == "2024-01-02"
    assert mapped.values["doi"] is None
    assert mapped.values["raw_metadata"]["peer_reviewed"] is False
    assert any("preprint" in note for note in mapped.notes)


def test_arxiv_403_is_permanent_and_names_the_terms_of_use():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text="forbidden")

    connector = ArxivConnector(query="lithium", client=_client(handler))
    connector._throttle = lambda: None  # type: ignore[method-assign]
    with pytest.raises(PermanentSourceError) as excinfo:
        connector.fetch_page(cursor=None, limit=10)
    assert excinfo.value.permanent is True
    assert "Terms of Use" in str(excinfo.value)


def test_arxiv_429_is_retryable():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="slow down")

    connector = ArxivConnector(query="lithium", client=_client(handler))
    connector._throttle = lambda: None  # type: ignore[method-assign]
    with pytest.raises(RateLimitedError):
        connector.fetch_page(cursor=None, limit=10)

    with pytest.raises(RateLimitedError):
        connector.fetch_page(cursor=None, limit=10)


# ---------------------------------------------------------- Semantic Scholar


def _s2_record() -> dict:
    return {
        "paperId": "abc123def456",
        "title": "Cobalt supply chain resilience",
        "abstract": "We analyse cobalt supply chains.",
        "year": 2023,
        "publicationDate": "2023-06-15",
        "venue": "Resources Policy",
        "externalIds": {"DOI": "10.1016/j.resourpol.2023.101", "CorpusId": 987654},
        "authors": [{"name": "C. Analyst"}, {"name": "D. Miner"}],
        "citationCount": 12,
        "referenceCount": 30,
        "isOpenAccess": True,
        "openAccessPdf": {"url": "https://example.org/cobalt.pdf"},
        "fieldsOfStudy": ["Economics"],
        "publicationTypes": ["JournalArticle"],
    }


def test_semantic_scholar_maps_a_paper_and_keeps_the_doi():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-api-key"] == "test-key"
        return httpx.Response(200, json={"data": [_s2_record()], "next": 1})

    connector = SemanticScholarConnector(
        query="cobalt", api_key="test-key", client=_client(handler)
    )
    connector._throttle = lambda: None  # type: ignore[method-assign]
    page = connector.fetch_page(cursor=None, limit=10)

    assert len(page.records) == 1
    mapped = connector.map_record(page.records[0])
    assert mapped.values["document_type"] == "paper"
    assert mapped.values["doi"] == "10.1016/j.resourpol.2023.101"
    assert mapped.values["publication_date"].isoformat() == "2023-06-15"
    assert mapped.values["raw_metadata"]["citation_count"] == 12
    assert mapped.values["abstract"] == "We analyse cobalt supply chains."


def test_semantic_scholar_year_only_record_uses_a_honest_placeholder():
    """A year without a day is stored as Jan 1 - and flagged in a note."""
    record = _s2_record()
    record["publicationDate"] = None

    connector = SemanticScholarConnector(
        query="cobalt", api_key="test-key", client=_client(lambda r: httpx.Response(200, json={"data": []}))
    )
    mapped = connector.map_record(record)
    assert mapped.values["publication_date"].isoformat() == "2023-01-01"
    assert any("1 January" in n for n in mapped.notes)


def test_semantic_scholar_missing_abstract_becomes_a_note():
    record = _s2_record()
    record["abstract"] = None

    connector = SemanticScholarConnector(
        query="cobalt", api_key="test-key", client=_client(lambda r: httpx.Response(200, json={"data": []}))
    )
    mapped = connector.map_record(record)
    assert mapped.values["abstract"] is None
    assert any("no abstract" in n for n in mapped.notes)


def test_semantic_scholar_429_is_retryable():
    connector = SemanticScholarConnector(
        query="cobalt",
        api_key="test-key",
        client=_client(lambda r: httpx.Response(429, text="slow")),
    )
    connector._throttle = lambda: None  # type: ignore[method-assign]
    with pytest.raises(RateLimitedError):
        connector.fetch_page(cursor=None, limit=10)


def test_semantic_scholar_403_is_permanent():
    connector = SemanticScholarConnector(
        query="cobalt",
        api_key="test-key",
        client=_client(lambda r: httpx.Response(403, text="forbidden")),
    )
    connector._throttle = lambda: None  # type: ignore[method-assign]
    with pytest.raises(PermanentSourceError):
        connector.fetch_page(cursor=None, limit=10)



# --------------------------------------------------------------------- CORDIS


def _cordis_hit(project: dict) -> dict:
    """One ``hits.hit[]`` entry the way the public CORDIS search nests them."""
    return {"@attributes": {"score": "10.7"}, "project": project}


def _cordis_body(records: list[dict], total: str = "3490") -> dict:
    """The verified envelope: hits + a string total under ``result.header``."""
    return {
        "hits": {"hit": [_cordis_hit(r) for r in records]},
        "result": {
            "header": {
                "numHits": str(len(records)),
                "totalHits": total,
                "records": f"1-{len(records)}",
            }
        },
    }


def _cordis_project() -> dict:
    return {
        "contenttype": "project",
        "rcn": "214467",
        "id": "776473",
        "title": "first of a kind commercial Compact system for the efficient Recovery Of CObalt",
        "acronym": "CROCODILE",
        "status": "Ongoing",
        "startDate": "2018-06-01",
        "endDate": "2022-11-30",
        "totalCost": "14623772.15",
        "ecMaxContribution": "11625289.01",
        "frameworkProgramme": None,
        "objective": "Recovery of cobalt from primary and secondary European sources.",
        "teaser": "Recovery of cobalt from primary and secondary European sources...",
        "participants": None,
    }


def test_cordis_maps_projects_to_the_project_document_type():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["format"] == "json"
        assert "api-key" not in request.url.params  # public endpoint, key optional
        return httpx.Response(200, json=_cordis_body([_cordis_project()], total="3490"))

    connector = CordisConnector(api_key="", client=_client(handler))
    page = connector.fetch_page(cursor=None, limit=10)

    assert page.total_available == 3490  # string "3490" in, int out
    assert len(page.records) == 1
    mapped = connector.map_record(page.records[0])
    assert mapped.values["document_type"] == "project"
    assert mapped.values["title"].startswith("first of a kind commercial Compact")
    assert mapped.values["publication_date"].isoformat() == "2018-06-01"
    assert mapped.source_record_id == "214467"  # rcn wins over the GA id
    assert mapped.values["raw_metadata"]["rcn"] == "214467"
    assert "cobalt" in (mapped.values["abstract"] or "").lower()


def test_cordis_accepts_every_content_type_the_index_mixes_in():
    """The index returns project/result/article payloads under different keys."""
    report = {
        "contenttype": "result",
        "rcn": "1056997",
        "id": "963281_PS",
        "title": "Periodic Reporting for period 1 - SOLVOLi",
        "teaser": "Rechargeable lithium-ion batteries are behind our mobile devices...",
        "objective": None,
    }
    body = {
        "hits": {
            "hit": [
                {"@attributes": {"score": "1"}, "project": _cordis_project()},
                {"@attributes": {"score": "2"}, "result": report},
            ]
        },
        "result": {"header": {"totalHits": "3490"}},
    }
    connector = CordisConnector(
        api_key="",
        client=_client(lambda r: httpx.Response(200, json=body)),
    )
    page = connector.fetch_page(cursor=None, limit=10)
    assert len(page.records) == 2
    mapped = connector.map_record(page.records[1])
    assert mapped.source_record_id == "1056997"
    # A periodic report has no objective; the teaser stands in, and the note
    # records that this hit was not a project record itself.
    assert "lithium-ion" in (mapped.values["abstract"] or "")
    assert any("content type 'result'" in note for note in mapped.notes)


def test_cordis_handles_content_as_a_nested_shape():
    """Some CORDIS shapes nest text under {'content': ...}; flatten instead of storing a dict."""
    project = _cordis_project()
    project["objective"] = {"content": "Nested objective text."}

    connector = CordisConnector(
        api_key="cordis-key",
        client=_client(lambda r: httpx.Response(200, json={"results": [], "total": 0})),
    )
    mapped = connector.map_record(project)
    assert "Nested objective text." in mapped.values["abstract"]


def test_cordis_403_names_the_key_request_address():
    connector = CordisConnector(
        api_key="cordis-key",
        client=_client(lambda r: httpx.Response(403, text="forbidden")),
    )
    with pytest.raises(PermanentSourceError) as excinfo:
        connector.fetch_page(cursor=None, limit=10)
    assert "cordis@publications.europa.eu" in str(excinfo.value)


def test_cordis_and_kaggle_request_the_requested_limit_not_the_whole_page():
    """A small ``limit`` must shrink the page size actually requested.

    Both connectors used to send their full configured page size regardless of
    ``limit``, so ``--limit 2`` fetched 50-100 records and the runner's
    ``max_pages`` math stored multiples of what was asked for.
    """

    def handler(request: httpx.Request) -> httpx.Response:
        seen_sizes[request.url.params["num"] if "num" in request.url.params else "k"] = (
            request.url.params.get("num") or request.url.params.get("pageSize")
        )
        return httpx.Response(200, json={"results": [], "total": 0})

    seen_sizes: dict = {}
    cordis = CordisConnector(api_key="cordis-key", client=_client(handler))
    cordis.fetch_page(cursor=None, limit=2)
    assert seen_sizes["2"] == "2"

    def kaggle_handler(request: httpx.Request) -> httpx.Response:
        seen_sizes["kaggle"] = request.url.params["pageSize"]
        return httpx.Response(200, json=[])

    kaggle = KaggleConnector(
        search="minerals", api_token="kaggle-token", client=_client(kaggle_handler)
    )
    kaggle.fetch_page(cursor=None, limit=2)
    assert seen_sizes["kaggle"] == "2"
    # Without an explicit limit the configured page size still applies.
    assert cordis.build_params(page=1, limit=10_000)["num"] == "50"


def test_kaggle_trims_to_limit_when_the_server_ignores_pagesize():
    """Live: Kaggle always returns 20 rows here; the connector must trim.

    Verified 2026-09-22: ``pageSize=2`` on ``/api/v1/datasets/list`` still
    returns 20 records, so the only correct place to honour ``limit`` is the
    connector.
    """
    payload = [{"ref": f"owner/ds-{i}"} for i in range(20)]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    connector = KaggleConnector(
        search="lithium", api_token="kaggle-token", client=_client(handler)
    )
    page = connector.fetch_page(cursor=None, limit=2)
    assert len(page.records) == 2
    assert page.records[0]["ref"] == "owner/ds-0"
    # A full page means there is more to fetch.
    assert page.next_cursor == "2"


# ----------------------------------------------------------------- data.gov.in


def _dgi_record() -> dict:
    """A realistic row: data.gov.in rows are flat field maps, often with no id."""
    return {
        "_resource_id": "930875",
        "_resource_index": 0,
        "mineral": "Lithium",
        "state": "Karnataka",
        "year": "2022-23",
        "unit": "kg",
        "quantity": "4.25",
        "royalty": "0.18",
    }


def test_datagovin_composite_cursor_encodes_resource_and_offset():
    connector = DataGovInConnector(
        api_key="dgi-key",
        resource_ids=["169", "930875"],
        client=_client(lambda r: httpx.Response(200, json={"records": [], "count": 0})),
    )
    assert connector.parse_cursor(None) == (0, 0)
    assert connector.parse_cursor("1:200") == (1, 200)
    assert connector.make_cursor(0, 100) == "0:100"
    # An unparseable cursor degrades to the beginning instead of crashing.
    assert connector.parse_cursor("garbage") == (0, 0)


def test_datagovin_row_id_is_deterministic_so_reingestion_is_idempotent():
    connector = DataGovInConnector(
        api_key="dgi-key", resource_ids=["169"], client=_client(lambda r: httpx.Response(200, json={"records": []}))
    )
    record_id = connector.map_record(_dgi_record()).source_record_id
    again = connector.map_record(dict(_dgi_record())).source_record_id
    assert record_id == again
    # The id is anchored to the resource the row came from.
    assert record_id.startswith("930875:")


def test_datagovin_summary_only_from_real_field_values():
    """No filler: the abstract is composed only from the row's own values."""
    connector = DataGovInConnector(
        api_key="dgi-key", resource_ids=["169"], client=_client(lambda r: httpx.Response(200, json={"records": []}))
    )
    mapped = connector.map_record(_dgi_record())
    assert mapped.values["document_type"] == "report"
    abstract = mapped.values["abstract"] or ""
    assert "Lithium" in abstract
    assert "4.25" in abstract
    # "2022-23" carries a 4-digit year token, so the row is dated 2022.
    assert mapped.values["publication_date"].isoformat() == "2022-01-01"


def test_datagovin_row_without_a_label_fails_loudly():
    """A row with no recognised label is a shape mismatch, not a record to store."""
    connector = DataGovInConnector(
        api_key="dgi-key", resource_ids=["169"], client=_client(lambda r: httpx.Response(200, json={"records": []}))
    )
    with pytest.raises(PermanentSourceError):
        connector.map_record({"_resource_id": "169", "unrecognised": "x"})


def test_datagovin_403_is_permanent():
    connector = DataGovInConnector(
        api_key="dgi-key", resource_ids=["169"], client=_client(lambda r: httpx.Response(403, text="forbidden"))
    )
    with pytest.raises(PermanentSourceError):
        connector.fetch_page(cursor=None, limit=10)


# --------------------------------------------------------------------- Kaggle


def _kaggle_dataset() -> dict:
    return {
        "ref": "someone/critical-minerals-data",
        "title": "Critical Minerals Data",
        "subtitle": "Global production and reserves",
        "category": "Earth Science",
        "usabilityRating": 0.85,
        "totalViews": 1200,
        "voteCount": 45,
        "lastUpdated": "2024-02-20",
    }


def test_kaggle_maps_catalogue_entries_to_the_dataset_type():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer kaggle-token"
        return httpx.Response(200, json=[_kaggle_dataset()])

    connector = KaggleConnector(
        search="critical minerals", api_token="kaggle-token", client=_client(handler)
    )
    page = connector.fetch_page(cursor=None, limit=10)

    assert len(page.records) == 1
    mapped = connector.map_record(page.records[0])
    assert mapped.values["document_type"] == "dataset"
    assert mapped.values["title"] == "Critical Minerals Data"
    assert mapped.values["source_url"] == "https://www.kaggle.com/datasets/someone/critical-minerals-data"
    assert mapped.values["publication_date"].isoformat() == "2024-02-20"
    assert mapped.values["raw_metadata"]["ref"] == "someone/critical-minerals-data"


def test_kaggle_abstract_comes_from_metadata_not_filler():
    """No subtitle in, no abstract out - and a note instead of invented text."""
    record = _kaggle_dataset()
    record["subtitle"] = None

    connector = KaggleConnector(
        search="critical minerals",
        api_token="kaggle-token",
        client=_client(lambda r: httpx.Response(200, json=[_kaggle_dataset()])),
    )
    mapped = connector.map_record(record)
    assert mapped.values["abstract"] is None
    assert any("no subtitle" in n for n in mapped.notes)

    with_sub = connector.map_record(_kaggle_dataset())
    assert "Global production and reserves" in (with_sub.values["abstract"] or "")


def test_kaggle_401_is_permanent_and_names_the_credential():
    connector = KaggleConnector(
        search="critical minerals",
        api_token="kaggle-token",
        client=_client(lambda r: httpx.Response(401, text="unauthorized")),
    )
    with pytest.raises(PermanentSourceError) as excinfo:
        connector.fetch_page(cursor=None, limit=10)
    assert "KAGGLE_API_TOKEN" in str(excinfo.value)


# ------------------------------------------------------------------- registry


def test_registry_lists_all_eight_sources():
    assert set(SOURCE_KEYS) == {
        "openalex",
        "semantic_scholar",
        "lens",
        "epo_ops",
        "arxiv",
        "cordis",
        "data_gov_in",
        "kaggle",
    }


def test_registry_document_types_stay_in_the_domain():
    from app.services.ingestion.registry import SOURCE_SPECS

    allowed = {"patent", "paper", "report", "project", "geological", "dataset"}
    for spec in SOURCE_SPECS:
        assert spec.document_type in allowed, spec.key


def test_registry_get_spec_unknown_key_raises():
    with pytest.raises(SourceNotConfigured):
        get_spec("not-a-source")


def test_source_status_probes_without_leaking_a_client():
    rows = source_status()
    assert len(rows) == 8
    for row in rows:
        assert {"key", "label", "configured", "detail", "note"} <= set(row)


def test_build_connector_dispatches_each_source():
    from app.services.ingestion.epo_ops import EpoOpsConnector
    from app.services.ingestion.lens import LensPatentConnector
    from app.services.ingestion.openalex import OpenAlexConnector

    assert isinstance(build_connector("openalex", query="lithium"), OpenAlexConnector)
    assert isinstance(build_connector("lens", query="lithium"), LensPatentConnector)
    assert isinstance(build_connector("epo_ops", query="lithium"), EpoOpsConnector)
    assert build_connector("arxiv", query="lithium") is not None
    assert build_connector("semantic_scholar", query="lithium") is not None
    assert build_connector("cordis", query="") is not None
    assert build_connector("data_gov_in", query="") is not None
    assert build_connector("kaggle", query="") is not None


def test_registry_connectors_close_cleanly():
    """Every connector must close its HTTP client without raising."""
    for key in SOURCE_KEYS:
        try:
            connector = build_connector(key, query="probe")
        except SourceNotConfigured:  # pragma: no cover - env is set in this repo
            continue
        connector.close()


def test_cordis_503_is_retryable():
    connector = CordisConnector(
        api_key="cordis-key",
        client=_client(lambda r: httpx.Response(503, text="busy")),
    )
    with pytest.raises(TransientSourceError):
        connector.fetch_page(cursor=None, limit=10)
