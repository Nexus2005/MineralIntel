"""Dashboard, facets, coverage and Trends & Analysis endpoints.

Read-only. Every response is a live aggregate over ``documents``,
``document_entities`` and ``entity_relationships``; nothing is cached and no
number is authored in this layer.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.repositories import analytics as analytics_repo

router = APIRouter(tags=["analytics"])


@router.get("/overview")
def overview(
    recent_records: int = Query(default=8, ge=1, le=50),
    recent_jobs: int = Query(default=5, ge=1, le=50),
    top: int = Query(default=8, ge=1, le=25),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """The Dashboard payload — one request, every number traceable to a table."""
    return analytics_repo.platform_overview(
        session, recent_records=recent_records, recent_jobs=recent_jobs, top=top
    )


@router.get("/facets")
def facets(
    entity_limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Filter values for search and analysis screens, each with its true count."""
    return analytics_repo.facets(session, entity_limit=entity_limit)


@router.get("/coverage")
def coverage(session: Session = Depends(get_session)) -> dict[str, Any]:
    """What the platform has indexed, stated so it cannot overclaim."""
    return analytics_repo.coverage_report(session)


@router.get("/trends")
def trends(
    mineral_id: str | None = Query(default=None, description="Mineral entity UUID"),
    technology_id: str | None = Query(default=None, description="Technology entity UUID"),
    organisation_id: str | None = Query(default=None, description="Organisation entity UUID"),
    document_type: str | None = Query(default=None),
    source: str | None = Query(default=None, description="Source name"),
    year_from: int | None = Query(default=None, ge=1500, le=2100),
    year_to: int | None = Query(default=None, ge=1500, le=2100),
    group_by: str = Query(default="document_type", pattern="^(document_type|source|mineral|technology|organisation)$"),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Year-by-year activity inside a scope, split by one grouping dimension.

    The response echoes the filters and the observed year range, so a chart can
    always caption its own scope. A malformed entity id is treated as no filter
    rather than raising, so a stale bookmark returns data instead of a 500.
    """
    return analytics_repo.trend_report(
        session,
        mineral_id=analytics_repo.uuid_or_none(mineral_id),
        technology_id=analytics_repo.uuid_or_none(technology_id),
        organisation_id=analytics_repo.uuid_or_none(organisation_id),
        document_type=document_type,
        source=source,
        year_from=year_from,
        year_to=year_to,
        group_by=group_by,
    )


@router.get("/map/countries")
def map_countries(
    mineral_id: str | None = Query(default=None, description="Mineral entity UUID"),
    technology_id: str | None = Query(default=None, description="Technology entity UUID"),
    organisation_id: str | None = Query(default=None, description="Organisation entity UUID"),
    document_type: str | None = Query(default=None),
    source: str | None = Query(default=None, description="Source name"),
    year_from: int | None = Query(default=None, ge=1500, le=2100),
    year_to: int | None = Query(default=None, ge=1500, le=2100),
    limit: int = Query(default=120, ge=1, le=250),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Country-level activity for the Global Activity Map.

    Geography comes from ``documents.raw_metadata.authorships[].countries``
    (ISO-2 codes recorded by the upstream source), never authored here. The
    response states how many in-scope records carry no country at all, so the
    UI can say exactly what a bubble is and what it is not.
    """
    return analytics_repo.map_country_activity(
        session,
        mineral_id=analytics_repo.uuid_or_none(mineral_id),
        technology_id=analytics_repo.uuid_or_none(technology_id),
        organisation_id=analytics_repo.uuid_or_none(organisation_id),
        document_type=document_type,
        source=source,
        year_from=year_from,
        year_to=year_to,
        limit=limit,
    )
