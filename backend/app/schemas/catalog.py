"""Minerals, technologies and organisations — the three catalog surfaces.

All three are backed by the same ``entities`` table and differ only in which
``entity_type`` they filter on, so they share one row model and one detail
envelope. Records are attached through ``document_entities`` (extracted, each
with a verbatim span) — never through a keyword list held in the frontend.
"""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import (
    ApiModel,
    CoverageNote,
    EvidenceSpan,
    NamedRef,
    Page,
    RecordCard,
    RelatedCounts,
    YearCount,
)


class CatalogRow(ApiModel):
    """One row in a minerals / technologies / organisations list.

    ``record_count`` is the number of distinct documents whose stored text
    mentions this entity, i.e. a measured figure from ``document_entities``.
    """

    id: str
    entity_type: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    record_count: int = Field(ge=0, description="Distinct documents mentioning this entity")
    mention_count: int = Field(ge=0, description="Extracted mention links, including repeats")
    record_types: dict[str, int] = Field(
        default_factory=dict, description="Record counts keyed by document_type"
    )
    first_year: int | None = None
    last_year: int | None = None
    metadata: dict[str, object] = Field(
        default_factory=dict, description="Non-identity attributes stored on the entity"
    )


class CatalogPage(Page[CatalogRow]):
    """A page of catalog rows plus the filter values that produced it."""

    filters: dict[str, str] = Field(default_factory=dict)
    applied_entity_type: str | None = None


class ActivityYear(ApiModel):
    year: int
    documents: int = Field(ge=0)


class CatalogDetail(ApiModel):
    """Everything one catalog entity page needs, in a single round trip.

    Purposefully flat: the page renders sections, not nested trees, and one
    request keeps the evidence excerpts consistent with the counts.
    """

    id: str
    entity_type: str
    name: str
    normalized_name: str
    aliases: list[str] = Field(default_factory=list)
    metadata: dict[str, object] = Field(default_factory=dict)
    counts: RelatedCounts
    first_year: int | None = None
    last_year: int | None = None
    activity_by_year: list[ActivityYear] = Field(default_factory=list)
    records: list[RecordCard] = Field(default_factory=list, description="Most recent records")
    records_by_type: dict[str, list[RecordCard]] = Field(
        default_factory=dict,
        description="Records grouped by document_type, so detail pages need no extra calls",
    )
    related_technologies: list[NamedRef] = Field(default_factory=list)
    related_organisations: list[NamedRef] = Field(default_factory=list)
    related_minerals: list[NamedRef] = Field(default_factory=list)
    co_occurring: list[NamedRef] = Field(
        default_factory=list,
        description="Entities sharing documents with this one — co-occurrence, not a relationship",
    )
    evidence: list[EvidenceSpan] = Field(default_factory=list)
    relationships: list[dict[str, object]] = Field(
        default_factory=list, description="Reviewed graph edges, each with its review status"
    )
    coverage: list[CoverageNote] = Field(default_factory=list)


class CoverageSource(ApiModel):
    """One configured source and what it has actually contributed."""

    id: str
    name: str
    source_type: str
    base_url: str | None = None
    is_active: bool
    last_ingested_at: str | None = None
    document_count: int = Field(ge=0)
    documents_by_type: dict[str, int] = Field(default_factory=dict)
    first_year: int | None = None
    last_year: int | None = None
    with_abstract: int = Field(ge=0)
    with_source_url: int = Field(ge=0)
    last_job_status: str | None = None
    last_job_at: str | None = None
    last_job_failure_count: int = Field(default=0, ge=0)


class CoverageResponse(ApiModel):
    """What the platform has indexed, stated in a way that cannot overclaim."""

    sources: list[CoverageSource] = Field(default_factory=list)
    documents_total: int = Field(ge=0)
    documents_with_abstract: int = Field(ge=0)
    documents_without_abstract: int = Field(ge=0)
    documents_with_source_url: int = Field(ge=0)
    documents_without_date: int = Field(ge=0)
    entities_total: int = Field(ge=0)
    entities_by_type: dict[str, int] = Field(default_factory=dict)
    links_with_evidence: int = Field(ge=0, description="document_entities rows carrying a span")
    links_total: int = Field(ge=0)
    relationships_by_status: dict[str, int] = Field(default_factory=dict)
    distinct_years: int = Field(ge=0)
    notes: list[CoverageNote] = Field(default_factory=list)
