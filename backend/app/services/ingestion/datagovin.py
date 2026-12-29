"""data.gov.in connector — Government of India open data (minerals & production).

What this source contributes to a critical-minerals platform, stated precisely:

* It is **administrative and statistical** data published by the Indian
  government (Ministry of Mines / Indian Bureau of Mines), not research output.
  Records are stored as ``document_type='report'`` because a resource row *is* a
  reported statistical series, and inventing a different type would misrepresent it.
* One API key addresses many **resource ids**; each id is a distinct dataset
  (e.g. royalty accrual by state, production and value of fuel/MCDR minerals).
* The response is JSON with a ``records`` array plus ``total``, paged via
  ``offset``/``limit`` (both capped upstream).
* **What it is not:** project descriptions, abstracts, or peer-reviewed findings.
  The mapper builds a descriptive summary from the field values actually present
  and never fabricates narrative text.

Docs: https://data.gov.in/  (resource API: ``/resource/<resource-id>``)
"""

from __future__ import annotations

import hashlib
import json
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

BASE_URL = "https://api.data.gov.in/resource"
MAX_LIMIT = 1000

#: Field names that plausibly carry the series name, in preference order. The
#: first one actually present is used as the title, so a title always reflects a
#: real field rather than a guess about the dataset's contents.
_TITLE_FIELDS = (
    "mineral",
    "minerals",
    "mineral_name",
    "commodity",
    "item",
    "particulars",
    "description",
    "title",
    "state",
    "state_name",
)

#: Fields worth keeping in raw_metadata even when unused for the title.
_CONTEXT_FIELDS = (
    "year",
    "financial_year",
    "period",
    "state",
    "state_name",
    "district",
    "unit",
    "quantity",
    "value",
    "royalty",
    "production",
)


class DataGovInConnector(SourceConnector):
    """Fetch one or more data.gov.in resources and map rows to report records."""

    name = "data.gov.in"
    base_url = "https://data.gov.in"
    source_type = "api"
    access_method = "REST resource API with api-key; Government of India open data"

    def __init__(
        self,
        *,
        api_key: str = "",
        resource_ids: list[str] | None = None,
        contact_email: str = "",
        client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.contact_email = contact_email.strip()
        self.resource_ids = [r.strip() for r in (resource_ids or []) if r and r.strip()]
        if not self.resource_ids:
            raise PermanentSourceError(
                "data.gov.in needs at least one resource id; the API is per-resource. "
                "Set DATA_GOV_IN_RESOURCES to a comma-separated list of resource ids."
            )
        # Guard the mistake this connector actually met in the wild: the API key
        # pasted into DATA_GOV_IN_RESOURCES. Every request then asked for a
        # resource that does not exist, which surface-tested as a bare read
        # timeout and said nothing about the real cause. Refusing up front turns
        # a mystifying hang into a one-line fix.
        if self.api_key and self.api_key in self.resource_ids:
            raise PermanentSourceError(
                "DATA_GOV_IN_RESOURCES contains the API key, not a resource id. "
                "Those are different values: the key goes in DATA_GOV_IN_API_KEY, and "
                "the resource id is the uuid shown in a data.gov.in dataset URL "
                "(e.g. https://api.data.gov.in/resource/<resource-id>). Note that an "
                "empty resource id list is also refused rather than guessed at."
            )
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=30.0)

    def _headers(self) -> dict[str, str]:
        """Request headers.

        The ``User-Agent`` is mandatory, not a courtesy: **live-verified
        2026-09-22**, ``api.data.gov.in`` accepts the TCP connection but never
        sends a response (a 30s read timeout) when the request carries httpx's
        default ``python-httpx/x.y`` agent. The same request with any ordinary
        agent returns HTTP 200 in under a second. Without this header every
        data.gov.in run failed with a bare read timeout that named no cause.
        """
        contact = self.contact_email or "no-contact-configured"
        return {
            "Accept": "application/json",
            "User-Agent": f"MineralIntel/0.1 (mailto:{contact})",
        }


    def build_params(self, *, offset: int, limit: int) -> dict[str, str]:
        return {
            "api-key": self.api_key,
            "format": "json",
            "offset": str(offset),
            "limit": str(min(limit, MAX_LIMIT)),
        }

    @staticmethod
    def parse_cursor(cursor: str | None) -> tuple[int, int]:
        """Decode ``"<resource-index>:<offset>"``; ``None`` means resource 0, offset 0."""
        if not cursor:
            return 0, 0
        try:
            resource_part, offset_part = cursor.split(":", 1)
            return int(resource_part), int(offset_part)
        except (ValueError, AttributeError):
            return 0, 0

    @staticmethod
    def make_cursor(resource_index: int, offset: int) -> str:
        return f"{resource_index}:{offset}"

    def fetch_page(self, *, cursor: str | None, limit: int) -> FetchPage:
        if not self.api_key:
            raise PermanentSourceError(
                "DATA_GOV_IN_API_KEY is not configured; the resource API requires a key."
            )
        resource_index, offset = self.parse_cursor(cursor)
        if resource_index >= len(self.resource_ids):
            return FetchPage(records=[], next_cursor=None)

        resource_id = self.resource_ids[resource_index]
        try:
            response = self._client.get(
                f"{BASE_URL}/{resource_id}",
                params=self.build_params(offset=offset, limit=limit),
                headers=self._headers(),
            )
        except httpx.HTTPError as exc:
            # Transport failures (timeout, DNS, reset) are transient: the runner
            # retries them with back-off. Letting httpx's exception escape would
            # abort the whole run on one slow response.
            raise TransientSourceError(
                f"data.gov.in network failure for resource {resource_id}: {exc}"
            ) from exc
        self._raise_for_status(response, resource_id)
        try:
            body = response.json()
        except ValueError as exc:
            raise PermanentSourceError(
                f"data.gov.in returned non-JSON for resource {resource_id}: {exc}"
            ) from exc

        records = [r for r in (body.get("records") or []) if isinstance(r, dict)]
        # Tag each row with the resource it came from: the row's own fields do not
        # say which dataset it belongs to.
        for record in records:
            record["_resource_id"] = resource_id
            record["_resource_index"] = resource_index

        total = body.get("total")
        if isinstance(total, str) and total.isdigit():
            total = int(total)

        page_limit = min(limit, MAX_LIMIT)
        if len(records) >= page_limit:
            next_cursor: str | None = self.make_cursor(
                resource_index, offset + len(records)
            )
        elif resource_index + 1 < len(self.resource_ids):
            # This resource is exhausted; move to the next one.
            next_cursor = self.make_cursor(resource_index + 1, 0)
        else:
            next_cursor = None

        return FetchPage(
            records=records,
            next_cursor=next_cursor,
            total_available=total if isinstance(total, int) else None,
        )

    # ------------------------------------------------------------------ mapping

    @staticmethod
    def _row_title(record: dict[str, Any]) -> tuple[str | None, str | None]:
        """Return ``(title, field_used)`` from the first recognised field present."""
        for field in _TITLE_FIELDS:
            value = record.get(field)
            if isinstance(value, str) and value.strip():
                return " ".join(value.split()), field
            if isinstance(value, (int, float)):
                return str(value), field
        return None, None

    @staticmethod
    def _row_context(record: dict[str, Any]) -> dict[str, Any]:
        """Every kept field, verbatim — the summary is composed only from these."""
        return {
            key: value
            for key, value in record.items()
            if key in _CONTEXT_FIELDS or not key.startswith("_")
        }

    @staticmethod
    def _row_year(record: dict[str, Any]) -> int | None:
        """Extract a 4-digit year from any of the date-ish fields, if present.

        Returns None (never a guessed year) when the row carries no parsable year,
        so a mistyped year cannot silently enter the timeline charts.
        """
        for field in ("year", "financial_year", "period", "Year", "financialYear"):
            value = record.get(field)
            text = str(value) if value is not None else ""
            for token in text.replace("-", " ").replace("_", " ").split():
                if token.isdigit() and len(token) == 4:
                    year = int(token)
                    if 1900 <= year <= 2100:
                        return year
        return None

    def map_record(self, record: dict[str, Any]) -> MappedRecord:
        resource_id = str(record.get("_resource_id") or self.resource_ids[0])
        title, title_field = self._row_title(record)
        if not title:
            # A row with no recognisable label is a genuine source-shape mismatch:
            # fail the record loudly rather than storing an unlabelled number.
            raise PermanentSourceError(
                f"data.gov.in row from resource {resource_id} has no recognised "
                f"label field; looked for {', '.join(_TITLE_FIELDS)}"
            )

        year = self._row_year(record)
        context = self._row_context(record)
        # A deterministic, stable id: the resource plus a JSON digest of the row.
        # Hashing keeps re-ingestion idempotent even though rows carry no id field.
        digest = hashlib.sha256(
            json.dumps(context, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()[:24]
        source_record_id = f"{resource_id}:{digest}"

        # The summary is assembled from the row's own values, so it cannot overstate
        # what the dataset says. No sentence is added that the data does not support.
        parts = [f"Government of India statistical record ({title_field}={title})."]
        for key, value in sorted(context.items()):
            if key.startswith("_") or value in (None, ""):
                continue
            parts.append(f"{key}: {value}.")
        abstract = " ".join(parts)

        notes: list[str] = []
        if year is None:
            notes.append(
                "This row carries no parsable year, so it is excluded from year-based "
                "charts rather than being dated by guesswork."
            )
        notes.append(
            "Administrative/statistical record from data.gov.in — not a research "
            "publication, and it carries no abstract written by an author."
        )

        values = {
            "title": title,
            "abstract": abstract,
            "document_type": "report",
            "publication_date": date(year, 1, 1) if year else None,
            "source_url": f"https://data.gov.in/resource/{resource_id}",
            "license": "Government of India open data (data.gov.in terms)",
            "attribution": "data.gov.in — Government of India Open Government Data Platform",
            "doi": None,
            "raw_metadata": {
                "resource_id": resource_id,
                "title_field": title_field,
                "row": context,
                "source": "data_gov_in",
                "record_kind": "statistical_series_row",
            },
        }
        return MappedRecord(source_record_id=source_record_id, values=values, notes=notes)

    def describe_config(self, **config: Any) -> dict[str, Any]:
        return {
            "resource_ids": self.resource_ids,
            "key_configured": bool(self.api_key),
            "contact_email_configured": bool(self.contact_email),
            **config,
        }

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    @staticmethod
    def _raise_for_status(response: httpx.Response, resource_id: str) -> None:
        if response.status_code < 400:
            return
        detail = (response.text or "")[:200].replace("\n", " ")
        if response.status_code in (401, 403):
            raise PermanentSourceError(
                "data.gov.in rejected the API key "
                f"({response.status_code}) for resource {resource_id}. Check "
                f"DATA_GOV_IN_API_KEY. {detail}",
                status_code=response.status_code,
            )
        if response.status_code == 400:
            raise PermanentSourceError(
                f"data.gov.in rejected the request for {resource_id} (400): {detail}",
                status_code=400,
            )
        if response.status_code == 404:
            raise PermanentSourceError(
                f"data.gov.in resource {resource_id} was not found (404). "
                "A resource id that no longer exists will never resolve on retry.",
                status_code=404,
            )
        if response.status_code == 429:
            raise RateLimitedError(f"data.gov.in rate limited (429): {detail}")
        if response.status_code >= 500:
            raise TransientSourceError(
                f"data.gov.in server error ({response.status_code}): {detail}",
                status_code=response.status_code,
            )
        raise PermanentSourceError(
            f"unexpected data.gov.in status {response.status_code}: {detail}",
            status_code=response.status_code,
        )

