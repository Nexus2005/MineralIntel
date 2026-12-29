"""Graph read/review API (Phase 8).

Every edge returned carries its predicate, type and review status. Edges are
created only through POST /relationships with evidence; this API never derives
a relationship from co-mention.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_session as get_db
from app.models import EntityRelationship
from app.services.graph import service as graph_service

router = APIRouter()


def _serialize_relationship(rel: EntityRelationship) -> dict[str, Any]:
    return {
        "id": str(rel.id),
        "subject": {
            "id": str(rel.subject.id),
            "canonical_name": rel.subject.canonical_name,
            "entity_type": rel.subject.entity_type,
        },
        "predicate": rel.predicate,
        "object": {
            "id": str(rel.object.id),
            "canonical_name": rel.object.canonical_name,
            "entity_type": rel.object.entity_type,
        },
        "relationship_type": rel.relationship_type,
        "status": rel.status,
        "confidence": rel.confidence,
        "created_at": rel.created_at.isoformat(),
    }


class EvidenceIn(BaseModel):
    evidence_text: str = Field(min_length=1)
    document_id: uuid.UUID | None = None
    evidence_location: str | None = None
    extraction_method: str


class RelationshipCreate(BaseModel):
    subject_entity_id: uuid.UUID
    predicate: str
    object_entity_id: uuid.UUID
    relationship_type: str = "inferred"
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    evidence: list[EvidenceIn] = Field(min_length=1)


class StatusUpdate(BaseModel):
    status: str


@router.get("/graph/relationships")
def list_relationships(
    predicate: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    total, rows = graph_service.list_relationships(
        session, predicate=predicate, status=status, limit=limit, offset=offset
    )
    return {"total": total, "limit": limit, "offset": offset, "items": [_serialize_relationship(r) for r in rows]}


@router.post("/graph/relationships", status_code=201)
def create_relationship(
    payload: RelationshipCreate, session: Session = Depends(get_db)
) -> dict[str, Any]:
    try:
        rel, created = graph_service.create_relationship(
            session,
            subject_entity_id=payload.subject_entity_id,
            predicate=payload.predicate,
            object_entity_id=payload.object_entity_id,
            relationship_type=payload.relationship_type,
            confidence=payload.confidence,
            evidence=[item.model_dump() for item in payload.evidence],
        )
    except graph_service.GraphValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not created:
        raise HTTPException(status_code=409, detail="relationship already exists")
    session.commit()
    return _serialize_relationship(rel)


@router.get("/graph/relationships/{relationship_id}")
def relationship_detail(
    relationship_id: uuid.UUID, session: Session = Depends(get_db)
) -> dict[str, Any]:
    rel = session.get(EntityRelationship, relationship_id)
    if rel is None:
        raise HTTPException(status_code=404, detail="relationship not found")
    data = _serialize_relationship(rel)
    evidence = graph_service.relationship_evidence(session, rel.id)
    data["evidence"] = [
        {
            "id": str(ev.id),
            "document_id": str(ev.document_id) if ev.document_id else None,
            "evidence_text": ev.evidence_text,
            "evidence_location": ev.evidence_location,
            "extraction_method": ev.extraction_method,
            "review_status": ev.review_status,
        }
        for ev in evidence
    ]
    return data


@router.patch("/graph/relationships/{relationship_id}/status")
def update_relationship_status(
    relationship_id: uuid.UUID,
    payload: StatusUpdate,
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        rel = graph_service.set_relationship_status(
            session, relationship_id, status=payload.status
        )
    except graph_service.GraphValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="relationship not found") from exc
    return _serialize_relationship(rel)


@router.get("/graph/entities/{entity_id}/neighborhood")
def entity_neighborhood(
    entity_id: uuid.UUID,
    depth: int = Query(default=1, ge=1, le=3),
    max_nodes: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        hood = graph_service.entity_neighborhood(
            session, entity_id, depth=depth, max_nodes=max_nodes
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="entity not found") from exc
    return {
        "root": hood.root,
        "nodes": hood.nodes,
        "edges": hood.edges,
        "depth": depth,
        "max_nodes": max_nodes,
    }
