"""Dashboard, facets and Trends & Analysis payloads.

Two rules are encoded in these models rather than in prose:

* A KPI carries ``available``. When the corpus cannot support a number the
  frontend renders "Not available" instead of a zero that reads like a fact.
* Every trend response echoes the ``filters`` and ``range`` that produced it, so
  a chart can always state its own scope. A count of indexed records is a
  property of *this corpus*, never a national statistic.
"""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import (
    ApiModel,
    CountItem,
    CoverageNote,
    NamedRef,
    RecordCard,
    YearCount,
)


class Kpi(ApiModel):
    """One headline figure on a dashboard or analysis header."""

    key: str
    label: str
    value: int = Field(ge=0)
    sublabel: str | None = None
    href: str | None = Field(
        default=None, description="Frontend route showing the records behind this number"
    )
    available: bool = Field(
        default=True, description="False when the corpus cannot support this number"
    )


class JobCard(ApiModel):
    id: str
    source_name: str | None = None
    status: str
    started_at: str | None = None
    finished_at: str | None = None
    records_fetched: int = Field(ge=0)
    records_created: int = Field(ge=0)
    records_updated: int = Field(ge=0)
    records_unchanged: int = Field(ge=0)
    records_failed: int = Field(ge=0)
    created_at: str | None = None


class SourceCoverageRow(ApiModel):
    name: str
    source_type: str
    document_count: int = Field(ge=0)
    last_ingested_at: str | None = None
    last_job_status: str | None = None


class ReviewQueue(ApiModel):
    """Work waiting for a human. All three are live counts, never estimates."""

    pending_relationships: int = Field(ge=0)
    needs_review_links: int = Field(ge=0)
    documents_pending_processing: int = Field(ge=0)


class OverviewResponse(ApiModel):
    """The Dashboard payload — one request, every number traceable to a table."""

    generated_at: str
    kpis: list[Kpi] = Field(default_factory=list)
    documents_total: int = Field(ge=0)
    records_by_type: list[CountItem] = Field(default_factory=list)
    records_by_year: list[YearCount] = Field(default_factory=list)
    records_missing_year: int = Field(ge=0)
    records_by_source: list[SourceCoverageRow] = Field(default_factory=list)
    entities_by_type: list[CountItem] = Field(default_factory=list)
    top_minerals: list[CountItem] = Field(default_factory=list)
    top_technologies: list[CountItem] = Field(default_factory=list)
    top_organisations: list[CountItem] = Field(default_factory=list)
    recent_records: list[RecordCard] = Field(default_factory=list)
    recent_jobs: list[JobCard] = Field(default_factory=list)
    review_queue: ReviewQueue
    relationships_by_status: dict[str, int] = Field(default_factory=dict)
    coverage: list[CoverageNote] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class FacetsResponse(ApiModel):
    """Filter options for search and analysis screens, each with its counts."""

    document_types: list[CountItem] = Field(default_factory=list)
    sources: list[CountItem] = Field(default_factory=list)
    years: list[YearCount] = Field(default_factory=list)
    minerals: list[NamedRef] = Field(default_factory=list)
    technologies: list[NamedRef] = Field(default_factory=list)
    organisations: list[NamedRef] = Field(default_factory=list)


class TrendSeries(ApiModel):
    """One line/bar group on a trend chart."""

    key: str
    label: str
    points: list[YearCount] = Field(default_factory=list)
    total: int = Field(ge=0, description="Every matching record in this group")
    dated_total: int = Field(
        default=0,
        ge=0,
        description="Records in this group that carry a year; the points sum to this, "
        "which is why it can be smaller than ``total``",
    )


class AppliedFilters(ApiModel):
    """Echo of what the caller asked for, so a chart can caption itself."""

    mineral: str | None = None
    mineral_id: str | None = None
    technology: str | None = None
    technology_id: str | None = None
    organisation: str | None = None
    organisation_id: str | None = None
    document_type: str | None = None
    source: str | None = None
    year_from: int | None = None
    year_to: int | None = None
    group_by: str = "document_type"


class TrendsResponse(ApiModel):
    filters: AppliedFilters
    range: dict[str, int | None] = Field(
        default_factory=dict, description="Observed min/max publication year in scope"
    )
    series: list[TrendSeries] = Field(default_factory=list)
    distribution: list[CountItem] = Field(default_factory=list)
    observed_year_totals: list[YearCount] = Field(
        default_factory=list, description="All in-scope records by year, before grouping"
    )
    total_records: int = Field(ge=0)
    total_without_year: int = Field(ge=0)
    notes: list[str] = Field(default_factory=list)
