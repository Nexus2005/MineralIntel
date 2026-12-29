"""EPO Open Patent Services (OPS) connector — a second, European patent source.

Verified contract this implementation depends on (live probes, 2026-09-22, the
project's registered OPS account "European Patent Office as a Non-paying user",
docs https://developers.epo.org/):

* **Auth is OAuth2 client-credentials**, not a static API key. A POST to
  ``https://ops.epo.org/3.2/auth/accesstoken`` with
  ``Authorization: Basic base64(consumer_key:consumer_secret)`` and the body
  ``grant_type=client_credentials`` returns
  ``{"access_token": ..., "token_type": "Bearer", "expires_in": "1199",
  "api_product_list": ["ops-prod"]}``. The token is cached for its lifetime
  (minus a safety margin) so one run costs **one** token request, not one per
  record.
* **Search returns Bare publication references only** — verified: a 200 from
  ``GET /3.2/rest-services/published-data/search?q=<CQL>&Range=<begin>-<end>``
  yields ``ops:world-patent-data > ops:biblio-search[@total-result-count]
  [@publications-count] > ops:search-result > ops:publication-reference[
  @family-id] > document-id[@document-id-type="docdb"]`` carrying only
  ``country``, ``doc-number`` and ``kind``. There is **no title and no abstract**
  in a search response.
* **Bibliographic data needs a second call per record.** Verified:
  ``GET /3.2/rest-services/published-data/publication/docdb/{CC}.{NUM}.{KIND}/biblio,abstract``
  returns ``exchange-document[@country][@doc-number][@kind][@family-id]`` with
  ``invention-title[@lang]`` (de/fr/en present on real records — English is
  preferred, never assumed), ``applicant-name/name``, ``inventor-name/name``,
  ``abstract[@lang]`` with paragraph children, ``publication-reference/
  document-id[@document-id-type="docdb"]/date`` as ``YYYYMMDD``, and
  ``classifications-ipcr/classification-ipcr/text``.
  **Cost, stated honestly:** a run of N records costs ``1 + N`` API calls
  (one search plus one enrichment each). The connector throttles accordingly and
  a caller's ``limit`` therefore bounds the real request count.
* Errors arrive as XML, not JSON: ``<fault><code>CLIENT.CQLSyntax</code>
  <message>…</message></fault>``. The code is parsed so a rejected query is a
  permanent error naming the real reason.
* Rate limiting is reported in the ``x-throttling-control`` response header as
  colour bands per service (observed: ``images=green:50, inpadoc=green:30,
  other=green:1000, retrieval=green:50, search=green:5``). Exceeding a band
  yields HTTP 429, which is retryable.
* Usage is governed by the EPO **Fair use charter** (free weekly threshold; the
  project account is a non-paying user) and OPS data may not be redistributed
  *as such* — records here keep metadata and a link, never bulk raw downloads.
* EPO requires the data to be attributed; that string is stored on every record.

Docs: https://developers.epo.org/ and https://www.epo.org/en/service-support/
faq/patents/open-patent-services
"""

from __future__ import annotations

import base64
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

AUTH_URL = "https://ops.epo.org/3.2/auth/accesstoken"
SEARCH_URL = "https://ops.epo.org/3.2/rest-services/published-data/search"
PUBLICATION_URL = "https://ops.epo.org/3.2/rest-services/published-data/publication"

#: Documented ceiling for a single ``Range`` on published-data search.
MAX_RANGE = 100
#: Politeness floor between OPS calls. The free tier is governed by the Fair use
#: charter, so a fast loop is the failure mode to prevent, not to encourage.
MIN_REQUEST_INTERVAL_SECONDS = 1.0
#: Refresh the access token this many seconds before it actually expires.
TOKEN_SAFETY_MARGIN_SECONDS = 60.0

_EPO = {"ops": "http://ops.epo.org", "ex": "http://www.epo.org/exchange"}


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    collapsed = " ".join(value.split())
    return collapsed or None


def _parse_epo_date(value: str | None) -> date | None:
    """EPO dates arrive as ``YYYYMMDD``; never guess a day that is not stated."""
    if not value:
        return None
    digits = value.strip()[:8]
    if len(digits) == 8 and digits.isdigit():
        try:
            return date(int(digits[:4]), int(digits[4:6]), int(digits[6:8]))
        except ValueError:
            return None
    if len(value) >= 4 and value[:4].isdigit():
        year = int(value[:4])
        if 1500 <= year <= 2100:
            return date(year, 1, 1)
    return None


def _prefer_language(elements: list[ET.Element], language: str = "en") -> ET.Element | None:
    """Return the element whose ``lang`` matches, else the first one present.

    EPO returns the same title in several languages (observed de/fr/en). Picking
    the first blindly would store a German or French title for an English
    platform, so English is preferred and the fallback is recorded by the caller.
    """
    if not elements:
        return None
    for element in elements:
        if (element.get("lang") or "").lower().startswith(language):
            return element
    return elements[0]


def _itertext(element: ET.Element | None) -> str | None:
    if element is None:
        return None
    return _clean("".join(element.itertext()))


def _fault(response: httpx.Response) -> tuple[str | None, str | None]:
    """Extract ``(code, message)`` from an EPO XML fault body."""
    if not response.content:
        return None, None
    try:
        root = ET.fromstring(response.content)
    except ET.ParseError:
        return None, None
    code = root.findtext("code")
    message = root.findtext("message")
    return (
        _clean(code),
        _clean(message) or (_clean(" ".join(root.itertext())) or "")[:200] or None,
    )


def _publication_refs(root: ET.Element) -> list[dict[str, str]]:
    """Pull ``{country, doc_number, kind, family_id}`` out of a search response."""
    refs: list[dict[str, str]] = []
    for reference in root.findall(".//ops:publication-reference", _EPO):
        document_id = reference.find("ex:document-id[@document-id-type='docdb']", _EPO)
        if document_id is None:
            continue
        country = _clean(document_id.findtext("ex:country", None, _EPO))
        doc_number = _clean(document_id.findtext("ex:doc-number", None, _EPO))
        kind = _clean(document_id.findtext("ex:kind", None, _EPO)) or ""
        if not country or not doc_number:
            continue
        refs.append(
            {
                "country": country,
                "doc_number": doc_number,
                "kind": kind,
                "family_id": reference.get("family-id") or "",
            }
        )
    return refs


def _biblio_search_totals(root: ET.Element) -> tuple[int | None, int | None]:
    search = root.find(".//ops:biblio-search", _EPO)
    if search is None:
        return None, None

    def as_int(key: str) -> int | None:
        raw = search.get(key)
        try:
            return int(raw) if raw is not None else None
        except ValueError:
            return None

    return as_int("total-result-count"), as_int("publications-count")


class EpoOpsConnector(SourceConnector):
    """Search EPO OPS and map European/worldwide patents to ``patent`` documents."""

    name = "EPO Open Patent Services"
    base_url = "https://ops.epo.org"
    source_type = "api"
    access_method = (
        "REST (OPS 3.2) with OAuth2 client-credentials; CQL search + per-record "
        "bibliographic enrichment. Governed by the EPO Fair use charter"
    )

    def __init__(
        self,
        *,
        query: str,
        consumer_key: str = "",
        consumer_secret: str = "",
        country: str | None = None,
        page_size: int = 25,
        request_interval_seconds: float = MIN_REQUEST_INTERVAL_SECONDS,
        enrich: bool = True,
        client: httpx.Client | None = None,
        sleep_fn: Any = None,
    ) -> None:
        self.query = (query or "").strip()
        if not self.query:
            raise PermanentSourceError(
                "EPO OPS requires a search query; refusing to fetch everything."
            )
        self.consumer_key = consumer_key.strip()
        self.consumer_secret = consumer_secret.strip()
        if not self.consumer_key or not self.consumer_secret:
            raise PermanentSourceError(
                "EPO OPS requires EPO_OPS_CONSUMER_KEY and EPO_OPS_CONSUMER_SECRET; "
                "the API uses OAuth2 client-credentials, so both halves are needed."
            )
        #: CQL country filter, e.g. ``EP``. Applied as a publication-number prefix.
        self.country = (country or "").strip().upper() or None
        self.page_size = max(1, min(page_size, MAX_RANGE))
        self.request_interval_seconds = max(
            MIN_REQUEST_INTERVAL_SECONDS, request_interval_seconds
        )
        #: Enrichment is what produces a real title; without it a search result
        #: carries no title at all, so it is on by default and the cost is
        #: ``1 + N`` requests per page (see the module docstring).
        self.enrich = enrich
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=45.0)
        self._sleep = sleep_fn or time.sleep
        self._last_request_at: float | None = None
        self._access_token: str | None = None
        self._token_expires_at: float = 0.0

    # ------------------------------------------------------------------ query

    def build_cql(self) -> str:
        """The CQL expression sent as ``q``.

        A free-text query is matched against title *or* abstract, which is the
        documented way to express full-text search in CQL. The country filter is
        a publication-number prefix (``pn=EP``), so it constrains the corpus
        rather than the text.
        """
        # A quote inside the query would terminate the CQL literal, so quotes are
        # removed and the whitespace they leave behind is collapsed — otherwise
        # `lithium "ion" battery` becomes `lithium  ion  battery` in the query.
        escaped = " ".join(self.query.replace('"', " ").split())
        expression = f'(ti="{escaped}" or ab="{escaped}")'
        if self.country:
            expression = f"{expression} and pn={self.country}"
        return expression

    # ------------------------------------------------------------------- auth

    def _authorization_header(self) -> dict[str, str]:
        """Basic credentials for the token request; never log or expose these."""
        raw = f"{self.consumer_key}:{self.consumer_secret}"
        encoded = base64.b64encode(raw.encode("utf-8")).decode("ascii")
        return {"Authorization": f"Basic {encoded}"}

    def access_token(self) -> str:
        """Return a cached bearer token, requesting one only when it has expired.

        OPS issues tokens that live ~20 minutes (observed ``expires_in: 1199``).
        Requesting a token per call would multiply the request count for no
        benefit, so it is cached until shortly before expiry.
        """
        now = time.monotonic()
        if self._access_token and now < self._token_expires_at:
            return self._access_token

        self._throttle()
        try:
            response = self._client.post(
                AUTH_URL,
                headers={
                    **self._authorization_header(),
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                },
                content="grant_type=client_credentials",
            )
        except httpx.HTTPError as exc:
            # Transport failures are transient: retry with back-off rather than
            # aborting the run on one slow or reset connection.
            raise TransientSourceError(f"EPO OPS auth network failure: {exc}") from exc
        self._raise_for_status(response, stage="auth")
        payload = response.json()
        token = payload.get("access_token")
        if not isinstance(token, str) or not token:
            raise PermanentSourceError(
                "EPO OPS returned no access_token; the consumer key/secret pair was "
                "accepted but the token payload was empty."
            )
        try:
            seconds = float(payload.get("expires_in"))
        except (TypeError, ValueError):
            seconds = 600.0
        self._access_token = token
        self._token_expires_at = time.monotonic() + max(
            30.0, seconds - TOKEN_SAFETY_MARGIN_SECONDS
        )
        return token

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token()}",
            "Accept": "application/xml",
        }

    # ------------------------------------------------------------------ fetch

    def search(
        self, *, offset: int, count: int
    ) -> tuple[list[dict[str, str]], int | None]:
        """One CQL search page: returns ``(references, total_result_count)``.

        Beware the shape of what comes back: OPS search yields publication
        *references* (country/doc-number/kind) and nothing else — no title, no
        abstract. Enrichment is a separate call per reference.
        """
        begin = offset + 1
        end = min(offset + min(count, MAX_RANGE), offset + MAX_RANGE)
        self._throttle()
        try:
            response = self._client.get(
                SEARCH_URL,
                headers=self._headers(),
                params={"q": self.build_cql(), "Range": f"{begin}-{end}"},
            )
        except httpx.HTTPError as exc:
            # Transport failures are transient: retry with back-off rather than
            # aborting the run on one slow or reset connection.
            raise TransientSourceError(f"EPO OPS search network failure: {exc}") from exc
        if response.status_code == 404:
            # Documented OPS semantics: 404 also means "empty result set for the
            # supplied query", so an unmatched query is an empty page, not an error.
            return [], 0
        self._raise_for_status(response, stage="search")
        root = ET.fromstring(response.content)
        total, _published = _biblio_search_totals(root)
        return _publication_refs(root), total

    def fetch_publication(self, reference: dict[str, str]) -> dict[str, Any]:
        """Enrich one search reference with ``biblio,abstract`` in a single call.

        The combined path is deliberate: ``biblio`` plus ``abstract`` would cost
        two requests where this costs one.
        """
        docdb = ".".join(
            part
            for part in (
                reference.get("country", ""),
                reference.get("doc_number", ""),
                reference.get("kind", ""),
            )
            if part
        )
        self._throttle()
        try:
            response = self._client.get(
                f"{PUBLICATION_URL}/docdb/{docdb}/biblio,abstract",
                headers=self._headers(),
            )
        except httpx.HTTPError as exc:
            # Transport failures are transient: retry with back-off rather than
            # aborting the run on one slow or reset connection.
            raise TransientSourceError(
                f"EPO OPS publication network failure: {exc}"
            ) from exc
        if response.status_code == 404:
            # Documented meaning: the document is not in OPS. Not retryable.
            return {**reference, "unavailable": "not found in OPS (404)"}
        self._raise_for_status(response, stage="publication")
        return self.parse_document(response.content, reference)

    @staticmethod
    def parse_document(
        payload: bytes, reference: dict[str, str] | None = None
    ) -> dict[str, Any]:
        """Turn one ``exchange-document`` XML payload into a flat record dict.

        Parsing happens from raw bytes on purpose: OPS declares UTF-8 in the XML
        prolog while the HTTP header charset is unreliable, and decoding through
        ``Response.text`` mojibakes accented titles (observed ``MAT?RIAU``).

        A payload that is not well-formed XML is a *permanent* failure: the same
        bytes will not parse on a retry, so it is classified rather than allowed
        to escape as an untyped parser error.
        """
        try:
            root = ET.fromstring(payload)
        except ET.ParseError as exc:
            raise PermanentSourceError(
                f"EPO OPS returned a payload that is not valid XML: {exc}"
            ) from exc
        document = root.find(".//ex:exchange-document", _EPO)
        if document is None:
            return {
                **(reference or {}),
                "unavailable": "no exchange-document in payload",
            }

        reference = reference or {}
        titles = document.findall(".//ex:invention-title", _EPO)
        chosen_title = _prefer_language(titles)
        abstract_element = _prefer_language(document.findall(".//ex:abstract", _EPO))

        def names(path: str) -> list[str]:
            return [
                value
                for value in (
                    _clean(element.text)
                    for element in document.findall(path, _EPO)
                )
                if value
            ]

        ipcr = [
            value
            for value in (
                _clean(" ".join(element.itertext()))
                for element in document.findall(
                    ".//ex:classifications-ipcr/ex:classification-ipcr/ex:text", _EPO
                )
            )
            if value
        ]

        return {
            "country": document.get("country") or reference.get("country", ""),
            "doc_number": document.get("doc-number") or reference.get("doc_number", ""),
            "kind": document.get("kind") or reference.get("kind", ""),
            "family_id": document.get("family-id") or reference.get("family_id", ""),
            "title": _itertext(chosen_title),
            "title_langs": [(element.get("lang") or "").lower() for element in titles],
            "abstract": _itertext(abstract_element),
            "abstract_lang": (
                abstract_element.get("lang") if abstract_element is not None else None
            ),
            "publication_date": document.findtext(
                ".//ex:publication-reference/ex:document-id"
                "[@document-id-type='docdb']/ex:date",
                None,
                _EPO,
            ),
            "applicants": names(".//ex:applicant-name/ex:name"),
            "inventors": names(".//ex:inventor-name/ex:name"),
            "ipcr": ipcr,
        }

    def fetch_page(self, *, cursor: str | None, limit: int) -> FetchPage:
        """Search one page, then enrich each reference into a full record.

        ``cursor`` is the integer offset as a string. Cost per page is
        ``1 + len(records)`` OPS calls when enrichment is on, which is the honest
        price of a real title — OPS search alone returns none.
        """
        offset = int(cursor) if cursor else 0
        count = min(limit, MAX_RANGE)
        references, total = self.search(offset=offset, count=count)

        records: list[dict[str, Any]] = []
        for reference in references:
            if self.enrich:
                records.append(self.fetch_publication(reference))
            else:
                records.append(dict(reference))

        next_cursor: str | None = None
        if references:
            following = offset + len(references)
            if total is None or following < total:
                next_cursor = str(following)
        return FetchPage(
            records=records,
            next_cursor=next_cursor,
            total_available=total,
        )

    # -------------------------------------------------------------------- map

    def map_record(self, record: dict[str, Any]) -> MappedRecord:
        country = str(record.get("country") or "").strip().upper()
        doc_number = str(record.get("doc_number") or "").strip()
        kind = str(record.get("kind") or "").strip()
        if not country or not doc_number:
            raise PermanentSourceError(
                "EPO record without a country/doc-number pair; cannot persist."
            )

        docdb = ".".join(part for part in (country, doc_number, kind) if part)
        title = record.get("title")
        if record.get("unavailable") or not title:
            # A patent row without a title cannot satisfy the documents table
            # (title is NOT NULL) and inventing one is not an option.
            raise PermanentSourceError(
                f"EPO {docdb} carries no invention title "
                f"({record.get('unavailable') or 'title missing'}); refusing to store a "
                "titleless patent."
            )

        notes: list[str] = []
        title_langs = [lang for lang in (record.get("title_langs") or []) if lang]
        if title_langs and "en" not in title_langs:
            notes.append(
                f"no English title in OPS (available: {', '.join(sorted(set(title_langs)))}); "
                "the stored title is the source's own wording"
            )
        abstract = record.get("abstract")
        if not abstract:
            notes.append("no abstract published by OPS for this document")
        applicants = list(record.get("applicants") or [])
        if not applicants:
            notes.append("no applicant recorded in OPS")

        published = _parse_epo_date(record.get("publication_date"))
        if published is None:
            notes.append("no publication date in OPS")

        # Espacenet is the EPO's public reading room for the same document.
        espacenet = (
            "https://worldwide.espacenet.com/patent/search?q=pn%3D"
            f"{country}{doc_number}"
        )
        values = {
            "title": title,
            "abstract": abstract,
            "document_type": "patent",
            "publication_date": published,
            "source_url": espacenet,
            "license": "EPO Open Patent Services, Fair use charter (non-paying user)",
            "attribution": "European Patent Office — Open Patent Services (OPS)",
            "doi": None,
            "patent_number": f"{country}{doc_number}",
            "raw_metadata": {
                "docdb": docdb,
                "country": country,
                "doc_number": doc_number,
                "kind": kind,
                "family_id": record.get("family_id"),
                "publication_date_raw": record.get("publication_date"),
                "applicants": applicants,
                "inventors": list(record.get("inventors") or []),
                "ipcr": list(record.get("ipcr") or []),
                "title_langs": title_langs,
                "abstract_lang": record.get("abstract_lang"),
                "source": "epo_ops",
            },
        }
        return MappedRecord(
            source_record_id=f"epo:{docdb}", values=values, notes=notes
        )

    def describe_config(self, **config: Any) -> dict[str, Any]:
        return {
            "query": self.query,
            "cql": self.build_cql(),
            "country": self.country,
            "page_size": self.page_size,
            "enrich": self.enrich,
            "request_interval_seconds": self.request_interval_seconds,
            # Never the credential values: only whether both halves are present.
            "credentials_configured": bool(self.consumer_key and self.consumer_secret),
            **config,
        }

    # --------------------------------------------------------------- plumbing

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _throttle(self) -> None:
        if self._last_request_at is not None:
            elapsed = time.monotonic() - self._last_request_at
            if elapsed < self.request_interval_seconds:
                self._sleep(self.request_interval_seconds - elapsed)
        self._last_request_at = time.monotonic()

    @staticmethod
    def _raise_for_status(response: httpx.Response, *, stage: str) -> None:
        if response.status_code < 400:
            return
        code, message = _fault(response)
        detail = message or ((response.text or "")[:200].replace("\n", " "))
        suffix = f" [{code}]" if code else ""

        if response.status_code == 401:
            raise PermanentSourceError(
                "EPO OPS rejected the credentials (401)"
                f"{suffix}: check EPO_OPS_CONSUMER_KEY and EPO_OPS_CONSUMER_SECRET "
                f"during {stage}. {detail}",
                status_code=401,
            )
        if response.status_code == 403:
            raise PermanentSourceError(
                f"EPO OPS denied access (403) during {stage}{suffix}: the access plan "
                f"does not cover this service. {detail}",
                status_code=403,
            )
        if response.status_code == 400:
            raise PermanentSourceError(
                f"EPO OPS rejected the request (400) during {stage}{suffix}: {detail}",
                status_code=400,
            )
        if response.status_code == 404:
            # Callers that treat 404 as "empty" handle it before reaching here.
            raise PermanentSourceError(
                f"EPO OPS reported not-found (404) during {stage}{suffix}: {detail}",
                status_code=404,
            )
        if response.status_code == 429:
            raise RateLimitedError(
                "EPO OPS rate limit hit (429) during "
                f"{stage}{suffix}; OPS reports quota bands in x-throttling-control and "
                f"the free tier follows the Fair use charter, so back off. {detail}"
            )
        if response.status_code >= 500:
            raise TransientSourceError(
                f"EPO OPS server error ({response.status_code}) during {stage}{suffix}: "
                f"{detail}",
                status_code=response.status_code,
            )
        raise PermanentSourceError(
            f"unexpected EPO OPS status {response.status_code} during {stage}{suffix}: "
            f"{detail}",
            status_code=response.status_code,
        )






