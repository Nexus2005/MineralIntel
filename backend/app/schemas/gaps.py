"""Gap & Overlap Analysis payloads.

The vocabulary here is load-bearing. Nothing in this module can express "no
research exists" or "these two technologies are equivalent", because the corpus
cannot support either claim:

* An overlap is a *candidate* with a stated method and score. A score is a
  similarity between two records in this corpus — not proof of duplication,
  infringement or equivalence.
* A gap is a mineral–technology combination that is *underrepresented in the
  indexed corpus*. Coverage is always published next to it.
"""

from __future__ import annotations

from pydantic import Field

from app.schemas.analytics import Kpi
from app.schemas.common import ApiModel, CoverageNote, RecordCard


class SharedFeature(ApiModel):
    """One reason a pair was flagged, kept inspectable rather than a bare score."""

    kind: str = Field(description="mineral | technology | document_type | term")
    value: str
    detail: str | None = None


class OverlapPair(ApiModel):
    """A candidate overlap between two records in the indexed corpus."""

    id: str = Field(description="Stable id for this pair, derived from both record ids")
    record_a: RecordCard
    record_b: RecordCard
    shared_features: list[SharedFeature] = Field(default_factory=list)
    method: str = Field(
        description="How the score was computed — always reported, never omitted"
    )
    score: float = Field(ge=0.0, le=1.0)
    token_similarity: float | None = Field(default=None, ge=0.0, le=1.0)
    entity_overlap: int = Field(default=0, ge=0)
    evidence_excerpt: str | None = None
    label: str = Field(
        default="candidate similarity",
        description="Always a candidate: no pair is presented as confirmed duplication",
    )
    review_status: str = Field(default="unreviewed")
    cross_source: bool = Field(
        default=False, description="True when the two records come from different sources"
    )


class GapCandidate(ApiModel):
    """A mineral–technology combination that is sparse in the indexed corpus."""

    id: str
    mineral_name: str | None = None
    mineral_id: str | None = None
    technology_name: str | None = None
    technology_id: str | None = None
    record_count: int = Field(ge=0)
    mineral_record_count: int = Field(ge=0)
    technology_record_count: int = Field(ge=0)
    sources: list[str] = Field(default_factory=list)
    record_types: dict[str, int] = Field(default_factory=dict)
    coverage_ratio: float = Field(
        ge=0.0,
        le=1.0,
        description="Co-occurring records ÷ the larger single-entity count; low means sparse",
    )
    opportunity_score: int = Field(ge=0, le=100, description="Ranking aid, not a prediction")
    rationale: str
    statement: str = Field(
        default="Potentially underrepresented in the indexed corpus.",
        description="Fixed honest wording; do not replace with 'no research exists'",
    )
    review_status: str = Field(default="unreviewed")
    records: list[RecordCard] = Field(default_factory=list)


class HeatmapCell(ApiModel):
    row: str
    column: str
    value: int = Field(ge=0, description="Records touching both row and column entities")
    row_total: int = Field(ge=0)
    column_total: int = Field(ge=0)
    sparse: bool = False


class HeatmapResponse(ApiModel):
    row_label: str = "Technology area"
    column_label: str = "Mineral"
    rows: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    cells: list[HeatmapCell] = Field(default_factory=list)
    max_value: int = Field(default=0, ge=0)
    scale: list[dict[str, str]] = Field(
        default_factory=list, description="Legend entries with the exact thresholds used"
    )


class Insight(ApiModel):
    """A recommendation derived from a computed figure, with that figure attached."""

    key: str
    title: str
    detail: str
    basis: str = Field(description="The measured quantity this insight rests on")


class GapOverviewResponse(ApiModel):
    generated_at: str
    kpis: list[Kpi] = Field(default_factory=list)
    heatmap: HeatmapResponse
    top_gaps: list[GapCandidate] = Field(default_factory=list)
    top_overlaps: list[OverlapPair] = Field(default_factory=list)
    insights: list[Insight] = Field(default_factory=list)
    overlap_methods: list[str] = Field(default_factory=list)
    sparse_threshold: int = Field(ge=0)
    total_records: int = Field(ge=0)
    entities_considered: int = Field(ge=0)
    coverage: list[CoverageNote] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class OverlapListResponse(ApiModel):
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    method: str
    min_score: float = Field(ge=0.0, le=1.0)
    items: list[OverlapPair] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class GapListResponse(ApiModel):
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    sparse_threshold: int = Field(ge=0)
    items: list[GapCandidate] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
