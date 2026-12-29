"""Minerals, technologies and organisations: list and detail endpoints.

The three surfaces share one implementation because they read one table
(``entities``) and differ only by ``entity_type``. Counts are measured from
``document_entities``, so "12 records" on a list row is the same 12 that the
detail page and the search filter will return.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.repositories import catalog as catalog_repo

router = APIRouter(tags=["catalog"])

SORT_PATTERN = "^(records_desc|mentions_desc|name_asc|name_desc)$"


@router.get("/minerals")
def minerals(
    q: str | None = Query(default=None, max_length=200, description="Name or alias substring"),
    sort: str = Query(default="records_desc", pattern=SORT_PATTERN),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Mineral entities with their measured record and mention counts."""
    return catalog_repo.catalog_page(
        session, entity_type="mineral", q=q, limit=limit, offset=offset, sort=sort
    )


@router.get("/technologies")
def technologies(
    q: str | None = Query(default=None, max_length=200),
    sort: str = Query(default="records_desc", pattern=SORT_PATTERN),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Technology entities with their measured record and mention counts."""
    return catalog_repo.catalog_page(
        session, entity_type="technology", q=q, limit=limit, offset=offset, sort=sort
    )


@router.get("/organisations")
def organisations(
    q: str | None = Query(default=None, max_length=200),
    sort: str = Query(default="records_desc", pattern=SORT_PATTERN),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Institutions named in the corpus, with their measured record counts."""
    return catalog_repo.catalog_page(
        session, entity_type="institution", q=q, limit=limit, offset=offset, sort=sort
    )


@router.get("/catalog/{entity_id}")
def catalog_detail(
    entity_id: uuid.UUID,
    record_limit: int = Query(default=20, ge=1, le=100),
    evidence_limit: int = Query(default=12, ge=1, le=100),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """One catalog entity page in a single round trip.

    Returns 404 for an unknown id rather than an empty page, because an empty
    page reads as "this entity has no records".
    """
    detail = catalog_repo.catalog_detail(
        session, entity_id, record_limit=record_limit, evidence_limit=evidence_limit
    )
    if detail is None:
        raise HTTPException(status_code=404, detail="entity not found")
    return detail
