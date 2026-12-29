"""Gap & Overlap analysis, computed from indexed records.

Every figure in this module is derived from two tables that already exist:
``document_entities`` (what each indexed record mentions, with a verbatim span)
and ``entities``. Nothing is estimated, sampled or pre-baked.

What the module deliberately cannot say:

* It cannot say a mineral-technology combination is un-researched. It can only
  say the combination is *underrepresented in the indexed corpus*, and it always
  reports the corpus activity next to it so the reader can judge that.
* It cannot say two records are duplicates. It reports a *candidate* pair with
  the exact method and the component scores that produced the number, so a
  reviewer can disagree with the ranking instead of trusting it.

Both restrictions are structural rather than editorial: the analysis considers
the most active entities of each type, so a combination that looks sparse only
because both sides are rare never surfaces as a "gap", and every pair is
reported with the entities it actually shares.
"""

from __future__ import annotations

import re
import uuid
from difflib import SequenceMatcher
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.models import Document, DocumentEntity, Entity
from app.repositories.analytics import record_card

# A combination is "sparse" when at most this many indexed records mention both
# sides. Two is the smallest number that still shows a signal rather than a
# single coincidence.
SPARSE_THRESHOLD = 2

# ... and only when co-occurrence covers at most this fraction of the busier
# side. Without it, two rarely-mentioned entities would look like a gap.
SPARSE_RATIO = 0.25

# How many entities of each type the analysis considers. The resulting ceiling
# on the matrix is 25 x 25 = 625 pairs, measured in two queries.
ENTITY_CANDIDATES = 25

# Candidate record pairs sharing at least this many entities are scored.
MIN_SHARED_ENTITIES = 2

# Weighting of the two measured components of the overlap score. Published in
# ``OVERLAP_METHOD`` so the number is never a black box.
ENTITY_WEIGHT = 0.6
TOKEN_WEIGHT = 0.4

OVERLAP_METHOD = (
    f"entity Jaccard x {ENTITY_WEIGHT} + title token similarity x {TOKEN_WEIGHT} "
    "(difflib.SequenceMatcher on casefolded titles)"
)
GAP_STATEMENT = "Potentially underrepresented in the indexed corpus."

_TOKEN_RE = re.compile(r"[^a-z0-9\s]+")


def _normalize_title(title: str | None) -> str:
    """Casefold and strip punctuation so similarity ignores formatting noise."""
    return _TOKEN_RE.sub(" ", (title or "").casefold()).strip()


def token_similarity(left: str | None, right: str | None) -> float:
    """Title similarity in [0, 1]; 0.0 when either title is unusable."""
    left_norm, right_norm = _normalize_title(left), _normalize_title(right)
    if not left_norm or not right_norm:
        return 0.0
    return round(SequenceMatcher(None, left_norm, right_norm).ratio(), 4)


def _card(document: Document) -> dict[str, Any]:
    """One record, in the canonical list-row shape used by every surface."""
    return record_card(document)


def entity_activity(
    session: Session, *, entity_type: str, limit: int = ENTITY_CANDIDATES
) -> list[dict[str, Any]]:
    """The most-mentioned entities of one type, as measured distinct-record counts.

    Sparse combinations are only interesting between entities that are otherwise
    active, so the analysis is scoped to this list rather than to every entity in
    the gazetteer.
    """
    measured = func.count(func.distinct(DocumentEntity.document_id))
    rows = session.execute(
        select(Entity.id, Entity.canonical_name, measured)
        .select_from(Entity)
        .join(DocumentEntity, DocumentEntity.entity_id == Entity.id)
        .where(Entity.entity_type == entity_type)
        .group_by(Entity.id, Entity.canonical_name)
        .order_by(measured.desc(), Entity.canonical_name.asc())
        .limit(limit)
    ).all()
    return [
        {"id": entity_id, "name": name, "entity_type": entity_type, "records": int(count)}
        for entity_id, name, count in rows
    ]


def co_occurrence_matrix(
    session: Session, *, left_ids: list[uuid.UUID], right_ids: list[uuid.UUID]
) -> dict[tuple[uuid.UUID, uuid.UUID], int]:
    """Distinct records mentioning an entity from each list, keyed (left, right).

    One query for the whole matrix. ``count(DISTINCT document_id)`` means a pair
    mentioned three times in one paper counts once, which is what makes the
    coverage ratio comparable between combinations.
    """
    if not left_ids or not right_ids:
        return {}

    left = aliased(DocumentEntity)
    right = aliased(DocumentEntity)
    measured = func.count(func.distinct(left.document_id))
    rows = session.execute(
        select(left.entity_id, right.entity_id, measured)
        .select_from(left)
        .join(
            right,
            (right.document_id == left.document_id) & (right.entity_id != left.entity_id),
        )
        .where(left.entity_id.in_(left_ids), right.entity_id.in_(right_ids))
        .group_by(left.entity_id, right.entity_id)
    ).all()
    return {(left_id, right_id): int(count) for left_id, right_id, count in rows}


def _coverage_ratio(count: int, mineral_records: int, technology_records: int) -> float:
    """How much of the busier side the combination actually covers."""
    busier = max(mineral_records, technology_records)
    if busier <= 0:
        return 0.0
    return round(min(1.0, count / busier), 4)


def sparse_combinations(
    session: Session,
    *,
    sparse_threshold: int = SPARSE_THRESHOLD,
    limit: int = 20,
    mineral_entity_id: uuid.UUID | None = None,
    technology_entity_id: uuid.UUID | None = None,
    minerals: list[dict[str, Any]] | None = None,
    technologies: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Mineral-technology combinations that are thin in the indexed corpus.

    ``minerals`` / ``technologies`` may be supplied by the caller so a page that
    also draws a heatmap measures the activity lists exactly once.
    """
    minerals = minerals if minerals is not None else entity_activity(session, entity_type="mineral")
    technologies = (
        technologies
        if technologies is not None
        else entity_activity(session, entity_type="technology")
    )
    if mineral_entity_id is not None:
        minerals = [m for m in minerals if m["id"] == mineral_entity_id]
    if technology_entity_id is not None:
        technologies = [t for t in technologies if t["id"] == technology_entity_id]
    if not minerals or not technologies:
        return []

    matrix = co_occurrence_matrix(
        session,
        left_ids=[m["id"] for m in minerals],
        right_ids=[t["id"] for t in technologies],
    )
    busiest = max([m["records"] for m in minerals] + [t["records"] for t in technologies] + [1])

    candidates: list[dict[str, Any]] = []
    for mineral in minerals:
        for technology in technologies:
            count = matrix.get((mineral["id"], technology["id"]), 0)
            if count > sparse_threshold:
                continue
            ratio = _coverage_ratio(count, mineral["records"], technology["records"])
            if ratio > SPARSE_RATIO:
                continue
            # Ranking aid, not a prediction: a combination scores high when both
            # sides are individually active yet rarely appear together.
            substance = max(mineral["records"], technology["records"]) / busiest
            score = round(100 * (1.0 - ratio) * min(1.0, substance))
            candidates.append(
                {
                    "id": f"{mineral['id']}:{technology['id']}",
                    "mineral_id": str(mineral["id"]),
                    "mineral_name": mineral["name"],
                    "technology_id": str(technology["id"]),
                    "technology_name": technology["name"],
                    "record_count": count,
                    "mineral_record_count": mineral["records"],
                    "technology_record_count": technology["records"],
                    "sources": [],
                    "record_types": {},
                    "coverage_ratio": ratio,
                    "opportunity_score": score,
                    "rationale": (
                        f"{count} indexed record(s) mention both {mineral['name']} and "
                        f"{technology['name']}, against {mineral['records']} record(s) for "
                        f"{mineral['name']} and {technology['records']} for "
                        f"{technology['name']} individually - coverage "
                        f"{ratio:.0%} of the busier side."
                    ),
                    "statement": GAP_STATEMENT,
                    "review_status": "unreviewed",
                    "records": [],
                }
            )

    candidates.sort(
        key=lambda item: (
            -item["opportunity_score"],
            item["record_count"],
            item["mineral_name"] or "",
        )
    )
    return candidates[:limit]


def overlap_pairs(
    session: Session,
    *,
    min_score: float = 0.5,
    limit: int = 20,
    offset: int = 0,
    min_shared_entities: int = MIN_SHARED_ENTITIES,
    document_type: str | None = None,
) -> dict[str, Any]:
    """Candidate overlapping record pairs, scored and fully explained.

    Candidates come from SQL (records sharing at least ``min_shared_entities``
    entities); scoring happens in Python over that bounded set, because
    ``SequenceMatcher`` cannot run inside the database.
    """
    left = aliased(DocumentEntity)
    right = aliased(DocumentEntity)
    shared = func.count(func.distinct(left.entity_id))

    conditions = []
    if document_type:
        conditions.append(Document.document_type == document_type)

    stmt = (
        select(left.document_id, right.document_id, shared)
        .select_from(left)
        .join(
            right,
            (right.document_id == left.document_id) & (right.entity_id != left.entity_id),
        )
    )
    if conditions:
        stmt = stmt.join(Document, Document.id == left.document_id).where(*conditions)
    stmt = (
        stmt.group_by(left.document_id, right.document_id)
        .having(shared >= min_shared_entities)
        .order_by(shared.desc(), left.document_id, right.document_id)
        .limit(400)
    )

    # Collapse the (a, b) / (b, a) duplicate produced by the self-join.
    unique_pairs: dict[tuple[uuid.UUID, uuid.UUID], int] = {}
    for first, second, count in session.execute(stmt).all():
        key = (first, second) if str(first) < str(second) else (second, first)
        unique_pairs[key] = max(unique_pairs.get(key, 0), int(count))

    if not unique_pairs:
        return {"items": [], "total": 0, "candidates": 0}

    document_ids = {doc_id for pair in unique_pairs for doc_id in pair}
    documents = {
        document.id: document
        for document in session.scalars(
            select(Document).where(Document.id.in_(list(document_ids)))
        ).unique()
    }
    memberships: dict[uuid.UUID, set[uuid.UUID]] = {}
    for document_id, entity_id in session.execute(
        select(DocumentEntity.document_id, DocumentEntity.entity_id).where(
            DocumentEntity.document_id.in_(list(document_ids))
        )
    ).all():
        memberships.setdefault(document_id, set()).add(entity_id)

    entity_names = {
        entity_id: name
        for entity_id, name in session.execute(
            select(Entity.id, Entity.canonical_name).where(
                Entity.id.in_({e for ids in memberships.values() for e in ids})
            )
        ).all()
    }

    scored: list[dict[str, Any]] = []
    for (first_id, second_id), shared_count in unique_pairs.items():
        first, second = documents.get(first_id), documents.get(second_id)
        if first is None or second is None:
            continue
        left_entities = memberships.get(first_id, set())
        right_entities = memberships.get(second_id, set())
        union = left_entities | right_entities
        jaccard = round(len(left_entities & right_entities) / len(union), 4) if union else 0.0
        similarity = token_similarity(first.title, second.title)
        score = round(ENTITY_WEIGHT * jaccard + TOKEN_WEIGHT * similarity, 4)
        if score < min_score:
            continue

        shared_names = sorted(
            name
            for name in (entity_names.get(entity_id) for entity_id in left_entities & right_entities)
            if name
        )
        features = [
            {
                "kind": "term",
                "value": name,
                "detail": "Mentioned in both indexed records",
            }
            for name in shared_names[:8]
        ]
        if first.document_type == second.document_type:
            features.append(
                {
                    "kind": "document_type",
                    "value": first.document_type,
                    "detail": "Both records are of this type",
                }
            )

        scored.append(
            {
                "id": f"{min(first_id, second_id)}~{max(first_id, second_id)}",
                "record_a": _card(first),
                "record_b": _card(second),
                "shared_features": features,
                "method": OVERLAP_METHOD,
                "score": score,
                "token_similarity": similarity,
                "entity_overlap": shared_count,
                "evidence_excerpt": (
                    f"Both records mention: {', '.join(shared_names[:6])}."
                    if shared_names
                    else None
                ),
                "label": "candidate similarity",
                "review_status": "unreviewed",
                "cross_source": first.source_id != second.source_id,
            }
        )

    scored.sort(key=lambda item: (-item["score"], item["id"]))
    return {
        "items": scored[offset : offset + limit],
        "total": len(scored),
        "candidates": len(unique_pairs),
    }


def heatmap(
    session: Session,
    *,
    max_rows: int = 8,
    max_columns: int = 8,
    sparse_threshold: int = SPARSE_THRESHOLD,
) -> dict[str, Any]:
    """Technology x mineral activity matrix over the most active entities.

    Every cell is a measured record count, and every cell carries the totals of
    its row and column so a low cell is read against how active each side is.
    """
    minerals = entity_activity(session, entity_type="mineral", limit=max_columns)
    technologies = entity_activity(session, entity_type="technology", limit=max_rows)
    matrix = co_occurrence_matrix(
        session,
        left_ids=[m["id"] for m in minerals],
        right_ids=[t["id"] for t in technologies],
    )
    cells = [
        {
            "row": technology["name"],
            "column": mineral["name"],
            "value": matrix.get((mineral["id"], technology["id"]), 0),
            "row_total": technology["records"],
            "column_total": mineral["records"],
            "sparse": matrix.get((mineral["id"], technology["id"]), 0) <= sparse_threshold,
        }
        for technology in technologies
        for mineral in minerals
    ]
    max_value = max((cell["value"] for cell in cells), default=0)
    return {
        "row_label": "Technology area",
        "column_label": "Mineral",
        "rows": [technology["name"] for technology in technologies],
        "columns": [mineral["name"] for mineral in minerals],
        "cells": cells,
        "max_value": max_value,
        "scale": [
            {"label": "No indexed record mentions both", "detail": "0"},
            {
                "label": f"Sparse (1-{sparse_threshold} records)",
                "detail": f"1-{sparse_threshold}",
            },
            {
                "label": f"Covered ({sparse_threshold + 1}+ records)",
                "detail": f"{sparse_threshold + 1}-{max_value}",
            },
        ],
    }


def _coverage_notes(
    *, documents_total: int, entities_considered: int, sparse: int
) -> list[dict[str, Any]]:
    """Limitations stated next to the numbers they qualify."""
    notes = [
        {
            "code": "corpus_scope",
            "message": (
                "Gap and overlap figures describe the records indexed by this platform. "
                "A sparse combination means the indexed corpus is thin on it, not that no "
                "research or filing exists."
            ),
            "affected": documents_total,
        },
        {
            "code": "entity_extraction",
            "message": (
                "Combinations are built from extracted entity mentions, so a record whose "
                "text never names a mineral or technology cannot contribute to it."
            ),
            "affected": entities_considered,
        },
    ]
    if sparse == 0:
        notes.append(
            {
                "code": "no_sparse_combinations",
                "message": (
                    "No combination in the considered set falls below the sparsity "
                    "thresholds, so there is nothing to flag."
                ),
                "affected": 0,
            }
        )
    if entities_considered == 0:
        notes.append(
            {
                "code": "no_linked_entities",
                "message": (
                    "No mineral or technology entity is linked to a record yet, so no "
                    "combination can be measured. Run entity extraction over ingested records."
                ),
                "affected": 0,
            }
        )
    return notes


def _heatmap_from_activity(
    minerals: list[dict[str, Any]],
    technologies: list[dict[str, Any]],
    matrix: dict[tuple[uuid.UUID, uuid.UUID], int],
    *,
    sparse_threshold: int,
) -> dict[str, Any]:
    """Build the matrix payload from activity lists already in memory."""
    cells = [
        {
            "row": technology["name"],
            "column": mineral["name"],
            "value": matrix.get((mineral["id"], technology["id"]), 0),
            "row_total": technology["records"],
            "column_total": mineral["records"],
            "sparse": matrix.get((mineral["id"], technology["id"]), 0) <= sparse_threshold,
        }
        for technology in technologies
        for mineral in minerals
    ]
    max_value = max((cell["value"] for cell in cells), default=0)
    return {
        "row_label": "Technology area",
        "column_label": "Mineral",
        "rows": [technology["name"] for technology in technologies],
        "columns": [mineral["name"] for mineral in minerals],
        "cells": cells,
        "max_value": max_value,
        "scale": [
            {"label": "No indexed record mentions both", "detail": "0"},
            {
                "label": f"Sparse (1-{sparse_threshold} records)",
                "detail": f"1-{sparse_threshold}",
            },
            {
                "label": f"Covered ({sparse_threshold + 1}+ records)",
                "detail": f"{sparse_threshold + 1}-{max_value}",
            },
        ],
    }





def gap_overview(
    session: Session,
    *,
    top: int = 8,
    sparse_threshold: int = SPARSE_THRESHOLD,
    min_score: float = 0.5,
) -> dict[str, Any]:
    """Gap & Overlap page payload: matrix, ranked gaps, ranked overlaps, insights.

    Activity lists are measured once here and reused by the heatmap and the
    sparse scan, so the two surfaces cannot disagree about which entities were
    compared or how active they are.
    """
    from datetime import datetime, timezone

    from app.repositories.analytics import count_scalar

    minerals = entity_activity(session, entity_type="mineral", limit=ENTITY_CANDIDATES)
    technologies = entity_activity(session, entity_type="technology", limit=ENTITY_CANDIDATES)
    documents_total = count_scalar(session, select(func.count()).select_from(Document))

    matrix = co_occurrence_matrix(
        session,
        left_ids=[m["id"] for m in minerals],
        right_ids=[t["id"] for t in technologies],
    )

    gaps = sparse_combinations(
        session,
        sparse_threshold=sparse_threshold,
        limit=top,
        minerals=minerals,
        technologies=technologies,
    )
    overlaps = overlap_pairs(session, min_score=min_score, limit=top)
    considered = len(minerals) + len(technologies)
    heatmap_payload = _heatmap_from_activity(
        minerals[:8], technologies[:8], matrix, sparse_threshold=sparse_threshold
    )
    sparse_cells = sum(1 for cell in heatmap_payload["cells"] if cell["sparse"])

    kpis = [
        {
            "key": "sparse_combinations",
            "label": "Sparse combinations",
            "value": len(gaps),
            "sublabel": f"of {len(minerals) * len(technologies)} measured pairs",
            "href": "/gaps",
            "available": bool(minerals and technologies),
        },
        {
            "key": "candidate_overlaps",
            "label": "Candidate overlaps",
            "value": overlaps["total"],
            "sublabel": f"scoring at or above {min_score:.2f}",
            "href": "/gaps?tab=overlaps",
            "available": True,
        },
        {
            "key": "entities_compared",
            "label": "Entities compared",
            "value": considered,
            "sublabel": f"{len(minerals)} minerals, {len(technologies)} technologies",
            "href": "/minerals",
            "available": considered > 0,
        },
        {
            "key": "sparse_cells",
            "label": "Sparse matrix cells",
            "value": sparse_cells,
            "sublabel": f"threshold: at most {sparse_threshold} records",
            "href": "/gaps",
            "available": bool(heatmap_payload["cells"]),
        },
    ]


    insights: list[dict[str, Any]] = []
    if gaps:
        worst = gaps[0]
        insights.append(
            {
                "key": "thinnest_combination",
                "title": (
                    f"Thinnest combination: {worst['mineral_name']} x {worst['technology_name']}"
                ),
                "detail": worst["rationale"],
                "basis": (
                    f"{worst['record_count']} co-occurring record(s) against "
                    f"{worst['mineral_record_count']} and "
                    f"{worst['technology_record_count']} single-entity records."
                ),
            }
        )
    if overlaps["items"]:
        best = overlaps["items"][0]
        insights.append(
            {
                "key": "strongest_overlap",
                "title": "Highest-scoring candidate overlap",
                "detail": (
                    f"{best['record_a']['title']} / {best['record_b']['title']} scored "
                    f"{best['score']:.2f} with {best['entity_overlap']} shared entities."
                ),
                "basis": best["method"],
            }
        )
    if minerals:
        busiest = minerals[0]
        insights.append(
            {
                "key": "busiest_mineral",
                "title": f"Most-mentioned mineral: {busiest['name']}",
                "detail": (
                    f"{busiest['records']} indexed record(s) mention {busiest['name']}; it "
                    "anchors the matrix column most combinations are measured against."
                ),
                "basis": "count(DISTINCT document_id) in document_entities",
            }
        )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "kpis": kpis,
        "heatmap": heatmap_payload,
        "top_gaps": gaps,
        "top_overlaps": overlaps["items"],
        "insights": insights,
        "overlap_methods": [OVERLAP_METHOD],
        "sparse_threshold": sparse_threshold,
        "total_records": documents_total,
        "entities_considered": considered,
        "coverage": _coverage_notes(
            documents_total=documents_total,
            entities_considered=considered,
            sparse=len(gaps),
        ),
        "notes": [
            "Every figure here is computed on request from indexed records; nothing is cached.",
            "A candidate overlap is a similarity signal for review, not evidence of duplication.",
            "An opportunity score ranks combinations for attention; it is not a prediction of "
            "commercial or research value.",
        ],
    }

