"""Intelligence Lab (research sessions) and Alerts payloads.

Two boundaries are modelled explicitly rather than described in documentation:

* A research session is **user-triggered**. There is no scheduler and no worker
  queue behind it, so ``ResearchSessionOut.scheduling_active`` is always False
  and the UI must not imply continuous background research.
* An alert evaluates its stored query **on demand**. ``AlertOut.last_checked_at``
  is only set when a request actually ran the match, so the timestamp can never
  read as evidence of a background monitor that does not exist.
"""

from __future__ import annotations

from pydantic import Field

from app.schemas.analytics import AppliedFilters
from app.schemas.common import ApiModel, EvidenceSpan, RecordCard


class ResearchFilters(ApiModel):
    """Scope controls offered by the Intelligence Lab. Every one is applied."""

    mineral_id: str | None = None
    technology_id: str | None = None
    organisation_id: str | None = None
    document_type: str | None = None
    source: str | None = None
    year_from: int | None = Field(default=None, ge=1500, le=2100)
    year_to: int | None = Field(default=None, ge=1500, le=2100)


class ResearchRequest(ApiModel):
    question: str = Field(min_length=4, max_length=500)
    filters: ResearchFilters = Field(default_factory=ResearchFilters)
    analysis_mode: str = Field(
        default="evidence_review",
        pattern="^(evidence_review|technology_landscape|gap_scan)$",
        description="evidence_review | technology_landscape | gap_scan",
    )
    max_records: int = Field(default=25, ge=1, le=50)
    use_ai: bool = Field(
        default=True,
        description="When false, or when no API key is configured, only the evidence "
        "set is returned — the session still completes.",
    )


class ResearchSection(ApiModel):
    """One headed block of the synthesis, so the report renders deterministically."""

    key: str
    heading: str
    body: str
    generated: bool = Field(
        default=False, description="True when an AI model wrote the prose"
    )
    grounded_in: str | None = Field(
        default=None, description="Data the block was derived from, e.g. '12 retrieved records'"
    )


class ResearchSessionRow(ApiModel):
    id: str
    question: str
    status: str
    created_at: str
    evidence_count: int = Field(ge=0)
    model: str | None = None
    latency_ms: int | None = None
    analysis_mode: str
    filters: AppliedFilters = Field(default_factory=AppliedFilters)


class ResearchSessionOut(ResearchSessionRow):
    summary: str | None = None
    sections: list[ResearchSection] = Field(default_factory=list)
    records: list[RecordCard] = Field(default_factory=list)
    evidence: list[EvidenceSpan] = Field(default_factory=list)
    gaps: list[dict[str, object]] = Field(
        default_factory=list, description="Candidate sparse combinations inside this scope"
    )
    messages: list[str] = Field(
        default_factory=list, description="Why the result looks the way it does"
    )
    coverage: list[str] = Field(default_factory=list)
    ai_used: bool = False
    scheduling_active: bool = False
    report_available: bool = True


class ResearchSessionPage(ApiModel):
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    items: list[ResearchSessionRow] = Field(default_factory=list)


class AlertCreate(ApiModel):
    name: str = Field(min_length=2, max_length=200)
    alert_type: str = Field(
        default="query",
        pattern="^(query|mineral|technology|organisation)$",
        description="query | mineral | technology | organisation",
    )
    query: str | None = Field(default=None, max_length=300)
    entity_id: str | None = None
    document_types: list[str] = Field(default_factory=list)
    frequency: str = Field(
        default="manual", pattern="^(manual|daily|weekly)$", description="manual | daily | weekly"
    )
    enabled: bool = True


class AlertUpdate(ApiModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    query: str | None = Field(default=None, max_length=300)
    document_types: list[str] | None = None
    frequency: str | None = Field(default=None, pattern="^(manual|daily|weekly)$")
    enabled: bool | None = None


class AlertMatch(ApiModel):
    record: RecordCard
    matched_term: str | None = None
    reason: str


class AlertOut(ApiModel):
    id: str
    name: str
    alert_type: str
    query: str | None = None
    entity_id: str | None = None
    entity_name: str | None = None
    document_types: list[str] = Field(default_factory=list)
    frequency: str
    enabled: bool
    created_at: str
    last_checked_at: str | None = None
    match_count: int = Field(default=0, ge=0)
    new_since_last_check: int = Field(default=0, ge=0)
    preview: list[AlertMatch] = Field(default_factory=list)
    scheduling_active: bool = False
    note: str | None = None


class AlertsResponse(ApiModel):
    total: int = Field(ge=0)
    items: list[AlertOut] = Field(default_factory=list)
    scheduling_active: bool = False
    notes: list[str] = Field(default_factory=list)


class AlertDeleteResponse(ApiModel):
    deleted: bool
    id: str
