"""Entities read API: list, detail, and the documents that mention them.

Responses are grounded: mention counts come from real ``document_entities``
rows, and the document list carries the verbatim evidence span for every link.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.db import get_session as get_db
from app.models import DocumentEntity, Entity

router = APIRouter()


@router.get("/entities")
def list_entities(
    entity_type: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=200, description="Name substring"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(Entity)
    if entity_type:
        stmt = stmt.where(Entity.entity_type == entity_type)
    if q:
        stmt = stmt.where(Entity.canonical_name.ilike(f"%{q}%"))
    total = session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = session.scalars(stmt.order_by(Entity.entity_type, Entity.canonical_name).limit(limit).offset(offset)).all()

    items = []
    for entity in rows:
        mention_count = session.scalar(
            select(func.count())
            .select_from(DocumentEntity)
            .where(DocumentEntity.entity_id == entity.id)
        )
        items.append(
            {
                "id": str(entity.id),
                "entity_type": entity.entity_type,
                "canonical_name": entity.canonical_name,
                "aliases": entity.aliases or [],
                "mention_count": mention_count or 0,
            }
        )
    return {"total": total or 0, "limit": limit, "offset": offset, "items": items}


@router.get("/entities/{entity_id}")
def entity_detail(entity_id: uuid.UUID, session: Session = Depends(get_db)) -> dict[str, Any]:
    entity = session.get(Entity, entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail="entity not found")

    mention_count = session.scalar(
        select(func.count()).select_from(DocumentEntity).where(DocumentEntity.entity_id == entity.id)
    )
    return {
        "id": str(entity.id),
        "entity_type": entity.entity_type,
        "canonical_name": entity.canonical_name,
        "normalized_name": entity.normalized_name,
        "aliases": entity.aliases or [],
        "entity_metadata": entity.entity_metadata or {},
        "mention_count": mention_count or 0,
    }


@router.get("/entities/{entity_id}/documents")
def entity_documents(
    entity_id: uuid.UUID,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    entity = session.get(Entity, entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail="entity not found")

    base = (
        select(DocumentEntity)
        .options(joinedload(DocumentEntity.document))
        .where(DocumentEntity.entity_id == entity_id)
        .order_by(DocumentEntity.created_at)
    )
    total = session.scalar(
        select(func.count()).select_from(DocumentEntity).where(DocumentEntity.entity_id == entity_id)
    )
    links = session.scalars(base.limit(limit).offset(offset)).unique().all()

    items = [
        {
            "document_id": str(link.document_id),
            "title": link.document.title,
            "publication_date": (
                link.document.publication_date.isoformat()
                if link.document.publication_date
                else None
            ),
            "mention_type": link.mention_type,
            "extraction_method": link.extraction_method,
            "confidence": link.confidence,
            "evidence_text": link.evidence_text,
            "evidence_location": link.evidence_location,
        }
        for link in links
    ]
    return {"total": total or 0, "limit": limit, "offset": offset, "items": items}