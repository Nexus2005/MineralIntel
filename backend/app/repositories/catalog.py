"""Minerals, technologies and organisations — list and detail queries.

All three surfaces read the same ``entities`` table, so they share one
implementation and differ only by ``entity_type``. The important distinction
encoded here:

* A **related entity** is co-occurrence: both are mentioned in the same indexed
  record. Co-occurrence is a candidate signal, not a verified relationship.
* A **relationship** comes from ``entity_relationships`` and always carries its
  review status, so the UI can render pending edges differently from active ones.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.models import Document, DocumentEntity, Entity, EntityRelationship
from app.repositories.analytics import (
    count_scalar,
    entity_document_facts,
    entity_mention_totals,
    entity_scope_condition,
    record_card,
    scoped_count,
    scoped_documents,
    scoped_year_histogram,
)

SORT_CHOICES = ("records_desc", "name_asc", "name_desc", "mentions_desc")

# Record types in the order a detail page lists them, so sections never shuffle
# between requests.
RECORD_SECTION_ORDER = ("patent", "paper", "project", "report", "geological", "dataset")

# The entity type that backs each catalog surface, and how that surface is named.
CATALOG_ENTITY_TYPES: dict[str, str] = {
    "minerals": "mineral",
    "technologies": "technology",
    "organisations": "institution",
}

_CONTEXT_WINDOW = 90


def _excerpt_around(text: str | None, span: str | None) -> str | None:
    """The stored text around a verbatim span, so a reviewer sees its context.

    Returns None rather than the span alone when the span cannot be located in
    the stored text — that mismatch is itself worth surfacing as "no excerpt".
    """
    if not text or not span:
        return None
    flat = " ".join(text.split())
    position = flat.lower().find(span.lower())
    if position < 0:
        return None
    start = max(0, position - _CONTEXT_WINDOW)
    end = min(len(flat), position + len(span) + _CONTEXT_WINDOW)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(flat) else ""
    return f"{prefix}{flat[start:end]}{suffix}"


def _co_occurrence(session: Session, entity_id: uuid.UUID, *, limit: int) -> list[dict[str, Any]]:
    """Entities sharing at least one indexed record with ``entity_id``.

    Counted with DISTINCT documents, ordered strongest first. This is a
    *candidate* signal only and is labelled as such in the API response.
    """
    other = aliased(DocumentEntity)
    measured = func.count(func.distinct(other.document_id))
    rows = session.execute(
        select(Entity.id, Entity.canonical_name, Entity.entity_type, measured)
        .select_from(DocumentEntity)
        .join(other, other.document_id == DocumentEntity.document_id)
        .join(Entity, Entity.id == other.entity_id)
        .where(DocumentEntity.entity_id == entity_id, other.entity_id != entity_id)
        .group_by(Entity.id, Entity.canonical_name, Entity.entity_type)
        .order_by(measured.desc(), Entity.canonical_name.asc())
        .limit(limit)
    ).all()
    return [
        {"id": str(row[0]), "name": row[1], "entity_type": row[2], "shared_documents": int(row[3])}
        for row in rows
    ]


def catalog_page(
    session: Session,
    *,
    entity_type: str,
    q: str | None = None,
    limit: int = 25,
    offset: int = 0,
    sort: str = "records_desc",
) -> dict[str, Any]:
    """One page of minerals / technologies / organisations.

    Sorted in SQL by the measured record count, not in Python, so paging stays
    correct: sorting a single page client-side would silently reshuffle rows.
    """
    if sort not in SORT_CHOICES:
        sort = "records_desc"

    filters = [Entity.entity_type == entity_type]
    if q:
        pattern = f"%{q.strip()}%"
        filters.append(
            Entity.canonical_name.ilike(pattern)
            | Entity.normalized_name.ilike(pattern)
        )

    total = count_scalar(
        session, select(func.count()).select_from(Entity).where(*filters)
    )

    measured = func.count(func.distinct(DocumentEntity.document_id))
    mentions = func.count(DocumentEntity.id)
    order = {
        "records_desc": (measured.desc(), Entity.canonical_name.asc()),
        "mentions_desc": (mentions.desc(), Entity.canonical_name.asc()),
        "name_asc": (Entity.canonical_name.asc(),),
        "name_desc": (Entity.canonical_name.desc(),),
    }[sort]

    rows = session.execute(
        select(Entity, measured)
        .outerjoin(DocumentEntity, DocumentEntity.entity_id == Entity.id)
        .where(*filters)
        .group_by(Entity.id)
        .order_by(*order)
        .limit(limit)
        .offset(offset)
    ).all()

    entities = [row[0] for row in rows]
    entity_ids = [entity.id for entity in entities]
    facts = entity_document_facts(session, entity_ids)
    mentions_by_entity = entity_mention_totals(session, entity_ids)

    items = []
    for entity in entities:
        fact = facts.get(entity.id, {})
        items.append(
            {
                "id": str(entity.id),
                "entity_type": entity.entity_type,
                "name": entity.canonical_name,
                "aliases": list(entity.aliases or []),
                "record_count": int(fact.get("record_count", 0)),
                "mention_count": mentions_by_entity.get(entity.id, 0),
                "record_types": fact.get("record_types", {}),
                "first_year": fact.get("first_year"),
                "last_year": fact.get("last_year"),
                "metadata": dict(entity.entity_metadata or {}),
            }
        )

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": items,
        "applied_entity_type": entity_type,
        "filters": {"q": q or "", "sort": sort},
    }


def catalog_detail(
    session: Session,
    entity_id: uuid.UUID,
    *,
    record_limit: int = 20,
    per_type_limit: int = 6,
    co_occurrence_limit: int = 12,
    evidence_limit: int = 12,
    relationship_limit: int = 15,
) -> dict[str, Any] | None:
    """One catalog entity page, in a single request.

    Returns None when the id does not exist so the router can answer 404 rather
    than an empty page that reads like "no records".
    """
    entity = session.get(Entity, entity_id)
    if entity is None:
        return None

    # One EXISTS predicate, reused for every count and list below, so the header
    # "N records" can never disagree with the rows underneath it.
    scope = entity_scope_condition(entity_id)

    documents_by_type = dict(
        session.execute(
            select(Document.document_type, func.count(func.distinct(Document.id)))
            .select_from(Document)
            .join(DocumentEntity, DocumentEntity.document_id == Document.id)
            .where(DocumentEntity.entity_id == entity_id)
            .group_by(Document.document_type)
        ).all()
    )
    documents_total = int(sum(documents_by_type.values()))

    co_occurring = _co_occurrence(session, entity_id, limit=co_occurrence_limit)
    co_by_type = {
        kind: [c for c in co_occurring if c["entity_type"] == kind]
        for kind in ("mineral", "technology", "institution")
    }

    relationship_rows = list(
        session.scalars(
            select(EntityRelationship)
            .where(
                (EntityRelationship.subject_entity_id == entity_id)
                | (EntityRelationship.object_entity_id == entity_id)
            )
            .order_by(EntityRelationship.created_at.desc())
            .limit(relationship_limit)
        )
        .unique()
        .all()
    )
    relationships_total = count_scalar(
        session,
        select(func.count())
        .select_from(EntityRelationship)
        .where(
            (EntityRelationship.subject_entity_id == entity_id)
            | (EntityRelationship.object_entity_id == entity_id)
        ),
    )

    recent_documents = scoped_documents(session, conditions=[scope], limit=record_limit)
    records_by_type: dict[str, list[dict[str, Any]]] = {}
    for document_type in documents_by_type:
        type_documents = scoped_documents(
            session,
            conditions=[scope, Document.document_type == document_type],
            limit=per_type_limit,
        )
        records_by_type[document_type] = [record_card(d) for d in type_documents]

    evidence_rows = session.execute(
        select(DocumentEntity, Document)
        .join(Document, Document.id == DocumentEntity.document_id)
        .where(DocumentEntity.entity_id == entity_id)
        .order_by(Document.publication_date.desc().nullslast())
        .limit(evidence_limit)
    ).all()

    evidence = []
    for link, document in evidence_rows:
        body = document.abstract or document.title or ""
        evidence.append(
            {
                "document_id": str(document.id),
                "title": document.title,
                "publication_date": (
                    document.publication_date.isoformat() if document.publication_date else None
                ),
                "mention_type": link.mention_type,
                "extraction_method": link.extraction_method,
                "confidence": link.confidence,
                "review_status": link.review_status,
                "evidence_text": link.evidence_text,
                "evidence_location": link.evidence_location,
                "excerpt": _excerpt_around(body, link.evidence_text),
                "evidence_url": document.source_url,
            }
        )

    facts = entity_document_facts(session, [entity_id]).get(entity_id, {})
    histogram = scoped_year_histogram(session, conditions=[scope])

    return {
        "id": str(entity.id),
        "entity_type": entity.entity_type,
        "name": entity.canonical_name,
        "normalized_name": entity.normalized_name,
        "aliases": list(entity.aliases or []),
        "metadata": dict(entity.entity_metadata or {}),
        "counts": {
            "documents_total": documents_total,
            "documents_by_type": {k: int(v) for k, v in documents_by_type.items()},
            "technologies": len(co_by_type["technology"]),
            "organisations": len(co_by_type["institution"]),
            "minerals": len(co_by_type["mineral"]),
            "relationships": relationships_total,
        },
        "first_year": facts.get("first_year"),
        "last_year": facts.get("last_year"),
        "activity_by_year": [
            {"year": y, "documents": c} for y, c in sorted(histogram.items())
        ],
        "records": [record_card(d) for d in recent_documents],
        "records_by_type": records_by_type,
        "co_occurring": co_occurring,
        "related_minerals": [
            {"id": c["id"], "name": c["name"], "entity_type": c["entity_type"]}
            for c in co_by_type["mineral"]
        ],
        "related_technologies": [
            {"id": c["id"], "name": c["name"], "entity_type": c["entity_type"]}
            for c in co_by_type["technology"]
        ],
        "related_organisations": [
            {"id": c["id"], "name": c["name"], "entity_type": c["entity_type"]}
            for c in co_by_type["institution"]
        ],
        "evidence": evidence,
        "relationships": [
            {
                "id": str(rel.id),
                "predicate": rel.predicate,
                "relationship_type": rel.relationship_type,
                "status": rel.status,
                "confidence": rel.confidence,
                "subject": {
                    "id": str(rel.subject.id),
                    "name": rel.subject.canonical_name,
                    "entity_type": rel.subject.entity_type,
                },
                "object": {
                    "id": str(rel.object.id),
                    "name": rel.object.canonical_name,
                    "entity_type": rel.object.entity_type,
                },
            }
            for rel in relationship_rows
        ],
        "coverage": _entity_coverage_notes(
            entity_type=entity.entity_type,
            documents_total=documents_total,
            records_with_abstract=count_scalar(
                session,
                select(func.count(func.distinct(Document.id)))
                .select_from(Document)
                .join(DocumentEntity, DocumentEntity.document_id == Document.id)
                .where(DocumentEntity.entity_id == entity_id, Document.abstract.is_not(None)),
            ),
            without_date=scoped_count(
                session, conditions=[scope, Document.publication_date.is_(None)]
            ),
            relationships_total=relationships_total,
            pending_relationships=sum(
                1 for rel in relationship_rows if rel.status == "pending"
            ),
        ),
    }


def _entity_coverage_notes(
    *,
    entity_type: str,
    documents_total: int,
    records_with_abstract: int,
    without_date: int,
    relationships_total: int,
    pending_relationships: int,
) -> list[dict[str, Any]]:
    """Per-entity limitations, emitted only when the condition is present.

    Conditional, not boilerplate: a note about missing abstracts on a page with
    none missing would train the reader to ignore all of them.
    """
    notes: list[dict[str, Any]] = []

    if entity_type == "mineral":
        notes.append(
            {
                "code": "not_a_deposit_claim",
                "message": (
                    "These are research, patent and project records that mention this mineral. "
                    "They are not evidence that the mineral occurs at any location, and no "
                    "deposit or prospectivity claim is made anywhere in this platform."
                ),
                "affected": 0,
            }
        )

    if documents_total == 0:
        notes.append(
            {
                "code": "no_linked_records",
                "message": (
                    "No indexed record mentions this entity yet, so every count here is zero. "
                    "That reflects the current corpus, not the absence of work in this area."
                ),
                "affected": 0,
            }
        )

    missing = documents_total - records_with_abstract
    if missing > 0:
        notes.append(
            {
                "code": "missing_abstract",
                "message": (
                    f"{missing} of {documents_total} linked records have no stored abstract, "
                    "so the evidence shown for them is limited to the title."
                ),
                "affected": missing,
            }
        )

    if without_date:
        notes.append(
            {
                "code": "missing_date",
                "message": (
                    f"{without_date} linked record(s) carry no publication date and are "
                    "excluded from the activity chart."
                ),
                "affected": without_date,
            }
        )

    if relationships_total == 0:
        notes.append(
            {
                "code": "no_verified_relationships",
                "message": (
                    "No reviewed relationships involve this entity. The related minerals, "
                    "technologies and organisations shown here are co-occurrences — records "
                    "that mention both — and are not verified relationships."
                ),
                "affected": 0,
            }
        )
    elif pending_relationships:
        notes.append(
            {
                "code": "pending_relationships",
                "message": (
                    f"{pending_relationships} relationship(s) involving this entity are pending "
                    "review and are not counted as verified facts."
                ),
                "affected": pending_relationships,
            }
        )

    return notes
