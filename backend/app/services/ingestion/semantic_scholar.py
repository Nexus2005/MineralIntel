"""Semantic Scholar connector — Academic Graph papers, 1 request/second.

Verified contract this implementation depends on:

* Base ``https://api.semanticscholar.org/graph/v1``; ``GET /paper/search``.
* The approved key travels in the **``x-api-key`` header**, never a query
  parameter. The approved quota is **1 request per second, cumulative across
  every endpoint**, so the connector throttles *below* that (default 1.1s) —
  exceeding it earns HTTP 429, which the runner then has to back off from.
* ``total`` is an upstream relevance estimate and is reported as
  ``total_available`` for information only; it is never stored as a count.
* A paper with no ``abstract`` is normal, so the mapper records a note instead
  of failing.
* There is **no full text**: only metadata plus a link to the landing page.

Docs: https://api.semanticscholar.org/api-docs/graph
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

BASE_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
MAX_LIMIT = 100
MIN_REQUEST_INTERVAL_SECONDS = 1.05

FIELDS = (
    "paperId,externalIds,title,abstract,venue,publicationVenue,year,publicationDate,"
    "authors,fieldsOfStudy,publicationTypes,journal,openAccessPdf,citationCount,url"
)


def _parse_date(record: dict[str, Any]) -> tuple[date | None, bool]:
    """Return ``(date, is_year_only)``.

    Prefer the precise ``publicationDate``; fall back to ``year``. The boolean
    exists so the mapper can label a 1-January placeholder instead of letting it
    pass as a real day.
    """
    raw = record.get("publicationDate")
    if isinstance(raw, str) and len(raw) >= 10:
        try:
            return date.fromisoformat(raw[:10]), False
        except ValueError:
            pass
    year = record.get("year")
    if isinstance(year, int) and 1500 <= year <= 2100:
        return date(year, 1, 1), True
    return None, False


def _map_document_type(record: dict[str, Any]) -> str:
    types = {str(t).lower() for t in (record.get("publicationTypes") or [])}
    if "dataset" in types:
        return "dataset"
    return "paper"


class SemanticScholarConnector(SourceConnector):
    """Search the Semantic Scholar Academic Graph for papers."""

    name = "Semantic Scholar"
    base_url = "https://www.semanticscholar.org"
    source_type = "api"
    access_method = "REST (Graph API) with x-api-key; quota 1 request/second"

    def __init__(
        self,
        *,
        query: str,
        api_key: str = "",
        year_from: int | None = None,
        fields_of_study: str | None = None,
        open_access_only: bool = False,
        request_interval_seconds: float = MIN_REQUEST_INTERVAL_SECONDS,
        client: httpx.Client | None = None,
    ) -> None:
        self.query = (query or "").strip()
        if not self.query:
            raise PermanentSourceError(
                "Semantic Scholar requires a search query; refusing to fetch everything."
            )
        self.api_key = api_key.strip()
        self.year_from = year_from
        self.fields_of_study = fields_of_study
        self.open_access_only = open_access_only
        self.request_interval_seconds = max(
            request_interval_seconds, MIN_REQUEST_INTERVAL_SECONDS
        )
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=30.0)
        self._last_request_at = 0.0

    def _headers(self) -> dict[str, str]:
        headers = {"User-Agent": "MineralIntel/0.1"}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        return headers

    def build_params(self, *, offset: int, limit: int) -> dict[str, str]:
        params = {
            "query": self.query,
            "fields": FIELDS,
            "limit": str(min(limit, MAX_LIMIT)),
            "offset": str(offset),
        }
        if self.year_from is not None:
            params["year"] = f"{self.year_from}-"
        if self.fields_of_study:
            params["fieldsOfStudy"] = self.fields_of_study
        if self.open_access_only:
            params["openAccessPdf"] = ""
        return params

    def fetch_page(self, *, cursor: str | None, limit: int) -> FetchPage:
        self._throttle()
        offset = int(cursor) if cursor else 0
        try:
            response = self._client.get(
                BASE_URL,
                params=self.build_params(offset=offset, limit=limit),
                headers=self._headers(),
            )
        except httpx.HTTPError as exc:
            # Transport failures are transient: retry with back-off rather than
            # aborting the run on one slow or reset connection. This matters most
            # for Semantic Scholar, whose 1 rps quota makes 429s normal.
            raise TransientSourceError(
                f"Semantic Scholar network failure: {exc}"
            ) from exc
        self._raise_for_status(response)
        try:
            body = response.json()
        except ValueError as exc:
            raise PermanentSourceError(
                f"Semantic Scholar returned non-JSON: {exc}"
            ) from exc

        records = [r for r in (body.get("data") or []) if isinstance(r, dict)]
        total = body.get("total")
        seen = offset + len(records)
        if records and isinstance(total, int) and seen < total:
            next_cursor: str | None = str(seen)
        elif records and len(records) >= min(limit, MAX_LIMIT):
            next_cursor = str(seen)
        else:
            next_cursor = None
        return FetchPage(
            records=records,
            next_cursor=next_cursor,
            total_available=total if isinstance(total, int) else None,
        )

    def map_record(self, record: dict[str, Any]) -> MappedRecord:
        paper_id = record.get("paperId")
        if not paper_id:
            raise PermanentSourceError("Semantic Scholar record has no paperId")
        title = record.get("title")
        if not title:
            raise PermanentSourceError(f"Semantic Scholar paper {paper_id} has no title")

        published, year_only = _parse_date(record)
        notes: list[str] = []
        if not record.get("abstract"):
            notes.append(
                "Semantic Scholar returned no abstract for this paper "
                "(restricted abstracts are omitted upstream)."
            )
        if year_only and published is not None:
            notes.append(
                f"Only the publication year {published.year} was available, so the "
                "stored date is 1 January — a placeholder, not a precise date."
            )

        external = record.get("externalIds") or {}
        pdf = (record.get("openAccessPdf") or {}).get("url")
        venue = record.get("venue") or (record.get("journal") or {}).get("name")

        values = {
            "title": title,
            "abstract": record.get("abstract"),
            "document_type": _map_document_type(record),
            "publication_date": published,
            "source_url": record.get("url")
            or f"https://www.semanticscholar.org/paper/{paper_id}",
            "license": "Metadata via Semantic Scholar API; see the publisher for full text",
            "attribution": "Semantic Scholar (Allen Institute for AI)",
            "doi": external.get("DOI"),
            "raw_metadata": {
                "paper_id": paper_id,
                "external_ids": external,
                "venue": venue,
                "authors": [
                    a.get("name") for a in (record.get("authors") or []) if a.get("name")
                ],
                "fields_of_study": record.get("fieldsOfStudy") or [],
                "publication_types": record.get("publicationTypes") or [],
                "citation_count": record.get("citationCount"),
                "open_access_pdf": pdf,
                "year": record.get("year"),
                "source": "semantic_scholar",
            },
        }
        return MappedRecord(source_record_id=paper_id, values=values, notes=notes)

    def describe_config(self, **config: Any) -> dict[str, Any]:
        return {
            "query": self.query,
            "year_from": self.year_from,
            "fields_of_study": self.fields_of_study,
            "open_access_only": self.open_access_only,
            "request_interval_seconds": self.request_interval_seconds,
            "key_configured": bool(self.api_key),
            **config,
        }

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < self.request_interval_seconds:
            time.sleep(self.request_interval_seconds - elapsed)
        self._last_request_at = time.monotonic()

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        if response.status_code < 400:
            return
        detail = (response.text or "")[:200].replace("\n", " ")
        if response.status_code == 400:
            raise PermanentSourceError(
                f"Semantic Scholar rejected the query (400): {detail}", status_code=400
            )
        if response.status_code in (401, 403):
            raise PermanentSourceError(
                "Semantic Scholar denied access "
                f"({response.status_code}); check SEMANTIC_SCHOLAR_API_KEY. {detail}",
                status_code=response.status_code,
            )
        if response.status_code == 429:
            raise RateLimitedError(
                "Semantic Scholar rate limit hit (429). The approved quota is 1 request "
                f"per second cumulative, so back off. {detail}"
            )
        if response.status_code >= 500:
            raise TransientSourceError(
                f"Semantic Scholar server error ({response.status_code}): {detail}",
                status_code=response.status_code,
            )
        raise PermanentSourceError(
            f"unexpected Semantic Scholar status {response.status_code}: {detail}",
            status_code=response.status_code,
        )

