"""Gap & Overlap endpoints.

Both surfaces are computed on request from indexed records. Two response
conventions are deliberate and must not be "cleaned up":

* a gap candidate carries ``statement`` and ``rationale``, and the wording is
  fixed — the corpus supports "underrepresented in the indexed corpus", never
  "no research exists";
* an overlap pair carries ``method`` and its component scores, so a reviewer can
  see how the ranking was produced.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.repositories import gaps as gaps_repo
from app.repositories.analytics import uuid_or_none

router = APIRouter(tags=["gaps"])


@router.get("/gaps")
def gap_overview(
    top: int = Query(default=8, ge=1, le=50),
    min_score: float = Query(default=0.5, ge=0.0, le=1.0),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Heatmap, ranked sparse combinations, ranked candidate overlaps, insights."""
    return gaps_repo.gap_overview(session, top=top, min_score=min_score)


@router.get("/gaps/heatmap")
def heatmap(
    max_rows: int = Query(default=8, ge=1, le=25, description="Technology rows"),
    max_columns: int = Query(default=8, ge=1, le=25, description="Mineral columns"),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Technology x mineral cell counts, each cell against its own row/column total."""
    return gaps_repo.heatmap(session, max_rows=max_rows, max_columns=max_columns)


@router.get("/gaps/combinations")
def combinations(
    limit: int = Query(default=20, ge=1, le=100),
    sparse_threshold: int = Query(default=gaps_repo.SPARSE_THRESHOLD, ge=0, le=25),
    mineral_id: str | None = Query(default=None),
    technology_id: str | None = Query(default=None),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Sparse mineral-technology combinations, optionally pinned to one side."""
    items = gaps_repo.sparse_combinations(
        session,
        sparse_threshold=sparse_threshold,
        limit=limit,
        mineral_entity_id=uuid_or_none(mineral_id),
        technology_entity_id=uuid_or_none(technology_id),
    )
    return {
        "total": len(items),
        "limit": limit,
        "offset": 0,
        "sparse_threshold": sparse_threshold,
        "items": items,
        "notes": [
            (
                "A combination is listed when the indexed corpus is thin on it, not when "
                "nothing exists in the world."
            ),
        ],
    }


@router.get("/gaps/overlaps")
def overlaps(
    min_score: float = Query(default=0.5, ge=0.0, le=1.0),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    min_shared_entities: int = Query(default=gaps_repo.MIN_SHARED_ENTITIES, ge=1, le=20),
    document_type: str | None = Query(default=None),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Candidate overlapping record pairs, with the method that scored them."""
    result = gaps_repo.overlap_pairs(
        session,
        min_score=min_score,
        limit=limit,
        offset=offset,
        min_shared_entities=min_shared_entities,
        document_type=document_type,
    )
    return {
        "total": result["total"],
        "limit": limit,
        "offset": offset,
        "method": gaps_repo.OVERLAP_METHOD,
        "min_score": min_score,
        "items": result["items"],
        "notes": [
            (
                f"{result['candidates']} candidate pair(s) shared at least "
                f"{min_shared_entities} entities and were scored; these are the ones at or "
                f"above {min_score:.2f}."
            ),
            (
                "A score measures similarity between two indexed records. It is not "
                "evidence of duplication, infringement or equivalence."
            ),
        ],
    }
