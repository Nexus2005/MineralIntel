"""Lens.org Patents connector — the platform's patent evidence source.

Verified contract this implementation depends on (live probes, 2026-09-22,
project trial token "Patent API - Trial", docs https://docs.api.lens.org):

* Endpoint ``POST https://api.lens.org/patent/search``, ``Content-Type:
  application/json``, token in the **``Authorization: Bearer <token>``**
  header (GET variants exist but POST is the documented rich-query door).
* The request body is an Elasticsearch-style DSL: ``query`` may be a plain
  string or a ``bool`` tree of ``must``/``should``/``filter`` (this connector
  always sends the structured form: a ``should`` over ``title``/``abstract``
  plus optional ``jurisdiction`` filter), with ``size``/``from`` pagination
  and a ``sort`` on ``date_published``.
* The response envelope is ``{"total": int, "data": [ ... ], ...}`` — records
  live under ``data``. Each record's fields used here, verified on the wire:
  ``lens_id`` (``063-229-537-064-153``), ``jurisdiction``, ``doc_number``,
  ``kind``, ``date_published``, ``publication_type``,
  ``biblio.invention_title[].text``, ``biblio.parties.applicants[]`` and
  ``abstract[].text``.
* **Trial quota (verified in response headers):** 10 requests/minute,
  1,000 requests/month, 100,000 records/month. The connector therefore
  throttles to one request every 6.5 seconds by default and treats 429 as
  retryable with the server's ``x-rate-limit-retry-after-seconds`` honoured.
* HTTP 404 means **"no results for this query"** (documented on the Getting
  Started page), so it is an empty page — not an error. 400 is a malformed
  query (permanent), 401/403 an access problem (permanent).
* **Abstracts are frequently absent** — live probe: 0 of 2 India lithium
  patents returned an abstract. Missing text is recorded as a note; nothing
  is invented.
* The public landing page ``https://www.lens.org/lens/patent/{lens_id}``
  (hyphenated id, verified HTTP 200) is stored as ``source_url`` — a website
  hit, so it costs none of the API quota.
* Lens requires visible attribution wherever its data is displayed.

Docs: https://docs.api.lens.org/request-patent.html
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


def clamp_size(limit: int, page_size: int, hard_cap: int) -> int:
    """The page size to request for ``limit`` records.

    Never above ``page_size`` (which is itself already clamped to ``hard_cap``
    by the constructors), never below 1. Without this a ``--limit 2`` run pays
    for a full 100-record page — real money against the trial quota.
    """
    return max(1, min(limit, page_size, hard_cap))

BASE_URL = "https://api.lens.org/patent/search"
MIN_REQUEST_INTERVAL_SECONDS = 6.5
MAX_PAGE_SIZE = 100
#: Docs cap ``from + size`` at 10,000 for offset pagination; deep paging uses
#: scroll, which a short connector run never needs.
MAX_OFFSET = 10_000

#: Response projection. Titles, parties and abstracts are what the platform's
#: downstream steps (entity extraction, gap analysis) consume; the raw record
#: keeps everything anyway, so the projection only trims fat like claims and
#: descriptions that the trial quota's 100k-record/month budget shouldn't pay for.
INCLUDE_FIELDS = (
    "lens_id",
    "biblio.publication_reference",
    "biblio.invention_title",
    "biblio.parties",
    "abstract",
    "date_published",
    "jurisdiction",
    "doc_number",
    "kind",
    "publication_type",
)

def _first_text(value: Any) -> str | None:
    """``[{"text": ...}]`` lists → first non-empty ``text`` value."""
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    return " ".join(text.split())
    return None


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str) or len(value) < 4:
        return None
    try:
        if len(value) >= 10:
            return date.fromisoformat(value[:10])
        return date(int(value[:4]), 1, 1)
    except ValueError:
        return None


def _parties(record: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Extract ``(applicants, inventors)`` display names from ``biblio.parties``."""
    parties = (record.get("biblio") or {}).get("parties") or {}

    def names(group: Any) -> list[str]:
        out: list[str] = []
        for party in group or []:
            if not isinstance(party, dict):
                continue
            extracted = party.get("extracted_name") or {}
            name = extracted.get("value") if isinstance(extracted, dict) else None
            if isinstance(name, str) and name.strip():
                out.append(" ".join(name.split()))
        return out

    return names(parties.get("applicants")), names(parties.get("inventors"))


class LensPatentConnector(SourceConnector):
    """Search the Lens Patents corpus and map records to ``patent`` documents."""

    name = "Lens Patents"
    base_url = "https://www.lens.org"
    source_type = "api"
    access_method = "REST (Patent Search API) with Bearer token; Elasticsearch DSL"

    def __init__(
        self,
        *,
        query: str,
        api_token: str = "",
        jurisdiction: str | None = None,
        page_size: int = 50,
        request_interval_seconds: float = MIN_REQUEST_INTERVAL_SECONDS,
        client: httpx.Client | None = None,
        sleep_fn: Any = None,
    ) -> None:
        self.query = (query or "").strip()
        if not self.query:
            raise PermanentSourceError(
                "Lens Patents requires a search query; refusing to fetch everything."
            )
        self.api_token = api_token.strip()
        self.jurisdiction = (jurisdiction or "").strip().upper() or None
        self.page_size = max(1, min(page_size, MAX_PAGE_SIZE))
        #: The trial quota is 10 requests/minute; 6.5s spacing keeps every run
        #: inside it even when a caller asks for a faster cadence.
        self.request_interval_seconds = max(
            MIN_REQUEST_INTERVAL_SECONDS, request_interval_seconds
        )
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=30.0)
        self._sleep = sleep_fn or time.sleep
        self._last_request_at: float | None = None

    # ------------------------------------------------------------------ query

    def build_body(self, *, offset: int, size: int | None = None) -> dict[str, Any]:
        """The Elasticsearch-style request body for one page of results."""
        # ``size`` defaults to the configured page size; fetch_page passes the
        # caller's clamped limit so a small run does not pay for a full page.
        page = size if size is not None else self.page_size
        # must[0] = "any of title/abstract matches"; the jurisdiction term goes
        # into ``filter`` exactly as the Lens docs' bool examples do.
        query_bool: dict[str, Any] = {
            "must": [{"bool": {"should": [
                {"match": {"title": self.query}},
                {"match": {"abstract": self.query}},
            ]}}]
        }
        if self.jurisdiction:
            query_bool["filter"] = [{"term": {"jurisdiction": self.jurisdiction}}]
        return {
            "query": {"bool": query_bool},
            "size": page,
            "from": offset,
            "sort": [{"date_published": "desc"}],
            "include": list(INCLUDE_FIELDS),
        }

    # ------------------------------------------------------------------ fetch

    def fetch_page(self, *, cursor: str | None, limit: int) -> FetchPage:
        """``cursor`` is the integer offset, carried as a string like the runner expects."""
        offset = int(cursor) if cursor else 0
        if offset >= MAX_OFFSET:
            # Offset pagination beyond 10,000 is refused by Lens; stop honestly
            # rather than erroring a healthy run.
            return FetchPage(records=[], next_cursor=None, total_available=None)

        self._throttle()
        try:
            response = self._client.post(
                BASE_URL,
                headers=self._headers(),
                json=self.build_body(
                    offset=offset, size=clamp_size(limit, self.page_size, MAX_PAGE_SIZE)
                ),
            )
        except httpx.HTTPError as exc:
            # Transport failures are transient: retry with back-off rather than
            # aborting the run on one slow or reset connection.
            raise TransientSourceError(f"Lens network failure: {exc}") from exc
        if response.status_code == 404:
            # Documented Lens semantics: 404 == no results for the query. The
            # body is not JSON in that case, so return before parsing it.
            return FetchPage(records=[], next_cursor=None, total_available=None)
        self._raise_for_status(response)

        payload = response.json()
        total = payload.get("total")
        records = payload.get("data") or []
        next_cursor: str | None = None
        if records:
            following = offset + len(records)
            if total is None or following < int(total):
                next_cursor = str(following)
        return FetchPage(
            records=records,
            next_cursor=next_cursor,
            total_available=int(total) if isinstance(total, int) else None,
        )

    # ------------------------------------------------------------------- map

    def map_record(self, record: dict[str, Any]) -> MappedRecord:
        lens_id = str(record.get("lens_id") or "").strip()
        if not lens_id:
            raise PermanentSourceError("Lens record without a lens_id; cannot persist.")

        title = _first_text((record.get("biblio") or {}).get("invention_title"))
        if not title:
            title = "Untitled patent"
        abstract = _first_text(record.get("abstract"))

        notes: list[str] = []
        if abstract is None:
            notes.append(
                "no abstract in the Lens record (common for Indian applications); "
                "title-only ingestion"
            )
        applicants, inventors = _parties(record)
        if not applicants:
            notes.append("no applicant recorded")

        published = _parse_date(record.get("date_published"))
        if published is None:
            notes.append("no publication date")

        doc_number = record.get("doc_number")
        patent_number = (
            f"{record.get('jurisdiction')}-{doc_number}"
            if doc_number and record.get("jurisdiction")
            else (str(doc_number) if doc_number else None)
        )

        values = {
            "title": title,
            "abstract": abstract,
            "document_type": "patent",
            "publication_date": published,
            "source_url": f"https://www.lens.org/lens/patent/{lens_id}",
            "license": "Lens Patents metadata; see https://www.lens.org/terms-of-use",
            "attribution": "Lens.org Patents (Cambia / Lens)",
            "doi": None,
            "patent_number": patent_number,
            "raw_metadata": {
                "lens_id": lens_id,
                "doc_number": doc_number,
                "kind": record.get("kind"),
                "jurisdiction": record.get("jurisdiction"),
                "publication_type": record.get("publication_type"),
                "applicants": applicants,
                "inventors": inventors,
                "date_published": record.get("date_published"),
                "source": "lens",
            },
        }
        return MappedRecord(source_record_id=lens_id, values=values, notes=notes)

    def describe_config(self, **config: Any) -> dict[str, Any]:
        return {
            "query": self.query,
            "jurisdiction": self.jurisdiction,
            "page_size": self.page_size,
            "request_interval_seconds": self.request_interval_seconds,
            "token_configured": bool(self.api_token),
            **config,
        }

    # ---------------------------------------------------------------- plumbing

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _headers(self) -> dict[str, str]:
        if not self.api_token:
            raise PermanentSourceError(
                "Lens Patents requires LENS_API_TOKEN; the trial token travels in the "
                "Authorization: Bearer header."
            )
        return {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _throttle(self) -> None:
        if self._last_request_at is not None:
            elapsed = time.monotonic() - self._last_request_at
            if elapsed < self.request_interval_seconds:
                self._sleep(self.request_interval_seconds - elapsed)
        self._last_request_at = time.monotonic()

    @staticmethod
    def _retry_after(response: httpx.Response) -> float | None:
        raw = response.headers.get("x-rate-limit-retry-after-seconds")
        if raw is None:
            return None
        try:
            return float(raw)
        except ValueError:
            return None

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        if response.status_code < 400:
            return
        detail = (response.text or "")[:200].replace("\n", " ")
        if response.status_code == 404:
            # Documented Lens semantics: 404 == empty result for the query.
            return
        if response.status_code == 400:
            raise PermanentSourceError(
                f"Lens rejected the query (400): {detail}", status_code=400
            )
        if response.status_code in (401, 403):
            raise PermanentSourceError(
                "Lens denied access "
                f"({response.status_code}); check LENS_API_TOKEN and the plan expiry. {detail}",
                status_code=response.status_code,
            )
        if response.status_code == 429:
            raise RateLimitedError(
                "Lens rate limit hit (429); the trial plan allows 10 requests/minute "
                f"and 1,000/month, so back off. {detail}",
                retry_after=LensPatentConnector._retry_after(response),
            )
        if response.status_code == 415:
            raise PermanentSourceError(
                f"Lens wants application/json (415): {detail}", status_code=415
            )
        if response.status_code >= 500:
            raise TransientSourceError(
                f"Lens server error ({response.status_code}): {detail}",
                status_code=response.status_code,
            )
        raise PermanentSourceError(
            f"unexpected Lens status {response.status_code}: {detail}",
            status_code=response.status_code,
        )
