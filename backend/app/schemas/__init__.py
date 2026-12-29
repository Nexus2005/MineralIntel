"""Typed request/response models for the MineralIntel API.

The package was declared in Phase 1 but left empty; every router returned bare
``dict[str, Any]``, so the OpenAPI schema said nothing about field nullability
and the frontend had to guess. These modules close that gap for the read-only
and analysis surfaces added in this phase, which is what makes
``frontend/src/lib/types.ts`` checkable against the running server.
"""

from app.schemas.analytics import (
    AppliedFilters,
    FacetsResponse,
    JobCard,
    Kpi,
    OverviewResponse,
    ReviewQueue,
    SourceCoverageRow,
    TrendSeries,
    TrendsResponse,
)
from app.schemas.catalog import (
    ActivityYear,
    CatalogDetail,
    CatalogPage,
    CatalogRow,
    CoverageResponse,
    CoverageSource,
)
from app.schemas.common import (
    ApiModel,
    CountItem,
    CoverageNote,
    EvidenceSpan,
    NamedRef,
    Page,
    RecordCard,
    RelatedCounts,
    SourceRef,
    YearCount,
)
from app.schemas.gaps import (
    GapCandidate,
    GapListResponse,
    GapOverviewResponse,
    HeatmapCell,
    HeatmapResponse,
    Insight,
    OverlapListResponse,
    OverlapPair,
    SharedFeature,
)
from app.schemas.research import (
    AlertCreate,
    AlertDeleteResponse,
    AlertMatch,
    AlertOut,
    AlertsResponse,
    AlertUpdate,
    ResearchFilters,
    ResearchRequest,
    ResearchSection,
    ResearchSessionOut,
    ResearchSessionPage,
    ResearchSessionRow,
)
from app.schemas.site_content import (
    SiteContentBulkUpdate,
    SiteContentOut,
    SiteContentUpdate,
    SiteImageOut,
)

__all__ = [
    "ActivityYear",
    "AlertCreate",
    "AlertDeleteResponse",
    "AlertMatch",
    "AlertOut",
    "AlertsResponse",
    "AlertUpdate",
    "ApiModel",
    "AppliedFilters",
    "CatalogDetail",
    "CatalogPage",
    "CatalogRow",
    "CountItem",
    "CoverageNote",
    "CoverageResponse",
    "CoverageSource",
    "EvidenceSpan",
    "FacetsResponse",
    "GapCandidate",
    "GapListResponse",
    "GapOverviewResponse",
    "HeatmapCell",
    "HeatmapResponse",
    "Insight",
    "JobCard",
    "Kpi",
    "NamedRef",
    "OverlapListResponse",
    "OverlapPair",
    "OverviewResponse",
    "Page",
    "RecordCard",
    "RelatedCounts",
    "ResearchFilters",
    "ResearchRequest",
    "ResearchSection",
    "ResearchSessionOut",
    "ResearchSessionPage",
    "ResearchSessionRow",
    "ReviewQueue",
    "SharedFeature",
    "SiteContentBulkUpdate",
    "SiteContentOut",
    "SiteContentUpdate",
    "SiteImageOut",
    "SourceCoverageRow",
    "SourceRef",
    "TrendSeries",
    "TrendsResponse",
    "YearCount",
]

