"""CORDIS connector — EU research & innovation **projects** (R&D projects).

What this source is, and is not:

* CORDIS is the European Commission's research-information service. Its records
  are **funded projects** (grants), which is why everything it produces is
  stored as ``document_type='project'``. The public search index also returns
  period reports and results; whatever the content type, the record carries the
  title, teaser/summary and identifiers the platform needs.

Verified contract this implementation depends on (live probe, 2026-09-22):

* Endpoint ``GET https://cordis.europa.eu/search`` with ``format=json``, ``q``,
  ``p`` (1-based page) and ``num`` (page size). **No key is required** — the
  JSON search endpoint is public (verified HTTP 200 without credentials).
  The earlier ``/api/search`` path this connector used returns 404 HTML; the
  documented data-extraction door (``cordis@publications.europa.eu``) is for
  bulk extraction, not this search.
* The envelope is ``{"hits": {"hit": [{"@attributes": {...}, "project": {...}},
  ...]}, "result": {"header": {"totalHits": "3490", ...}}}`` — each hit's payload
  key reflects its content type (``project``/``result``/``article``) and the
  total is a **string** at the top level, outside ``hits``.
* Record fields used here, verified on the wire: ``rcn``, ``id``, ``title``,
  ``acronym``, ``teaser``, ``objective``, ``contenttype``.

Docs: https://cordis.europa.eu/  (search index; JSON via ``format=json``)
"""

from __future__ import annotations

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
from app.services.ingestion.lens import clamp_size

BASE_URL = "https://cordis.europa.eu/search"
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str) or len(value) < 4:
        return None
    try:
        if len(value) >= 10:
            return date.fromisoformat(value[:10])
        return date(int(value[:4]), 1, 1)
    except ValueError:
        return None


def _flatten_text(value: Any) -> str | None:
    """CORDIS returns some fields as ``{"content": "..."}``-style maps."""
    if isinstance(value, str):
        return " ".join(value.split()) or None
    if isinstance(value, dict):
        # ``sectionBody`` is the article text key in the public search index.
        for key in ("content", "text", "value", "en", "sectionBody"):
            inner = value.get(key)
            if isinstance(inner, str) and inner.strip():
                return " ".join(inner.split())
        # Some fields nest one more level, e.g. {"en": {"content": "..."}}.
        for inner in value.values():
            if isinstance(inner, dict):
                found = _flatten_text(inner)
                if found:
                    return found
    return None


class CordisConnector(SourceConnector):
    """Search CORDIS funded projects and map them to ``project`` documents."""

    name = "CORDIS"
    base_url = "https://cordis.europa.eu"
    source_type = "api"
    access_method = "REST (data extraction API) with api-key; EU funding programmes"

    def __init__(
        self,
        *,
        api_key: str = "",
        query: str = "",
        framework: str | None = None,
        page_size: int = DEFAULT_PAGE_SIZE,
        client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.query = (query or "").strip()
        self.framework = framework
        self.page_size = min(page_size, MAX_PAGE_SIZE)
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=30.0)

    def build_params(self, *, page: int, limit: int) -> dict[str, str]:
        """CORDIS pages by page number; ``limit`` caps the page size."""
        params: dict[str, str] = {
            "p": str(page),
            "num": str(clamp_size(limit, self.page_size, MAX_PAGE_SIZE)),
            "format": "json",
        }
        if self.api_key:
            params["api-key"] = self.api_key
        if self.query:
            params["q"] = self.query
        if self.framework:
            params["frameworkProgramme"] = self.framework
        return params

    def fetch_page(self, *, cursor: str | None, limit: int) -> FetchPage:
        page = int(cursor) if cursor else 1
        try:
            response = self._client.get(
                BASE_URL,
                params=self.build_params(page=page, limit=limit),
                headers={"Accept": "application/json"},
            )
        except httpx.HTTPError as exc:
            # Transport failures are transient: retry with back-off rather than
            # aborting the run on one slow or reset connection.
            raise TransientSourceError(f"CORDIS network failure: {exc}") from exc
        self._raise_for_status(response)
        try:
            body = response.json()
        except ValueError as exc:
            raise PermanentSourceError(f"CORDIS returned non-JSON: {exc}") from exc

        # Verified envelope: records sit under hits.hit[<payload>] where
        # <payload> is ``project``, ``result`` or ``article`` depending on the
        # content type; the grand total is a **string** at
        # ``body["result"]["header"]["totalHits"]`` (top level, outside hits).
        # The flat shapes are fallbacks in case the index reshapes slightly.
        hits = body.get("hits") if isinstance(body, dict) else None
        results: list[Any] = []
        total: Any = None
        if isinstance(hits, dict):
            hit_list = hits.get("hit")
            if isinstance(hit_list, list):
                for hit in hit_list:
                    if not isinstance(hit, dict):
                        continue
                    payload = hit.get("project") or hit.get("result") or hit.get("article")
                    if isinstance(payload, dict):
                        results.append(payload)
        header = body.get("result") if isinstance(body, dict) else None
        if isinstance(header, dict):
            props = header.get("header")
            if isinstance(props, dict):
                header = props
            total = header.get("totalHits") if isinstance(header, dict) else None
        if not results and isinstance(body, dict):
            results = body.get("results") or body.get("items") or []
            total = total or body.get("totalHits") or body.get("total")
        if isinstance(total, str) and total.isdigit():
            total = int(total)
        records = [r for r in results if isinstance(r, dict)]

        next_cursor = str(page + 1) if records and len(records) >= self.page_size else None
        return FetchPage(
            records=records,
            next_cursor=next_cursor,
            total_available=total if isinstance(total, int) else None,
        )

    def map_record(self, record: dict[str, Any]) -> MappedRecord:
        # CORDIS identifies projects by an RCN or an acronym/GA number; prefer the
        # most stable identifier available and record which one was used.
        project_id = (
            record.get("rcn")
            or record.get("id")
            or record.get("projectID")
            or record.get("grantDoi")
        )
        if not project_id:
            raise PermanentSourceError("CORDIS record has no rcn/id/projectID")
        source_record_id = str(project_id)

        title = (
            _flatten_text(record.get("title"))
            or _flatten_text(record.get("acronym"))
            or f"CORDIS project {source_record_id}"
        )

        # ``objective`` is the closest thing CORDIS has to an abstract; project
        # records carry it, ``result`` hits a teaser, and magazine ``article``
        # hits only the article body.
        objective = (
            _flatten_text(record.get("objective"))
            or _flatten_text(record.get("teaser"))
            or _flatten_text(record.get("summary"))
            or _flatten_text(record.get("body"))
        )
        notes: list[str] = []
        if not objective:
            notes.append(
                "CORDIS returned no objective text for this project, so the record "
                "stores the title and metadata only."
            )
        notes.append(
            "This is a funded-project record (grant), not a publication: it reports "
            "the programme, objective and participants stated by CORDIS."
        )
        contenttype = record.get("contenttype")
        if contenttype and contenttype != "project":
            # The public index mixes in periodic reports and articles about a
            # project; the platform stores them as project records, but the
            # note keeps the provenance honest.
            notes.append(
                f"CORDIS returned this hit as content type '{contenttype}' "
                "(e.g. a periodic report about the project), stored as a project record."
            )

        start = _parse_date(record.get("startDate"))
        end = _parse_date(record.get("endDate"))
        participants = record.get("participants") or []
        if isinstance(participants, str):
            participants = [participants]

        values = {
            "title": title,
            "abstract": objective,
            "document_type": "project",
            "publication_date": start,
            "source_url": record.get("url")
            or f"https://cordis.europa.eu/project/id/{source_record_id}",
            "license": "CORDIS data reuse per the European Commission legal notice",
            "attribution": "CORDIS (European Commission / EU funding programmes)",
            "doi": record.get("grantDoi"),
            "raw_metadata": {
                "rcn": record.get("rcn"),
                "acronym": _flatten_text(record.get("acronym")),
                "framework_programme": _flatten_text(record.get("frameworkProgramme")),
                "call_identifier": record.get("callIdentifier"),
                "start_date": record.get("startDate"),
                "end_date": record.get("endDate"),
                "total_cost": record.get("totalCost"),
                "eu_contribution": record.get("ecMaxContribution"),
                "participants": [
                    p.get("name") if isinstance(p, dict) else str(p) for p in participants
                ],
                "source": "cordis",
                "record_kind": "funded_project",
            },
        }
        if end:
            notes.append(f"CORDIS lists this project as ending {end.isoformat()}.")
        return MappedRecord(source_record_id=source_record_id, values=values, notes=notes)

    def describe_config(self, **config: Any) -> dict[str, Any]:
        return {
            "query": self.query,
            "framework": self.framework,
            "page_size": self.page_size,
            "key_configured": bool(self.api_key),
            **config,
        }

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        if response.status_code < 400:
            return
        detail = (response.text or "")[:200].replace("\n", " ")
        if response.status_code in (401, 403):
            raise PermanentSourceError(
                "CORDIS denied access "
                f"({response.status_code}). CORDIS requires an authentication key; "
                f"request one at cordis@publications.europa.eu. {detail}",
                status_code=response.status_code,
            )
        if response.status_code == 400:
            raise PermanentSourceError(
                f"CORDIS rejected the request (400): {detail}", status_code=400
            )
        if response.status_code == 429:
            raise RateLimitedError(f"CORDIS rate limited (429): {detail}")
        if response.status_code >= 500:
            raise TransientSourceError(
                f"CORDIS server error ({response.status_code}): {detail}",
                status_code=response.status_code,
            )
        raise PermanentSourceError(
            f"unexpected CORDIS status {response.status_code}: {detail}",
            status_code=response.status_code,
        )
