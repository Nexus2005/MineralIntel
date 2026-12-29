"""Connector registry — one place that knows every evidence source.

Why a registry rather than if/else in the router: the API, the CLI worker and
the tests all need to resolve "which source is named ``arxiv``?" to a *configured*
connector. Putting that decision here means a new source is added in one file, and
a source whose key is missing fails with a clear, actionable message naming the
environment variable instead of an authentication error from upstream.

Every builder takes the runtime settings and returns a ready ``SourceConnector``,
or raises ``SourceNotConfigured`` when required credentials are absent. Nothing
here touches the network or the database.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from app.core.config import settings
from app.services.ingestion.arxiv import ArxivConnector
from app.services.ingestion.base import SourceConnector
from app.services.ingestion.cordis import CordisConnector
from app.services.ingestion.datagovin import DataGovInConnector
from app.services.ingestion.epo_ops import EpoOpsConnector
from app.services.ingestion.kaggle import KaggleConnector, read_token
from app.services.ingestion.lens import LensPatentConnector
from app.services.ingestion.openalex import OpenAlexConnector
from app.services.ingestion.semantic_scholar import SemanticScholarConnector


class SourceNotConfigured(RuntimeError):
    """Raised when a source is requested but its credentials are missing."""

    def __init__(self, source: str, detail: str) -> None:
        super().__init__(detail)
        self.source = source
        self.detail = detail


@dataclass(frozen=True)
class SourceSpec:
    """How to describe and build one source."""

    key: str
    label: str
    document_type: str
    requires_key: bool
    env_vars: tuple[str, ...]
    build: Callable[..., SourceConnector]
    note: str


def _build_openalex(
    *,
    query: str = "",
    country: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    **_: object,
) -> SourceConnector:
    if not settings.openalex_api_key:
        raise SourceNotConfigured(
            "openalex",
            "OPENALEX_API_KEY is not configured; OpenAlex quota requires a key.",
        )
    return OpenAlexConnector(
        query=query or "critical minerals",
        api_key=settings.openalex_api_key,
        country_code=country,
        from_publication_date=from_date,
        to_publication_date=to_date,
        contact_email=settings.contact_email,
    )


def _build_arxiv(*, query: str = "", **_: object) -> SourceConnector:
    # arXiv needs no key: it needs a query or a category, and a polite cadence.
    return ArxivConnector(
        query=query,
        categories=[c for c in settings.arxiv_categories.split(",") if c.strip()],
        contact_email=settings.contact_email,
        request_interval_seconds=settings.arxiv_request_interval_seconds,
    )


def _build_semantic_scholar(*, query: str = "", **_: object) -> SourceConnector:
    if not settings.semantic_scholar_api_key:
        raise SourceNotConfigured(
            "semantic_scholar",
            "SEMANTIC_SCHOLAR_API_KEY is not configured; the approved 1 rps quota needs it.",
        )
    return SemanticScholarConnector(
        query=query or "critical minerals",
        api_key=settings.semantic_scholar_api_key,
        request_interval_seconds=settings.semantic_scholar_request_interval_seconds,
    )


def _build_lens(*, query: str = "", country: str | None = None, **_: object) -> SourceConnector:
    if not settings.lens_api_token:
        raise SourceNotConfigured(
            "lens",
            "LENS_API_TOKEN is not configured; the Lens Patent Search API sends the "
            "token as an Authorization: Bearer header (trial plans are requested at "
            "lens.org and expire on a fixed date).",
        )
    return LensPatentConnector(
        query=query or "critical minerals",
        api_token=settings.lens_api_token,
        jurisdiction=country,
        request_interval_seconds=settings.lens_request_interval_seconds,
    )


def _build_epo_ops(
    *, query: str = "", country: str | None = None, **_: object
) -> SourceConnector:
    if not settings.epo_ops_consumer_key or not settings.epo_ops_consumer_secret:
        raise SourceNotConfigured(
            "epo_ops",
            "EPO_OPS_CONSUMER_KEY and EPO_OPS_CONSUMER_SECRET are both required; OPS "
            "uses OAuth2 client-credentials, so a single key cannot authenticate.",
        )
    return EpoOpsConnector(
        query=query or "critical minerals",
        consumer_key=settings.epo_ops_consumer_key,
        consumer_secret=settings.epo_ops_consumer_secret,
        country=country,
        page_size=settings.epo_ops_page_size,
        request_interval_seconds=settings.epo_ops_request_interval_seconds,
    )


def _build_cordis(*, query: str = "", **_: object) -> SourceConnector:
    # The JSON search endpoint is public (live-verified 2026-09-22); a key is
    # optional and only sent when configured.
    return CordisConnector(api_key=settings.cordis_api_key or "", query=query)


def _build_datagovin(*, query: str = "", **_: object) -> SourceConnector:
    if not settings.data_gov_in_api_key:
        raise SourceNotConfigured(
            "data_gov_in",
            "DATA_GOV_IN_API_KEY is not configured; the resource API requires a key.",
        )
    resources = [r.strip() for r in settings.data_gov_in_resources.split(",") if r.strip()]
    return DataGovInConnector(
        api_key=settings.data_gov_in_api_key,
        resource_ids=resources,
        contact_email=settings.contact_email,
    )


def _build_kaggle(*, query: str = "", **_: object) -> SourceConnector:
    token = read_token(settings.kaggle_api_token)
    if not token:
        raise SourceNotConfigured(
            "kaggle",
            "No Kaggle credential found: set KAGGLE_API_TOKEN or write the token to "
            "~/.kaggle/access_token.",
        )
    return KaggleConnector(
        search=query, api_token=token, username=settings.kaggle_username
    )


#: Ordered so the UI lists research sources first and catalogue sources after.
SOURCE_SPECS: tuple[SourceSpec, ...] = (
    SourceSpec(
        key="openalex",
        label="OpenAlex",
        document_type="paper",
        requires_key=True,
        env_vars=("OPENALEX_API_KEY",),
        build=_build_openalex,
        note="Scholarly works with reconstructed abstracts and citation metadata.",
    ),
    SourceSpec(
        key="semantic_scholar",
        label="Semantic Scholar",
        document_type="paper",
        requires_key=True,
        env_vars=("SEMANTIC_SCHOLAR_API_KEY",),
        build=_build_semantic_scholar,
        note="Academic Graph papers; approved quota is 1 request/second.",
    ),
    SourceSpec(
        key="lens",
        label="Lens Patents",
        document_type="patent",
        requires_key=True,
        env_vars=("LENS_API_TOKEN",),
        build=_build_lens,
        note="Global patent corpus (Cambia); trial quota 10 requests/minute, "
        "1,000/month — the connector throttles to stay inside it.",
    ),
    SourceSpec(
        key="epo_ops",
        label="EPO OPS",
        document_type="patent",
        requires_key=True,
        env_vars=("EPO_OPS_CONSUMER_KEY", "EPO_OPS_CONSUMER_SECRET"),
        build=_build_epo_ops,
        note="European Patent Office worldwide patent data via OAuth2; each record "
        "costs one search slot plus one bibliographic call.",
    ),
    SourceSpec(
        key="arxiv",
        label="arXiv",
        document_type="paper",
        requires_key=False,
        env_vars=(),
        build=_build_arxiv,
        note="Open-access preprints. No key, but a 3-second delay is mandatory.",
    ),
    SourceSpec(
        key="cordis",
        label="CORDIS",
        document_type="project",
        requires_key=False,
        env_vars=("CORDIS_API_KEY",),
        build=_build_cordis,
        note="EU-funded R&D projects, with objective/teaser and participants; public JSON search.",
    ),
    SourceSpec(
        key="data_gov_in",
        label="data.gov.in",
        document_type="report",
        requires_key=True,
        env_vars=("DATA_GOV_IN_API_KEY", "DATA_GOV_IN_RESOURCES"),
        build=_build_datagovin,
        note="Government of India mineral royalty and production statistics.",
    ),
    SourceSpec(
        key="kaggle",
        label="Kaggle",
        document_type="dataset",
        requires_key=True,
        env_vars=("KAGGLE_API_TOKEN",),
        build=_build_kaggle,
        note="Kaggle datasets catalogue entries (metadata + link, not contents).",
    ),
)

SOURCE_KEYS: tuple[str, ...] = tuple(spec.key for spec in SOURCE_SPECS)


def get_spec(key: str) -> SourceSpec:
    for spec in SOURCE_SPECS:
        if spec.key == key:
            return spec
    raise SourceNotConfigured(
        key, f"unknown source {key!r}; known: {', '.join(SOURCE_KEYS)}"
    )


def build_connector(key: str, **kwargs: object) -> SourceConnector:
    """Build a configured connector for ``key`` or raise ``SourceNotConfigured``."""
    return get_spec(key).build(**kwargs)


def source_status(key: str | None = None) -> list[dict[str, object]]:
    """Report which sources are usable right now, and why not when they are not.

    Used by the ingestion API so the UI can show a source as unavailable *before*
    a run is attempted, rather than surfacing a 503 after the fact.
    """
    specs = (get_spec(key),) if key else SOURCE_SPECS
    rows: list[dict[str, object]] = []
    for spec in specs:
        configured = True
        detail = ""
        probe: SourceConnector | None = None
        try:
            probe = spec.build(query="probe")
        except SourceNotConfigured as exc:
            configured = False
            detail = exc.detail
        except Exception as exc:  # noqa: BLE001 - a build error must not break listing
            configured = False
            detail = f"could not initialise: {exc}"
        finally:
            # The probe opens an HTTP client; closing it keeps this listing from
            # leaking one connection pool per source per request.
            if probe is not None:
                probe.close()
        rows.append(
            {
                "key": spec.key,
                "label": spec.label,
                "document_type": spec.document_type,
                "requires_key": spec.requires_key,
                "env_vars": list(spec.env_vars),
                "configured": configured,
                "detail": detail,
                "note": spec.note,
            }
        )
    return rows
