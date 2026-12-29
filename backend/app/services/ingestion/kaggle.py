"""Kaggle connector — the **datasets catalogue**, not the datasets themselves.

The distinction matters and is enforced here:

* Kaggle's API lets a client *list and download datasets*. Listing is what this
  connector does: it records that a dataset exists, who published it, its size,
  its licence and its URL. It does **not** pull dataset contents, so a stored
  record is a catalogue entry, not the data.
* Records are stored as ``document_type='dataset'``.
* Auth: ``KAGGLE_API_TOKEN`` (the current token format) or, when unset, the token
  file at ``~/.kaggle/access_token``. The token is sent as a bearer credential;
  ``KAGGLE_USERNAME`` is optional and only needed for older key/username auth.
* Kaggle has no documented public REST search endpoint, so listing goes through
  the endpoints the CLI itself uses. Responses are defensive-parsed: an upstream
  shape change degrades to a ``PermanentSourceError`` naming the field, not a crash.

Docs: https://www.kaggle.com/docs/api
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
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

#: Endpoint used by the official CLI for dataset listings.
BASE_URL = "https://www.kaggle.com/api/v1/datasets/list"
TOKEN_FILE = Path.home() / ".kaggle" / "access_token"
PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def read_token(explicit: str = "") -> str:
    """Resolve the Kaggle credential: explicit value first, then the token file."""
    if explicit.strip():
        return explicit.strip()
    try:
        if TOKEN_FILE.is_file():
            return TOKEN_FILE.read_text(encoding="utf-8").strip()
    except OSError:  # pragma: no cover - unreadable home directory
        return ""
    return ""


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str) or len(value) < 10:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _as_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    if isinstance(value, list):
        return [str(v) for v in value if v is not None]
    return []


class KaggleConnector(SourceConnector):
    """List Kaggle datasets matching a search term, as catalogue entries."""

    name = "Kaggle"
    base_url = "https://www.kaggle.com"
    source_type = "api"
    access_method = "REST (datasets list) with bearer token; catalogue metadata only"

    def __init__(
        self,
        *,
        search: str = "",
        api_token: str = "",
        username: str = "",
        page_size: int = PAGE_SIZE,
        client: httpx.Client | None = None,
    ) -> None:
        self.search = (search or "").strip()
        self.api_token = read_token(api_token)
        self.username = username.strip()
        self.page_size = min(max(page_size, 1), MAX_PAGE_SIZE)
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=30.0)

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json", "User-Agent": "MineralIntel/0.1"}
        if self.api_token:
            headers["Authorization"] = f"Bearer {self.api_token}"
        return headers

    def build_params(self, *, page: int, limit: int) -> dict[str, str]:
        params: dict[str, str] = {
            "page": str(page),
            "pageSize": str(clamp_size(limit, self.page_size, MAX_PAGE_SIZE)),
            "sortBy": "hottest",
        }
        if self.search:
            params["search"] = self.search
        if self.username:
            params["user"] = self.username
        return params

    def fetch_page(self, *, cursor: str | None, limit: int) -> FetchPage:
        if not self.api_token:
            raise PermanentSourceError(
                "No Kaggle credential found. Set KAGGLE_API_TOKEN or write the token "
                "to ~/.kaggle/access_token."
            )
        page = int(cursor) if cursor else 1
        try:
            response = self._client.get(
                BASE_URL,
                params=self.build_params(page=page, limit=limit),
                headers=self._headers(),
            )
        except httpx.HTTPError as exc:
            # Transport failures are transient: retry with back-off rather than
            # aborting the run on one slow or reset connection.
            raise TransientSourceError(f"Kaggle network failure: {exc}") from exc
        self._raise_for_status(response)
        try:
            body = response.json()
        except ValueError as exc:
            raise PermanentSourceError(f"Kaggle returned non-JSON: {exc}") from exc

        # The list endpoint returns a bare array; tolerate a wrapped form too.
        if isinstance(body, dict):
            body = body.get("datasets") or body.get("data") or []
        records = [r for r in body if isinstance(r, dict)] if isinstance(body, list) else []

        # Live-verified 2026-09-22: Kaggle ignores ``pageSize`` and always
        # returns 20 rows on this endpoint, so honouring ``limit`` is on us.
        size = clamp_size(limit, self.page_size, MAX_PAGE_SIZE)
        records = records[:size]
        next_cursor = str(page + 1) if len(records) >= size else None
        return FetchPage(records=records, next_cursor=next_cursor, total_available=None)

    def map_record(self, record: dict[str, Any]) -> MappedRecord:
        # Kaggle identifies a dataset by "<owner>/<slug>" or a numeric ref.
        slug = record.get("ref") or record.get("slug") or record.get("datasetSlug")
        owner = (record.get("owner") or {}).get("userName") if isinstance(
            record.get("owner"), dict
        ) else record.get("ownerName")
        if not slug and not record.get("id"):
            raise PermanentSourceError("Kaggle dataset record has no ref/slug/id")
        source_record_id = str(slug or record.get("id"))

        title = record.get("title") or (f"{owner}/{slug}" if owner and slug else source_record_id)

        # Kaggle has no abstract; the subtitle is the closest real description, and
        # the mapper never pads it with invented narrative.
        subtitle = record.get("subtitle") or record.get("description")
        notes: list[str] = []
        if not subtitle:
            notes.append(
                "Kaggle returned no subtitle/description for this dataset, so only the "
                "title and catalogue metadata are stored."
            )
        notes.append(
            "Catalogue entry only: this record states that the dataset exists on Kaggle "
            "and links to it. Dataset contents are not ingested."
        )

        updated = _parse_date(record.get("lastUpdated") or record.get("updatedAt"))
        keys = _as_list(record.get("tags") or record.get("keywords"))

        values = {
            "title": title,
            "abstract": subtitle,
            "document_type": "dataset",
            "publication_date": updated,
            "source_url": record.get("url")
            or (f"https://www.kaggle.com/datasets/{source_record_id}" if slug else None),
            "license": record.get("licenseName") or record.get("license"),
            "attribution": f"Kaggle dataset published by {owner or 'unknown owner'}",
            "doi": None,
            "raw_metadata": {
                "ref": record.get("ref"),
                "owner": owner,
                "subtitle": record.get("subtitle"),
                "total_bytes": record.get("totalBytes"),
                "download_count": record.get("downloadCount"),
                "vote_count": record.get("voteCount"),
                "usability_rating": record.get("usabilityRating"),
                "tags": keys,
                "last_updated": record.get("lastUpdated"),
                "source": "kaggle",
                "record_kind": "dataset_catalogue_entry",
            },
        }
        return MappedRecord(source_record_id=source_record_id, values=values, notes=notes)

    def describe_config(self, **config: Any) -> dict[str, Any]:
        return {
            "search": self.search,
            "page_size": self.page_size,
            "credential_source": "env" if self.api_token else "missing",
            "token_configured": bool(self.api_token),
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
                "Kaggle rejected the credential "
                f"({response.status_code}). Check KAGGLE_API_TOKEN or "
                f"~/.kaggle/access_token. {detail}",
                status_code=response.status_code,
            )
        if response.status_code == 400:
            raise PermanentSourceError(
                f"Kaggle rejected the request (400): {detail}", status_code=400
            )
        if response.status_code == 404:
            raise PermanentSourceError(
                f"Kaggle endpoint not found (404): {detail}", status_code=404
            )
        if response.status_code == 429:
            raise RateLimitedError(f"Kaggle rate limited (429): {detail}")
        if response.status_code >= 500:
            raise TransientSourceError(
                f"Kaggle server error ({response.status_code}): {detail}",
                status_code=response.status_code,
            )
        raise PermanentSourceError(
            f"unexpected Kaggle status {response.status_code}: {detail}",
            status_code=response.status_code,
        )
