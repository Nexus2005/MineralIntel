"""Evidence-graph service (Phase 8).

Governing rule: **similarity is not relationship.** No function here will
create an edge from co-mention alone. A relationship may only be created
through :func:`create_relationship`, which requires at least one evidence row
carrying a verbatim span. Inferred edges start as ``pending`` and are never
counted as verified facts until a human promotes them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Entity, EntityRelationship, RelationshipEvidence

# Closed predicate vocabulary keeps the graph queryable; free-text predicates
# would fragment the space into near-duplicates.
ALLOWED_PREDICATES = (
    "used_in",
    "produces",
    "processed_by",
    "located_in",
    "developed_by",
    "collaborates_with",
    "supplies",
    "funded_by",
)

# Extraction methods allowed for evidence rows (mirrors the DB CHECK).
ALLOWED_METHODS = ("dictionary", "rule", "ner", "llm", "manual")


class GraphValidationError(ValueError):
    """Raised when a relationship would violate the evidence contract."""


@dataclass
class Neighborhood:
    """Result of a bounded traversal from one entity."""

    root: dict
    nodes: list[dict] = field(default_factory=list)
    edges: list[dict] = field(default_factory=list)


def create_relationship(
    session: Session,
    *,
    subject_entity_id: UUID,
    predicate: str,
    object_entity_id: UUID,
    relationship_type: str = "inferred",
    confidence: float | None = None,
    evidence: list[dict] | None = None,
) -> tuple[EntityRelationship, bool]:
    """Create (or return the existing) relationship with mandatory evidence.

    ``evidence`` items need ``evidence_text`` and ``extraction_method``;
    ``document_id`` and ``evidence_location`` are optional. At least one item
    is required — an edge without evidence must not exist.
    """
    if predicate not in ALLOWED_PREDICATES:
        raise GraphValidationError(
            f"predicate must be one of {', '.join(ALLOWED_PREDICATES)}"
        )
    if relationship_type not in ("explicit", "inferred", "review_required"):
        raise GraphValidationError(
            "relationship_type must be explicit, inferred or review_required"
        )
    if subject_entity_id == object_entity_id:
        raise GraphValidationError("subject and object must differ")
    if not evidence:
        raise GraphValidationError(
            "at least one evidence item is required; co-mention alone is not evidence"
        )
    for item in evidence:
        if not (item.get("evidence_text") or "").strip():
            raise GraphValidationError("every evidence item needs evidence_text")
        if item.get("extraction_method") not in ALLOWED_METHODS:
            raise GraphValidationError(
                f"extraction_method must be one of {', '.join(ALLOWED_METHODS)}"
            )

    if session.get(Entity, subject_entity_id) is None or session.get(Entity, object_entity_id) is None:
        raise GraphValidationError("subject or object entity not found")

    # Idempotency: triple uniqueness in the DB, checked here first so re-runs
    # return the existing edge instead of failing.
    existing = session.scalar(
        select(EntityRelationship).where(
            EntityRelationship.subject_entity_id == subject_entity_id,
            EntityRelationship.predicate == predicate,
            EntityRelationship.object_entity_id == object_entity_id,
        )
    )
    if existing is not None:
        return existing, False

    rel = EntityRelationship(
        subject_entity_id=subject_entity_id,
        predicate=predicate,
        object_entity_id=object_entity_id,
        relationship_type=relationship_type,
        status="pending" if relationship_type != "explicit" else "active",
        confidence=confidence,
    )
    session.add(rel)
    session.flush()

    for item in evidence:
        session.add(
            RelationshipEvidence(
                relationship_id=rel.id,
                document_id=item.get("document_id"),
                evidence_text=item["evidence_text"],
                evidence_location=item.get("evidence_location"),
                extraction_method=item["extraction_method"],
                review_status="needs_review",
            )
        )
    session.flush()
    return rel, True


def list_relationships(
    session: Session,
    *,
    predicate: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[int, list[EntityRelationship]]:
    stmt = (
        select(EntityRelationship)
        .options(
            joinedload(EntityRelationship.subject),
            joinedload(EntityRelationship.object),
        )
        .order_by(EntityRelationship.created_at.desc())
    )
    if predicate:
        stmt = stmt.where(EntityRelationship.predicate == predicate)
    if status:
        stmt = stmt.where(EntityRelationship.status == status)
    total = session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = session.scalars(stmt.limit(limit).offset(offset)).unique().all()
    return total or 0, list(rows)


def entity_neighborhood(
    session: Session, entity_id: UUID, *, depth: int = 1, max_nodes: int = 100
) -> Neighborhood:
    """Bounded adjacency walk. Depth and size are capped so one query can
    never fan out over the whole graph."""
    depth = max(1, min(depth, 3))
    max_nodes = max(1, min(max_nodes, 500))

    root = session.get(Entity, entity_id)
    if root is None:
        raise LookupError("entity not found")

    nodes: dict[UUID, dict] = {}
    edges: dict[UUID, dict] = {}
    nodes[entity_id] = _node(root)
    frontier = [entity_id]

    for _ in range(depth):
        if len(nodes) >= max_nodes or not frontier:
            break
        nxt: list[UUID] = []
        rows = session.scalars(
            select(EntityRelationship)
            .options(
                joinedload(EntityRelationship.subject),
                joinedload(EntityRelationship.object),
            )
            .where(
                (EntityRelationship.subject_entity_id.in_(frontier))
                | (EntityRelationship.object_entity_id.in_(frontier))
            )
            .where(EntityRelationship.status != "rejected")
            .limit(max_nodes - len(nodes))
        ).unique().all()
        for rel in rows:
            edges[rel.id] = _edge(rel)
            for endpoint in (rel.subject, rel.object):
                if endpoint.id not in nodes:
                    nodes[endpoint.id] = _node(endpoint)
                    nxt.append(endpoint.id)
        frontier = nxt

    return Neighborhood(
        root=nodes[entity_id], nodes=list(nodes.values()), edges=list(edges.values())
    )


def _node(entity: Entity) -> dict:
    return {
        "id": str(entity.id),
        "entity_type": entity.entity_type,
        "canonical_name": entity.canonical_name,
    }


def _edge(rel: EntityRelationship) -> dict:
    return {
        "id": str(rel.id),
        "subject_id": str(rel.subject_entity_id),
        "predicate": rel.predicate,
        "object_id": str(rel.object_entity_id),
        "relationship_type": rel.relationship_type,
        "status": rel.status,
        "confidence": rel.confidence,
    }


def set_relationship_status(
    session: Session, relationship_id: UUID, *, status: str
) -> EntityRelationship:
    """Human review: promote a pending edge to active, or reject it."""
    if status not in ("active", "rejected", "pending"):
        raise GraphValidationError("status must be active, rejected or pending")
    rel = session.get(EntityRelationship, relationship_id)
    if rel is None:
        raise LookupError("relationship not found")
    rel.status = status
    # Reviewed evidence follows the edge decision.
    for ev in session.scalars(
        select(RelationshipEvidence).where(RelationshipEvidence.relationship_id == rel.id)
    ).all():
        ev.review_status = "verified" if status == "active" else "rejected"
    session.commit()
    return rel


def relationship_evidence(
    session: Session, relationship_id: UUID
) -> list[RelationshipEvidence]:
    return list(
        session.scalars(
            select(RelationshipEvidence)
            .where(RelationshipEvidence.relationship_id == relationship_id)
            .order_by(RelationshipEvidence.created_at)
        ).all()
    )
