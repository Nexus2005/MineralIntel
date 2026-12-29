"""OpenAlex connector — the platform's first verified real source.

Verified behaviour this implementation depends on (see docs/DATA_SOURCES.md):

* Base URL ``https://api.openalex.org``, ``GET /works``.
* An **API key is required** for usable quota; the legacy ``mailto`` polite pool was
  retired in February 2026 and is ignored. Quota is credit-based: a filtered list call
  costs 10 credits and reports ``cost_usd``.
* ``per_page`` maximum is **100**; deep paging uses an opaque ``cursor`` (``cursor=*``).
* **Abstracts are frequently absent** and, when present, arrive as an *inverted index*
  (``{word: [positions]}``) that must be reconstructed by sorting positions.
* A bad filter returns **400** (permanent — do not retry); quota exhaustion returns
  **429** (transient — back off).
* Full text is unavailable for closed records, so only metadata plus a link to the
  original source is stored.
"""

from __future__ import annotations

import time
from datetime import date
from typing import Any

import httpx

from app.services.ingestion.base import (
    FetchPage,
    MappedRecord,
    PermanentSourceError,
    RateLimitedError,
    SourceConnector,
    TransientSourceError,
)

BASE_URL = "https://api.openalex.org"
WORKS_ENDPOINT = f"{BASE_URL}/works"
MAX_PER_PAGE = 100

# Excluded from raw_metadata because it is reconstructed into `documents.abstract`;
# storing both would duplicate the abstract text.
_RECONSTRUCTED_FIELD = "abstract_inverted_index"


def reconstruct_abstract(inverted_index: dict[str, list[int]] | None) -> str | None:
    """Rebuild plain abstract text from OpenAlex's inverted index.

    Returns None when the source has no abstract for the record, which is common
    (especially for closed-access records), so every caller must handle None.
    """
    if not inverted_index:
        return None

    positioned: list[tuple[int, str]] = []
    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            continue
        for position in positions:
            if isinstance(position, int):
                positioned.append((position, word))

    if not positioned:
        return None

    positioned.sort(key=lambda item: item[0])
    return " ".join(word for _, word in positioned)


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _strip_doi_prefix(doi: str | None) -> str | None:
    if not doi:
        return None
    return doi.replace("https://doi.org/", "").replace("http://doi.org/", "")


def _map_document_type(openalex_type: str | None) -> str:
    """Map OpenAlex's type vocabulary onto our constrained document_type domain."""
    mapping = {
        "article": "paper",
        "review": "paper",
        "preprint": "paper",
        "book-chapter": "paper",
        "book": "paper",
        "letter": "paper",
        "editorial": "paper",
        "dataset": "dataset",
        "report": "report",
    }
    return mapping.get((openalex_type or "").lower(), "paper")


def _first_author_names(record: dict[str, Any]) -> list[str]:
    names: list[str] = []
    for authorship in record.get("authorships") or []:
        author = (authorship or {}).get("author") or {}
        display_name = author.get("display_name")
        if display_name:
            names.append(display_name)
    return names


def _institution_countries(record: dict[str, Any]) -> list[str]:
    codes: set[str] = set()
    for authorship in record.get("authorships") or []:
        for institution in (authorship or {}).get("institutions") or []:
            code = (institution or {}).get("country_code")
            if code:
                codes.add(code)
    return sorted(codes)


class OpenAlexConnector(SourceConnector):
    name = "openalex"
    base_url = BASE_URL
    source_type = "api"
    access_method = "REST"

    def __init__(
        self,
        *,
        query: str,
        api_key: str = "",
        country_code: str | None = None,
        from_publication_date: str | None = None,
        to_publication_date: str | None = None,
        document_type: str | None = None,
        client: httpx.Client | None = None,
        contact_email: str = "",
        request_interval_seconds: float = 0.15,
    ) -> None:
        self.query = query
        self.api_key = api_key
        self.country_code = country_code
        self.from_publication_date = from_publication_date
        self.to_publication_date = to_publication_date
        self.document_type = document_type
        self.contact_email = contact_email
        self.request_interval_seconds = request_interval_seconds

        user_agent = "MineralIntel/0.2 (evidence ingestion)"
        if contact_email:
            user_agent = f"MineralIntel/0.2 (mailto:{contact_email})"

        # A client can be injected so tests can use httpx.MockTransport.
        self._client = client or httpx.Client(
            timeout=30.0, headers={"User-Agent": user_agent}
        )
        self._owns_client = client is None
        self._last_request_at = 0.0

    def build_filter(self) -> str:
        """The OpenAlex filter string. Method-visible so tests can assert on it."""
        parts = [f"title_and_abstract.search:{self.query}"]
        if self.country_code:
            parts.append(f"institutions.country_code:{self.country_code}")
        if self.from_publication_date:
            parts.append(f"from_publication_date:{self.from_publication_date}")
        if self.to_publication_date:
            parts.append(f"to_publication_date:{self.to_publication_date}")
        if self.document_type:
            parts.append(f"type:{self.document_type}")
        return ",".join(parts)

    def fetch_page(self, *, cursor: str | None, limit: int) -> FetchPage:
        per_page = max(1, min(limit, MAX_PER_PAGE))

        params: dict[str, Any] = {
            "filter": self.build_filter(),
            "per-page": per_page,
            "sort": "publication_date:desc",
        }
        if cursor:
            params["cursor"] = cursor
        if self.api_key:
            params["api_key"] = self.api_key

        self._throttle()
        try:
            response = self._client.get(WORKS_ENDPOINT, params=params)
        except httpx.HTTPError as exc:
            raise TransientSourceError(f"network failure: {exc}") from exc

        self._raise_for_status(response)

        try:
            body = response.json()
        except ValueError as exc:
            raise TransientSourceError("response was not valid JSON") from exc

        meta = body.get("meta") or {}
        return FetchPage(
            records=list(body.get("results") or []),
            next_cursor=meta.get("next_cursor"),
            total_available=meta.get("count"),
        )

    def map_record(self, record: dict[str, Any]) -> MappedRecord:
        source_record_id = record.get("id") or ""
        if not source_record_id:
            raise PermanentSourceError("record has no OpenAlex id")

        abstract = reconstruct_abstract(record.get(_RECONSTRUCTED_FIELD))
        title = record.get("title") or record.get("display_name") or "(untitled)"

        primary_location = record.get("primary_location") or {}
        source_info = primary_location.get("source") or {}
        open_access = record.get("open_access") or {}

        # Keep the upstream payload verbatim, minus the field we reconstruct, so a
        # mapping mistake never requires re-fetching the record.
        raw_metadata = {
            key: value for key, value in record.items() if key != _RECONSTRUCTED_FIELD
        }
        # Explicit flag: distinguishes "source has no abstract" from "we failed to parse".
        raw_metadata["_abstract_reconstructed"] = abstract is not None
        raw_metadata["_authors"] = _first_author_names(record)
        raw_metadata["_institution_countries"] = _institution_countries(record)

        notes: list[str] = []
        if abstract is None:
            notes.append("no abstract available upstream")
        if not open_access.get("oa_url"):
            notes.append("no open-access copy")

        values: dict[str, Any] = {
            "document_type": _map_document_type(record.get("type")),
            "title": title,
            "abstract": abstract,
            "publication_date": _parse_date(record.get("publication_date")),
            # We link back to the original source and never redistribute full text.
            "source_url": record.get("doi")
            or primary_location.get("landing_page_url")
            or source_record_id,
            "license": primary_location.get("license"),
            "attribution": source_info.get("display_name"),
            "raw_metadata": raw_metadata,
            "doi": _strip_doi_prefix(record.get("doi")),
            "normalized_title": None,  # filled by the processing layer in Phase 3
            "processing_status": "pending",
        }

        return MappedRecord(
            source_record_id=source_record_id, values=values, notes=notes
        )

    def describe_config(self, **config: Any) -> dict[str, Any]:
        """Non-secret configuration stored on the `sources` row."""
        return {
            "query": self.query,
            "country_code": self.country_code,
            "from_publication_date": self.from_publication_date,
            "document_type": self.document_type,
            "filter": self.build_filter(),
            **config,
        }

    def close(self) -> None:
        """Close the underlying client only if this connector created it."""
        if self._owns_client:
            self._client.close()

    def _throttle(self) -> None:
        """Space requests out: the hard limit is high, but be a good citizen."""
        if self.request_interval_seconds <= 0:
            return
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < self.request_interval_seconds:
            time.sleep(self.request_interval_seconds - elapsed)
        self._last_request_at = time.monotonic()

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        """Translate HTTP failures into permanent vs transient source errors."""
        if response.status_code < 400:
            return

        detail = _error_detail(response)

        if response.status_code == 400:
            # A malformed filter will never succeed on retry: never loop on this.
            raise PermanentSourceError(
                f"OpenAlex rejected the request (400): {detail}", status_code=400
            )
        if response.status_code in (401, 403):
            raise PermanentSourceError(
                f"OpenAlex denied access ({response.status_code}): {detail}",
                status_code=response.status_code,
            )
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After") or ""
            raise RateLimitedError(
                f"OpenAlex rate limit / quota reached (429): {detail}",
                retry_after=(
                    float(retry_after) if retry_after.replace(".", "").isdigit() else None
                ),
            )
        if response.status_code >= 500:
            raise TransientSourceError(
                f"OpenAlex server error ({response.status_code}): {detail}",
                status_code=response.status_code,
            )
        raise PermanentSourceError(
            f"unexpected status {response.status_code}: {detail}",
            status_code=response.status_code,
        )


def _error_detail(response: httpx.Response) -> str:
    """Extract a short, useful message from an OpenAlex error body."""
    try:
        body = response.json()
    except ValueError:
        return (response.text or "")[:200]
    if isinstance(body, dict):
        return str(body.get("error") or body.get("message") or body)[:200]
    return str(body)[:200]