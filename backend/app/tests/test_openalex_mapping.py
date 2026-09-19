"""OpenAlex field-mapping tests (pure functions; no network, no database)."""

from __future__ import annotations

import pytest

from app.services.ingestion.base import PermanentSourceError
from app.services.ingestion.openalex import (
    OpenAlexConnector,
    _map_document_type,
    reconstruct_abstract,
)


def test_reconstruct_abstract_orders_words_by_position():
    # The inverted index maps word -> positions, so naive iteration gives nonsense.
    inverted = {"lithium": [1], "Extraction": [0], "of": [2], "brines": [3]}
    assert reconstruct_abstract(inverted) == "Extraction lithium of brines"


def test_reconstruct_abstract_handles_a_word_appearing_twice():
    inverted = {"the": [0, 2], "brine": [1], "and": [3], "lithium": [4]}
    assert reconstruct_abstract(inverted) == "the brine the and lithium"


@pytest.mark.parametrize("value", [None, {}, []])
def test_reconstruct_abstract_returns_none_when_absent(value):
    # Abstracts are frequently missing upstream, so None is a normal outcome.
    assert reconstruct_abstract(value) is None


def test_reconstruct_abstract_ignores_malformed_entries():
    inverted = {"good": [0], "bad": "not-a-list", "worse": [None, 2]}
    assert reconstruct_abstract(inverted) == "good worse"


@pytest.mark.parametrize(
    ("openalex_type", "expected"),
    [
        ("article", "paper"),
        ("review", "paper"),
        ("preprint", "paper"),
        ("book-chapter", "paper"),
        ("dataset", "dataset"),
        ("report", "report"),
        (None, "paper"),
        ("something-new", "paper"),
    ],
)
def test_document_type_mapping_stays_within_our_domain(openalex_type, expected):
    assert _map_document_type(openalex_type) == expected


SAMPLE_RECORD = {
    "id": "https://openalex.org/W4321597086",
    "doi": "https://doi.org/10.1038/s43017-022-00387-5",
    "title": "Environmental impact of direct lithium extraction from brines",
    "type": "review",
    "publication_date": "2023-01-19",
    "abstract_inverted_index": {"Direct": [0], "lithium": [1], "extraction": [2]},
    "primary_location": {
        "license": "cc-by",
        "landing_page_url": "https://example.org/landing",
        "source": {"display_name": "Nature Reviews Earth & Environment"},
    },
    "open_access": {"oa_status": "hybrid", "oa_url": "https://example.org/oa.pdf"},
    "authorships": [
        {
            "author": {"display_name": "A. Researcher"},
            "institutions": [{"country_code": "IN"}, {"country_code": "GB"}],
        },
        {"author": {"display_name": "B. Scientist"}, "institutions": []},
    ],
}


def _connector() -> OpenAlexConnector:
    return OpenAlexConnector(query="lithium extraction", api_key="test-key")


def test_map_record_produces_document_fields():
    mapped = _connector().map_record(SAMPLE_RECORD)

    assert mapped.source_record_id == "https://openalex.org/W4321597086"
    assert mapped.values["document_type"] == "paper"
    assert mapped.values["title"].startswith("Environmental impact")
    assert mapped.values["abstract"] == "Direct lithium extraction"
    assert str(mapped.values["publication_date"]) == "2023-01-19"
    assert mapped.values["license"] == "cc-by"
    assert mapped.values["attribution"] == "Nature Reviews Earth & Environment"
    assert mapped.values["processing_status"] == "pending"


def test_map_record_strips_doi_url_prefix():
    mapped = _connector().map_record(SAMPLE_RECORD)
    assert mapped.values["doi"] == "10.1038/s43017-022-00387-5"


def test_map_record_prefers_doi_as_the_source_link():
    mapped = _connector().map_record(SAMPLE_RECORD)
    assert mapped.values["source_url"] == "https://doi.org/10.1038/s43017-022-00387-5"


def test_map_record_falls_back_to_record_id_when_no_doi_or_landing_page():
    record = {
        "id": "https://openalex.org/W1",
        "title": "No DOI here",
        "type": "article",
        "primary_location": {},
    }
    mapped = _connector().map_record(record)
    assert mapped.values["source_url"] == "https://openalex.org/W1"
    assert mapped.values["doi"] is None


def test_raw_metadata_preserves_upstream_payload_without_the_inverted_index():
    mapped = _connector().map_record(SAMPLE_RECORD)
    raw = mapped.values["raw_metadata"]

    # The abstract is stored as text, so the index must not be duplicated into JSON.
    assert "abstract_inverted_index" not in raw
    assert raw["_abstract_reconstructed"] is True
    assert raw["type"] == "review"
    assert raw["_authors"] == ["A. Researcher", "B. Scientist"]
    assert raw["_institution_countries"] == ["GB", "IN"]


def test_map_record_records_notes_when_abstract_is_missing():
    record = {"id": "https://openalex.org/W2", "title": "No abstract", "type": "article"}
    mapped = _connector().map_record(record)

    assert mapped.values["abstract"] is None
    assert mapped.values["raw_metadata"]["_abstract_reconstructed"] is False
    assert "no abstract available upstream" in mapped.notes
    assert "no open-access copy" in mapped.notes


def test_map_record_rejects_a_record_without_an_id():
    # Permanent: the same record will never gain an id on retry.
    with pytest.raises(PermanentSourceError):
        _connector().map_record({"title": "nameless"})


def test_abstract_reconstruction_is_a_stored_generated_column_input():
    """A reconstructed abstract must be storable text, not a dict."""
    mapped = _connector().map_record(SAMPLE_RECORD)
    assert isinstance(mapped.values["abstract"], str)