"""arXiv connector — open-access preprints, no API key required.

Why this connector looks different from OpenAlex's:

* arXiv publishes an **Atom 1.0 XML feed**, not JSON, so the response is parsed
  with the standard library's ElementTree (no third-party XML dependency).
* There is **no key and no quota**: the Terms of Use instead require a
  **3-second delay between requests** and a contact email in the User-Agent.
  Both are enforced here — the delay by ``request_interval_seconds`` (never
  below 3) — because ignoring them is what gets an IP blocked, which would
  silently kill the source.
* Paging is ``start`` + ``max_results`` (an offset, not a cursor).
* arXiv is a **preprint** server: a stored record says so via notes rather than
  being presented as a peer-reviewed paper.

Documented interface: https://info.arxiv.org/help/api/user-manual.html
"""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET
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

BASE_URL = "https://export.arxiv.org/api/query"
MAX_RESULTS_PER_PAGE = 2000
MIN_REQUEST_INTERVAL_SECONDS = 3.0

ATOM = "{http://www.w3.org/2005/Atom}"
OPENSEARCH = "{http://a9.com/-/spec/opensearch/1.1/}"
ARXIV = "{http://arxiv.org/schemas/atom}"


def _text(node: ET.Element | None) -> str | None:
    if node is None or node.text is None:
        return None
    cleaned = " ".join(node.text.split())
    return cleaned or None


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _arxiv_id(entry: ET.Element) -> str | None:
    raw = _text(entry.find(f"{ATOM}id"))
    if not raw:
        return None
    return raw.rsplit("/abs/", 1)[-1] or None


class ArxivConnector(SourceConnector):
    """Search arXiv by query and/or category and map entries to documents."""

    name = "arXiv"
    base_url = "https://arxiv.org"
    source_type = "api"
    access_method = "Atom 1.0 XML over HTTPS (no key; 3s delay required)"

    def __init__(
        self,
        *,
        query: str | None = None,
        categories: list[str] | None = None,
        contact_email: str = "",
        request_interval_seconds: float = MIN_REQUEST_INTERVAL_SECONDS,
        client: httpx.Client | None = None,
    ) -> None:
        self.query = (query or "").strip()
        self.categories = [c.strip() for c in (categories or []) if c and c.strip()]
        self.contact_email = contact_email.strip()
        # Never go below the documented floor, whatever the environment says.
        self.request_interval_seconds = max(
            request_interval_seconds, MIN_REQUEST_INTERVAL_SECONDS
        )
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=30.0)
        self._last_request_at = 0.0

    def build_search_query(self) -> str:
        """Compose the ``search_query`` expression.

        arXiv rejects an empty query, so callers must supply a query or at least
        one category; refusing here prevents a request that could only fail.
        """
        clauses: list[str] = []
        if self.query:
            clauses.append(f'all:"{self.query}"')
        if self.categories:
            clauses.append("(" + " OR ".join(f"cat:{c}" for c in self.categories) + ")")
        if not clauses:
            raise PermanentSourceError(
                "arXiv needs a query or at least one category; refusing to fetch everything."
            )
        return " AND ".join(clauses)

    def _headers(self) -> dict[str, str]:
        contact = self.contact_email or "no-contact-configured"
        return {"User-Agent": f"MineralIntel/0.1 (mailto:{contact})"}

    def fetch_page(self, *, cursor: str | None, limit: int) -> FetchPage:
        self._throttle()
        start = int(cursor) if cursor else 0
        params = {
            "search_query": self.build_search_query(),
            "start": str(start),
            "max_results": str(min(limit, MAX_RESULTS_PER_PAGE)),
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
        try:
            response = self._client.get(BASE_URL, params=params, headers=self._headers())
        except httpx.HTTPError as exc:
            # Transport failures are transient: retry with back-off rather than
            # aborting the run on one slow or reset connection.
            raise TransientSourceError(f"arXiv network failure: {exc}") from exc
        self._raise_for_status(response)

        try:
            root = ET.fromstring(response.text)
        except ET.ParseError as exc:
            raise PermanentSourceError(f"arXiv returned unparsable XML: {exc}") from exc

        entries = root.findall(f"{ATOM}entry")
        total_text = _text(root.find(f"{OPENSEARCH}totalResults"))
        total = int(total_text) if total_text and total_text.isdigit() else None

        records: list[dict[str, Any]] = []
        for entry in entries:
            record = self._entry_to_record(entry)
            if record is not None:
                records.append(record)

        seen = start + len(entries)
        next_cursor = (
            str(seen) if entries and (total is None or seen < total) else None
        )
        return FetchPage(records=records, next_cursor=next_cursor, total_available=total)

    @staticmethod
    def _entry_to_record(entry: ET.Element) -> dict[str, Any] | None:
        entry_id = _arxiv_id(entry)
        if not entry_id:
            return None
        primary = entry.find(f"{ARXIV}primary_category")
        return {
            "id": entry_id,
            "title": _text(entry.find(f"{ATOM}title")),
            "summary": _text(entry.find(f"{ATOM}summary")),
            "published": _text(entry.find(f"{ATOM}published")),
            "updated": _text(entry.find(f"{ATOM}updated")),
            "authors": [
                name
                for name in (
                    _text(author.find(f"{ATOM}name"))
                    for author in entry.findall(f"{ATOM}author")
                )
                if name
            ],
            "categories": [
                c.get("term") for c in entry.findall(f"{ATOM}category") if c.get("term")
            ],
            "comment": _text(entry.find(f"{ARXIV}comment")),
            "journal_ref": _text(entry.find(f"{ARXIV}journal_ref")),
            "primary_category": primary.get("term") if primary is not None else None,
            "links": [
                {"href": link.get("href"), "title": link.get("title")}
                for link in entry.findall(f"{ATOM}link")
            ],
        }

    # ------------------------------------------------------------------ mapping

    def map_record(self, record: dict[str, Any]) -> MappedRecord:
        source_record_id = record["id"]
        title = record.get("title")
        if not title:
            raise PermanentSourceError(f"arXiv entry {source_record_id} has no title")

        published = _parse_date(record.get("published"))
        abstract = record.get("summary")
        notes: list[str] = []
        if not abstract:
            notes.append("arXiv entry carried no abstract text")
        if published:
            notes.append(
                f"arXiv date {published.isoformat()} is the preprint submission date, "
                "not a journal publication date."
            )
        if not record.get("journal_ref"):
            notes.append("No journal reference in the entry; this is a preprint.")
        if record.get("comment"):
            notes.append(f"arXiv comment: {record['comment']}")

        abs_url = f"https://arxiv.org/abs/{source_record_id}"
        pdf_url = next(
            (l["href"] for l in record.get("links", []) if l.get("title") == "pdf"),
            None,
        )

        values = {
            "title": title,
            "abstract": abstract,
            "document_type": "paper",
            "publication_date": published,
            "source_url": abs_url,
            "license": "arXiv non-exclusive licence (open access)",
            "attribution": "arXiv.org (Cornell University)",
            "doi": None,
            "raw_metadata": {
                "arxiv_id": source_record_id,
                "primary_category": record.get("primary_category"),
                "categories": record.get("categories", []),
                "authors": record.get("authors", []),
                "journal_ref": record.get("journal_ref"),
                "updated": record.get("updated"),
                "pdf_url": pdf_url,
                "abs_url": abs_url,
                "source": "arxiv",
                "peer_reviewed": False,
            },
        }
        return MappedRecord(source_record_id=source_record_id, values=values, notes=notes)

    def describe_config(self, **config: Any) -> dict[str, Any]:
        return {
            "query": self.query,
            "categories": self.categories,
            "search_query": self.build_search_query(),
            "request_interval_seconds": self.request_interval_seconds,
            **config,
        }

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    # ----------------------------------------------------------------- plumbing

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
                f"arXiv rejected the query (400): {detail}", status_code=400
            )
        if response.status_code == 403:
            raise PermanentSourceError(
                "arXiv refused the request (403). This usually means the Terms of Use "
                "were broken (requests faster than once every 3 seconds), so retrying "
                "would make it worse.",
                status_code=403,
            )
        if response.status_code == 429:
            raise RateLimitedError(f"arXiv rate limited (429): {detail}")
        if response.status_code >= 500:
            raise TransientSourceError(
                f"arXiv server error ({response.status_code}): {detail}",
                status_code=response.status_code,
            )
        raise PermanentSourceError(
            f"unexpected arXiv status {response.status_code}: {detail}",
            status_code=response.status_code,
        )

