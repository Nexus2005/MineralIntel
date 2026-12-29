"""Aggregate read queries shared by every analysis surface.

Design notes that matter for correctness:

* Everything is computed from ``documents``, ``document_entities`` and
  ``entity_relationships``. No aggregate is hard-coded, sampled or cached, so a
  number on screen can always be reproduced with one SQL query.
* Counts use ``count(DISTINCT document_id)``. A paper that mentions lithium six
  times is one record, not six — the naive count inflates every ranking.
* Per-entity aggregates are fetched for a whole page of entities in one grouped
  query and folded in Python, rather than one query per row (N+1).
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from typing import Any

from sqlalchemy import Integer, asc, cast, desc, func, literal_column, select, true
from sqlalchemy.orm import Session

from app.models import (
    Document,
    DocumentEntity,
    Entity,
    EntityRelationship,
    IngestionJob,
    Source,
)

# Presentation labels live with the data vocabulary so every surface spells a
# document type the same way. The keys are the DB CHECK values.
DOCUMENT_TYPE_LABELS: dict[str, str] = {
    "patent": "Patents",
    "paper": "Research Papers",
    "report": "Reports",
    "project": "R&D Projects",
    "geological": "Geological Records",
    "dataset": "Datasets",
}

ENTITY_TYPE_LABELS: dict[str, str] = {
    "mineral": "Minerals",
    "technology": "Technologies",
    "institution": "Organisations",
    "project": "Projects",
    "location": "Locations",
    "geological_record": "Geological Records",
}

# Order used whenever record types are listed, so tables never reshuffle.
DOCUMENT_TYPE_ORDER = ("patent", "paper", "project", "report", "geological", "dataset")


def document_type_label(document_type: str) -> str:
    return DOCUMENT_TYPE_LABELS.get(document_type, document_type.replace("_", " ").title())


def entity_type_label(entity_type: str) -> str:
    return ENTITY_TYPE_LABELS.get(entity_type, entity_type.replace("_", " ").title())


def year_of(document: Document) -> int | None:
    return document.publication_date.year if document.publication_date else None


def _year_expr():
    """Publication year as an integer, NULL when the record has no date."""
    return cast(func.extract("year", Document.publication_date), Integer)


def uuid_or_none(value: Any) -> uuid.UUID | None:
    """Accept a UUID or its string form; return None for anything unparseable.

    Query parameters arrive as strings, and a malformed id must produce an empty
    filter rather than a 500 from ``uuid.UUID()``.
    """
    if value is None or value == "":
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        return None


def record_card(document: Document) -> dict[str, Any]:
    """The one canonical serialisation of a record list row.

    Kept here so search, catalog pages, gap analysis and research sessions
    cannot drift into three slightly different shapes.
    """
    return {
        "id": str(document.id),
        "document_type": document.document_type,
        "title": document.title,
        "abstract": document.abstract,
        "publication_date": (
            document.publication_date.isoformat() if document.publication_date else None
        ),
        "source_url": document.source_url,
        "doi": document.doi,
        "patent_number": document.patent_number,
        "processing_status": document.processing_status,
        "source": {
            "id": str(document.source.id),
            "name": document.source.name,
            "source_type": document.source.source_type,
        },
    }


def job_card(job: IngestionJob) -> dict[str, Any]:
    return {
        "id": str(job.id),
        "source_name": job.source.name if job.source else None,
        "status": job.status,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        "records_fetched": job.records_fetched or 0,
        "records_created": job.records_created or 0,
        "records_updated": job.records_updated or 0,
        "records_unchanged": job.records_unchanged or 0,
        "records_failed": job.records_failed or 0,
        "created_at": job.created_at.isoformat() if job.created_at else None,
    }


def document_excerpt(document: Document, *, width: int = 280) -> str:
    """A short, verbatim slice of the stored text — never a paraphrase."""
    body = " ".join((document.abstract or "").split())
    if not body:
        return ""
    return body if len(body) <= width else body[:width].rstrip() + "…"


def count_scalar(session: Session, statement) -> int:
    return int(session.scalar(statement) or 0)


def entity_mention_totals(session: Session, entity_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """Link count per entity for the given ids, in one query."""
    if not entity_ids:
        return {}
    rows = session.execute(
        select(DocumentEntity.entity_id, func.count())
        .where(DocumentEntity.entity_id.in_(entity_ids))
        .group_by(DocumentEntity.entity_id)
    ).all()
    return {row[0]: int(row[1]) for row in rows}


def entity_document_facts(
    session: Session, entity_ids: list[uuid.UUID]
) -> dict[uuid.UUID, dict[str, Any]]:
    """Distinct-record count, record-type split and year span per entity.

    One grouped query for a whole page. ``count(DISTINCT ...)`` is essential:
    ``document_entities`` holds one row per mention location, so a plain count
    would report the same paper several times.
    """
    if not entity_ids:
        return {}

    rows = session.execute(
        select(
            DocumentEntity.entity_id,
            Document.document_type,
            func.count(func.distinct(Document.id)),
            func.min(_year_expr()),
            func.max(_year_expr()),
        )
        .join(Document, Document.id == DocumentEntity.document_id)
        .where(DocumentEntity.entity_id.in_(entity_ids))
        .group_by(DocumentEntity.entity_id, Document.document_type)
    ).all()

    facts: dict[uuid.UUID, dict[str, Any]] = defaultdict(
        lambda: {"record_count": 0, "record_types": {}, "first_year": None, "last_year": None}
    )
    for entity_id, document_type, count, first_year, last_year in rows:
        entry = facts[entity_id]
        entry["record_count"] += int(count)
        entry["record_types"][document_type] = int(count)
        if first_year is not None and (
            entry["first_year"] is None or int(first_year) < entry["first_year"]
        ):
            entry["first_year"] = int(first_year)
        if last_year is not None and (
            entry["last_year"] is None or int(last_year) > entry["last_year"]
        ):
            entry["last_year"] = int(last_year)
    return dict(facts)


def entity_scope_condition(entity_id: uuid.UUID):
    """EXISTS predicate: a document is in scope when it mentions this entity.

    EXISTS rather than a join, because a document mentioning the same entity in
    both title and abstract has two link rows and a join would return it twice.
    """
    return (
        select(DocumentEntity.id)
        .where(
            DocumentEntity.document_id == Document.id,
            DocumentEntity.entity_id == entity_id,
        )
        .exists()
    )


def document_scope_conditions(
    *,
    mineral_id: uuid.UUID | None = None,
    technology_id: uuid.UUID | None = None,
    organisation_id: uuid.UUID | None = None,
    document_type: str | None = None,
    source: str | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
) -> list[Any]:
    """The single definition of "records in scope" for every analysis endpoint.

    Filters are entity-anchored (through extracted links) or column-anchored
    (type, source, date). Year bounds exclude undated records rather than
    silently including them, and every caller reports the excluded count.
    """
    conditions: list[Any] = []
    for entity_id in (mineral_id, technology_id, organisation_id):
        if entity_id is not None:
            conditions.append(entity_scope_condition(entity_id))
    if document_type:
        conditions.append(Document.document_type == document_type)
    if source:
        conditions.append(Source.name == source)
    if year_from is not None:
        conditions.append(Document.publication_date >= func.make_date(year_from, 1, 1))
    if year_to is not None:
        conditions.append(Document.publication_date <= func.make_date(year_to, 12, 31))
    return conditions


def _scoped_select(conditions: list[Any]):
    """Base SELECT over documents honouring the scope conditions.

    ``Source`` is joined explicitly because ``document_scope_conditions`` may
    reference ``Source.name``; the ``Document.source`` relationship is already
    lazy="joined", so this does not add a round trip.
    """
    stmt = select(Document).join(Source, Document.source_id == Source.id)
    if conditions:
        stmt = stmt.where(*conditions)
    return stmt


def _scoped_count_select(conditions: list[Any]):
    stmt = (
        select(func.count())
        .select_from(Document)
        .join(Source, Document.source_id == Source.id)
    )
    if conditions:
        stmt = stmt.where(*conditions)
    return stmt


def scoped_documents(
    session: Session, *, conditions: list[Any], limit: int | None = None, offset: int = 0
) -> list[Document]:
    stmt = _scoped_select(conditions).order_by(
        Document.publication_date.desc().nullslast(), Document.title.asc()
    )
    if offset:
        stmt = stmt.offset(offset)
    if limit is not None:
        stmt = stmt.limit(limit)
    return list(session.scalars(stmt).unique().all())


def scoped_all_documents(session: Session, *, conditions: list[Any]) -> list[Document]:
    """Every scoped record. Callers must have bounded the scope first."""
    return list(session.scalars(_scoped_select(conditions)).unique().all())


def scoped_count(session: Session, *, conditions: list[Any]) -> int:
    return count_scalar(session, _scoped_count_select(conditions))


def scoped_year_histogram(session: Session, *, conditions: list[Any]) -> dict[int, int]:
    stmt = (
        select(_year_expr(), func.count())
        .select_from(Document)
        .join(Source, Document.source_id == Source.id)
        .where(_year_expr().is_not(None))
    )
    if conditions:
        stmt = stmt.where(*conditions)
    stmt = stmt.group_by(_year_expr()).order_by(_year_expr())
    return {int(year): int(count) for year, count in session.execute(stmt).all()}


def scoped_missing_year(session: Session, *, conditions: list[Any]) -> int:
    return scoped_count(session, conditions=[*conditions, Document.publication_date.is_(None)])


def top_entities(session: Session, *, entity_type: str, limit: int = 8) -> list[dict[str, Any]]:
    """Most-mentioned entities of one type, by distinct record count."""
    measured = func.count(func.distinct(DocumentEntity.document_id))
    rows = session.execute(
        select(Entity.id, Entity.canonical_name, measured)
        .join(DocumentEntity, DocumentEntity.entity_id == Entity.id)
        .where(Entity.entity_type == entity_type)
        .group_by(Entity.id, Entity.canonical_name)
        .order_by(measured.desc(), Entity.canonical_name.asc())
        .limit(limit)
    ).all()
    return [
        {"key": str(entity_id), "label": name, "count": int(count)}
        for entity_id, name, count in rows
    ]


def entity_stub(entity: Entity) -> dict[str, Any]:
    return {
        "id": str(entity.id),
        "name": entity.canonical_name,
        "entity_type": entity.entity_type,
    }



# --------------------------------------------------------------------------- #
# Coverage — what the platform has actually indexed, with its gaps stated.
# --------------------------------------------------------------------------- #


def coverage_report(session: Session) -> dict[str, Any]:
    """Per-source and corpus-wide coverage.

    Every limitation is emitted as a machine-readable note with an affected
    count, so the frontend renders the same sentence the data implies instead of
    a hand-written claim that can drift.
    """
    by_source = session.execute(
        select(
            Document.source_id,
            Document.document_type,
            func.count(),
            func.count(Document.abstract),
            func.count(Document.source_url),
            func.min(_year_expr()),
            func.max(_year_expr()),
        ).group_by(Document.source_id, Document.document_type)
    ).all()

    per_source: dict[uuid.UUID, dict[str, Any]] = defaultdict(
        lambda: {
            "document_count": 0,
            "documents_by_type": {},
            "with_abstract": 0,
            "with_source_url": 0,
            "first_year": None,
            "last_year": None,
        }
    )
    for source_id, document_type, total, with_abstract, with_url, first, last in by_source:
        entry = per_source[source_id]
        entry["document_count"] += int(total)
        entry["documents_by_type"][document_type] = int(total)
        entry["with_abstract"] += int(with_abstract or 0)
        entry["with_source_url"] += int(with_url or 0)
        if first is not None and (entry["first_year"] is None or int(first) < entry["first_year"]):
            entry["first_year"] = int(first)
        if last is not None and (entry["last_year"] is None or int(last) > entry["last_year"]):
            entry["last_year"] = int(last)

    sources: list[dict[str, Any]] = []
    for source in session.scalars(select(Source).order_by(Source.name)).all():
        facts = per_source.get(
            source.id,
            {
                "document_count": 0,
                "documents_by_type": {},
                "with_abstract": 0,
                "with_source_url": 0,
                "first_year": None,
                "last_year": None,
            },
        )
        last_job = session.scalar(
            select(IngestionJob)
            .where(IngestionJob.source_id == source.id)
            .order_by(IngestionJob.created_at.desc())
            .limit(1)
        )
        sources.append(
            {
                "id": str(source.id),
                "name": source.name,
                "source_type": source.source_type,
                "base_url": source.base_url,
                "is_active": source.is_active,
                "last_ingested_at": (
                    source.last_ingested_at.isoformat() if source.last_ingested_at else None
                ),
                **facts,
                "last_job_status": last_job.status if last_job else None,
                "last_job_at": last_job.created_at.isoformat() if last_job else None,
                "last_job_failure_count": int(last_job.records_failed or 0) if last_job else 0,
            }
        )

    documents_total = count_scalar(
        session, select(func.count()).select_from(Document)
    )
    with_abstract = count_scalar(
        session, select(func.count()).select_from(Document).where(Document.abstract.is_not(None))
    )
    with_url = count_scalar(
        session,
        select(func.count()).select_from(Document).where(Document.source_url.is_not(None)),
    )
    without_date = count_scalar(
        session,
        select(func.count())
        .select_from(Document)
        .where(Document.publication_date.is_(None)),
    )
    links_total = count_scalar(
        session, select(func.count()).select_from(DocumentEntity)
    )
    links_with_evidence = count_scalar(
        session,
        select(func.count())
        .select_from(DocumentEntity)
        .where(DocumentEntity.evidence_text.is_not(None)),
    )

    entities_by_type = dict(
        session.execute(
            select(Entity.entity_type, func.count()).group_by(Entity.entity_type)
        ).all()
    )
    relationships_by_status = dict(
        session.execute(
            select(EntityRelationship.status, func.count()).group_by(
                EntityRelationship.status
            )
        ).all()
    )
    distinct_years = count_scalar(
        session,
        select(func.count(func.distinct(_year_expr()))).select_from(Document).where(
            _year_expr().is_not(None)
        ),
    )

    notes = _coverage_notes(
        documents_total=documents_total,
        with_abstract=with_abstract,
        without_date=without_date,
        links_total=links_total,
        links_with_evidence=links_with_evidence,
        relationships_by_status=relationships_by_status,
    )

    return {
        "sources": sources,
        "documents_total": documents_total,
        "documents_with_abstract": with_abstract,
        "documents_without_abstract": max(0, documents_total - with_abstract),
        "documents_with_source_url": with_url,
        "documents_without_date": without_date,
        "entities_total": int(sum(entities_by_type.values())),
        "entities_by_type": {k: int(v) for k, v in entities_by_type.items()},
        "links_with_evidence": links_with_evidence,
        "links_total": links_total,
        "relationships_by_status": {k: int(v) for k, v in relationships_by_status.items()},
        "distinct_years": distinct_years,
        "notes": notes,
    }


def _coverage_notes(
    *,
    documents_total: int,
    with_abstract: int,
    without_date: int,
    links_total: int,
    links_with_evidence: int,
    relationships_by_status: dict[Any, int],
) -> list[dict[str, Any]]:
    """Limitations derived from measured counts, not from a hand-written list.

    A note is only emitted when the condition it describes is actually present,
    so an empty corpus produces "no records indexed" rather than a wall of
    boilerplate.
    """
    notes: list[dict[str, Any]] = []

    if documents_total == 0:
        notes.append(
            {
                "code": "no_records",
                "message": (
                    "No records are indexed yet, so every count on this page is zero. "
                    "Run an ingestion from Data sources to populate the corpus."
                ),
                "affected": 0,
            }
        )
        return notes

    missing_abstract = max(0, documents_total - with_abstract)
    if missing_abstract:
        notes.append(
            {
                "code": "missing_abstract",
                "message": (
                    f"{missing_abstract} of {documents_total} indexed records have no stored "
                    "abstract (common for closed-access and patent records), so they can be "
                    "found by title but not surfaced by abstract text."
                ),
                "affected": missing_abstract,
            }
        )

    if without_date:
        notes.append(
            {
                "code": "missing_date",
                "message": (
                    f"{without_date} of {documents_total} records carry no publication or "
                    "filing date. They are excluded from every year-based chart."
                ),
                "affected": without_date,
            }
        )

    if links_total and links_with_evidence < links_total:
        notes.append(
            {
                "code": "links_without_span",
                "message": (
                    f"{links_total - links_with_evidence} of {links_total} record-to-entity "
                    "links carry no verbatim span and are therefore treated as unverified."
                ),
                "affected": links_total - links_with_evidence,
            }
        )

    pending = int(relationships_by_status.get("pending", 0))
    if pending:
        notes.append(
            {
                "code": "pending_relationships",
                "message": (
                    f"{pending} graph relationship(s) are awaiting human review. Until they "
                    "are verified they are not counted as facts anywhere in the platform."
                ),
                "affected": pending,
            }
        )

    notes.append(
        {
            "code": "corpus_scope",
            "message": (
                "Every figure describes the records this platform has indexed. It is not a "
                "census of Indian critical-mineral R&D, and a gap here means the combination "
                "is sparse in this corpus — not that no research exists."
            ),
            "affected": documents_total,
        }
    )
    return notes


# --------------------------------------------------------------------------- #
# Dashboard
# --------------------------------------------------------------------------- #


def platform_overview(
    session: Session, *, recent_records: int = 8, recent_jobs: int = 5, top: int = 8
) -> dict[str, Any]:
    """Everything the Dashboard needs, in one round trip.

    KPIs are assembled here rather than in the router so that the number and the
    link that explains it are produced together — a KPI whose "view records"
    link disagrees with its own count is worse than no KPI.
    """
    from datetime import UTC, datetime

    by_type = dict(
        session.execute(
            select(Document.document_type, func.count()).group_by(Document.document_type)
        ).all()
    )
    by_year = scoped_year_histogram(session, conditions=[])
    missing_year = scoped_missing_year(session, conditions=[])
    documents_total = count_scalar(session, select(func.count()).select_from(Document))

    entities_by_type = dict(
        session.execute(
            select(Entity.entity_type, func.count()).group_by(Entity.entity_type)
        ).all()
    )
    relationships_by_status = dict(
        session.execute(
            select(EntityRelationship.status, func.count()).group_by(
                EntityRelationship.status
            )
        ).all()
    )

    needs_review_links = count_scalar(
        session,
        select(func.count())
        .select_from(DocumentEntity)
        .where(DocumentEntity.review_status == "needs_review"),
    )
    pending_processing = count_scalar(
        session,
        select(func.count())
        .select_from(Document)
        .where(Document.processing_status == "pending"),
    )
    sources_active = count_scalar(
        session, select(func.count()).select_from(Source).where(Source.is_active)
    )
    sources_total = count_scalar(session, select(func.count()).select_from(Source))
    entities_total = int(sum(entities_by_type.values()))

    def type_count(document_type: str) -> int:
        return int(by_type.get(document_type, 0))

    kpis = [
        {
            "key": "records",
            "label": "Indexed records",
            "value": documents_total,
            "sublabel": "across all connected sources",
            "href": "/search",
            "available": True,
        },
        {
            "key": "patents",
            "label": "Patents",
            "value": type_count("patent"),
            "sublabel": "patent records in the corpus",
            "href": "/patents",
            "available": True,
        },
        {
            "key": "papers",
            "label": "Research papers",
            "value": type_count("paper"),
            "sublabel": "publication records in the corpus",
            "href": "/papers",
            "available": True,
        },
        {
            "key": "projects",
            "label": "R&D projects",
            "value": type_count("project"),
            "sublabel": "project records in the corpus",
            "href": "/projects",
            "available": True,
        },
        {
            "key": "minerals",
            "label": "Minerals",
            "value": int(entities_by_type.get("mineral", 0)),
            "sublabel": "mineral entities linked to records",
            "href": "/minerals",
            "available": True,
        },
        {
            "key": "technologies",
            "label": "Technologies",
            "value": int(entities_by_type.get("technology", 0)),
            "sublabel": "technology entities linked to records",
            "href": "/technologies",
            "available": True,
        },
        {
            "key": "organisations",
            "label": "Organisations",
            "value": int(entities_by_type.get("institution", 0)),
            "sublabel": "institutions named in the corpus",
            "href": "/organisations",
            "available": True,
        },
        {
            "key": "sources",
            "label": "Connected sources",
            "value": sources_active,
            "sublabel": f"{sources_total} configured in total",
            "href": "/sources",
            "available": True,
        },
        {
            "key": "pending_reviews",
            "label": "Relationships pending review",
            "value": int(relationships_by_status.get("pending", 0)),
            "sublabel": "unverified — never counted as facts",
            "href": "/graph",
            "available": True,
        },
        {
            "key": "entities",
            "label": "Extracted entities",
            "value": entities_total,
            "sublabel": "minerals, technologies and institutions",
            "href": "/entities",
            "available": True,
        },
    ]

    ordered_types = [t for t in DOCUMENT_TYPE_ORDER if t in by_type] + sorted(
        t for t in by_type if t not in DOCUMENT_TYPE_ORDER
    )

    source_rows: list[dict[str, Any]] = []
    source_counts = session.execute(
        select(Source.name, Source.source_type, func.count(Document.id))
        .join(Document, Document.source_id == Source.id, isouter=True)
        .group_by(Source.name, Source.source_type)
        .order_by(func.count(Document.id).desc(), Source.name.asc())
    ).all()
    for name, source_type, document_count in source_counts:
        last_job = session.scalar(
            select(IngestionJob)
            .join(Source, IngestionJob.source_id == Source.id)
            .where(Source.name == name)
            .order_by(IngestionJob.created_at.desc())
            .limit(1)
        )
        source_rows.append(
            {
                "name": name,
                "source_type": source_type,
                "document_count": int(document_count or 0),
                "last_ingested_at": (
                    last_job.finished_at.isoformat()
                    if last_job and last_job.finished_at
                    else None
                ),
                "last_job_status": last_job.status if last_job else None,
            }
        )

    recent = list(
        session.scalars(
            select(Document).order_by(Document.created_at.desc()).limit(recent_records)
        )
        .unique()
        .all()
    )
    jobs = list(
        session.scalars(
            select(IngestionJob).order_by(IngestionJob.created_at.desc()).limit(recent_jobs)
        )
        .unique()
        .all()
    )

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "kpis": kpis,
        "documents_total": documents_total,
        "records_by_type": [
            {"key": t, "label": document_type_label(t), "count": int(by_type[t])}
            for t in ordered_types
        ],
        "records_by_year": [{"year": y, "count": c} for y, c in sorted(by_year.items())],
        "records_missing_year": missing_year,
        "records_by_source": source_rows,
        "entities_by_type": [
            {"key": k, "label": entity_type_label(k), "count": int(v)}
            for k, v in sorted(entities_by_type.items(), key=lambda kv: -kv[1])
        ],
        "top_minerals": top_entities(session, entity_type="mineral", limit=top),
        "top_technologies": top_entities(session, entity_type="technology", limit=top),
        "top_organisations": top_entities(session, entity_type="institution", limit=top),
        "recent_records": [record_card(d) for d in recent],
        "recent_jobs": [job_card(j) for j in jobs],
        "review_queue": {
            "pending_relationships": int(relationships_by_status.get("pending", 0)),
            "needs_review_links": needs_review_links,
            "documents_pending_processing": pending_processing,
        },
        "relationships_by_status": {k: int(v) for k, v in relationships_by_status.items()},
        "coverage": _coverage_notes(
            documents_total=documents_total,
            with_abstract=count_scalar(
                session,
                select(func.count())
                .select_from(Document)
                .where(Document.abstract.is_not(None)),
            ),
            without_date=missing_year,
            links_total=count_scalar(
                session, select(func.count()).select_from(DocumentEntity)
            ),
            links_with_evidence=count_scalar(
                session,
                select(func.count())
                .select_from(DocumentEntity)
                .where(DocumentEntity.evidence_text.is_not(None)),
            ),
            relationships_by_status=relationships_by_status,
        ),
        "notes": [
            "Counts describe the records this platform has indexed, not a national total.",
        ],
    }


# --------------------------------------------------------------------------- #
# Filter facets
# --------------------------------------------------------------------------- #


def facets(session: Session, *, entity_limit: int = 100) -> dict[str, Any]:
    """Filter values for search and analysis screens, each with its true count.

    Entity facets are limited to entities that are actually linked to a record —
    offering a mineral with zero records would let a user build a filter that can
    only ever return nothing.
    """
    document_types = session.execute(
        select(Document.document_type, func.count())
        .group_by(Document.document_type)
        .order_by(func.count().desc())
    ).all()
    sources = session.execute(
        select(Source.name, func.count(Document.id))
        .join(Document, Document.source_id == Source.id, isouter=True)
        .group_by(Source.name)
        .order_by(Source.name.asc())
    ).all()
    years = scoped_year_histogram(session, conditions=[])

    def linked_entities(entity_type: str) -> list[dict[str, Any]]:
        rows = session.execute(
            select(Entity.id, Entity.canonical_name, Entity.entity_type)
            .join(DocumentEntity, DocumentEntity.entity_id == Entity.id)
            .where(Entity.entity_type == entity_type)
            .group_by(Entity.id, Entity.canonical_name, Entity.entity_type)
            .order_by(Entity.canonical_name.asc())
            .limit(entity_limit)
        ).all()
        return [
            {"id": str(entity_id), "name": name, "entity_type": etype}
            for entity_id, name, etype in rows
        ]

    return {
        "document_types": [
            {"key": t, "label": document_type_label(t), "count": int(c)}
            for t, c in document_types
        ],
        "sources": [{"key": n, "label": n, "count": int(c or 0)} for n, c in sources],
        "years": [{"year": y, "count": c} for y, c in sorted(years.items())],
        "minerals": linked_entities("mineral"),
        "technologies": linked_entities("technology"),
        "organisations": linked_entities("institution"),
    }


# --------------------------------------------------------------------------- #
# Trends & Analysis
# --------------------------------------------------------------------------- #

GROUP_BY_CHOICES = ("document_type", "source", "mineral", "technology", "organisation")
MAX_SERIES = 8


def trend_report(
    session: Session,
    *,
    mineral_id: uuid.UUID | None = None,
    technology_id: uuid.UUID | None = None,
    organisation_id: uuid.UUID | None = None,
    document_type: str | None = None,
    source: str | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
    group_by: str = "document_type",
) -> dict[str, Any]:
    """Year-by-year activity inside a scope, split by one grouping dimension.

    A scope with zero records returns an empty series list rather than an
    error, because "no records match these filters" is a legitimate answer that
    the UI must be able to show.
    """
    if group_by not in GROUP_BY_CHOICES:
        group_by = "document_type"

    conditions = document_scope_conditions(
        mineral_id=mineral_id,
        technology_id=technology_id,
        organisation_id=organisation_id,
        document_type=document_type,
        source=source,
        year_from=year_from,
        year_to=year_to,
    )
    total = scoped_count(session, conditions=conditions)
    without_year = scoped_missing_year(session, conditions=conditions)
    overall_histogram = scoped_year_histogram(session, conditions=conditions)

    groups = _trend_groups(session, group_by=group_by, conditions=conditions)

    series: list[dict[str, Any]] = []
    for key, label, extra_conditions in groups:
        group_conditions = [*conditions, *extra_conditions]
        histogram = scoped_year_histogram(session, conditions=group_conditions)
        series.append(
            {
                "key": key,
                "label": label,
                "points": [{"year": y, "count": c} for y, c in sorted(histogram.items())],
                # Two different figures on purpose: `total` counts every matching
                # record, `dated_total` counts only those with a year. Reporting
                # only the latter made a source with undated records read as zero.
                "total": scoped_count(session, conditions=group_conditions),
                "dated_total": sum(histogram.values()),
            }
        )

    distribution = [
        {"key": item["key"], "label": item["label"], "count": item["total"]}
        for item in series
    ]
    distribution.sort(key=lambda item: -item["count"])

    observed = sorted(overall_histogram)

    return {
        "filters": {
            "mineral_id": str(mineral_id) if mineral_id else None,
            "technology_id": str(technology_id) if technology_id else None,
            "organisation_id": str(organisation_id) if organisation_id else None,
            "document_type": document_type,
            "source": source,
            "year_from": year_from,
            "year_to": year_to,
            "group_by": group_by,
        },
        "range": {
            "year_from": observed[0] if observed else None,
            "year_to": observed[-1] if observed else None,
        },
        "series": series,
        "distribution": distribution,
        "total_records": total,
        "total_without_year": without_year,
        "observed_year_totals": [
            {"year": y, "count": c} for y, c in sorted(overall_histogram.items())
        ],
        "notes": _trend_notes(total=total, without_year=without_year, group_by=group_by),
    }


def _trend_groups(
    session: Session, *, group_by: str, conditions: list[Any]
) -> list[tuple[str, str, list[Any]]]:
    """The series to plot: at most ``MAX_SERIES`` group values, largest first.

    The cap matters: an uncapped group-by over every entity in the corpus would
    return hundreds of near-empty series and make the chart unreadable.
    """
    groups: list[tuple[str, str, list[Any]]] = []

    if group_by == "document_type":
        stmt = (
            select(Document.document_type, func.count())
            .select_from(Document)
            .join(Source, Document.source_id == Source.id)
        )
        if conditions:
            stmt = stmt.where(*conditions)
        stmt = (
            stmt.group_by(Document.document_type)
            .order_by(func.count().desc())
            .limit(MAX_SERIES)
        )
        return [
            (dtype, document_type_label(dtype), [Document.document_type == dtype])
            for dtype, _count in session.execute(stmt).all()
        ]

    if group_by == "source":
        stmt = (
            select(Source.name, func.count(Document.id))
            .select_from(Document)
            .join(Source, Document.source_id == Source.id)
        )
        if conditions:
            stmt = stmt.where(*conditions)
        stmt = stmt.group_by(Source.name).order_by(func.count(Document.id).desc()).limit(MAX_SERIES)
        return [
            (name, name, [Source.name == name]) for name, _count in session.execute(stmt).all()
        ]

    entity_type = {
        "mineral": "mineral",
        "technology": "technology",
        "organisation": "institution",
    }.get(group_by)
    if entity_type is None:
        return groups

    measured = func.count(func.distinct(Document.id))
    stmt = (
        select(Entity.id, Entity.canonical_name, measured)
        .select_from(Entity)
        .join(DocumentEntity, DocumentEntity.entity_id == Entity.id)
        .join(Document, Document.id == DocumentEntity.document_id)
        .join(Source, Source.id == Document.source_id)
        .where(Entity.entity_type == entity_type)
    )
    if conditions:
        stmt = stmt.where(*conditions)
    stmt = (
        stmt.group_by(Entity.id, Entity.canonical_name)
        .order_by(measured.desc(), Entity.canonical_name.asc())
        .limit(MAX_SERIES)
    )
    for entity_id, name, _count in session.execute(stmt).all():
        groups.append((str(entity_id), name, [entity_scope_condition(entity_id)]))
    return groups


def _trend_notes(*, total: int, without_year: int, group_by: str) -> list[str]:
    notes = [
        (
            "These figures describe the records indexed by this platform. They are "
            "not national publication or patenting statistics."
        ),
    ]
    if without_year:
        notes.append(
            f"{without_year} matching record(s) have no publication date and are "
            "excluded from every year-based series."
        )
    if total == 0:
        notes.append("No records match the selected filters, so there is nothing to plot.")
    if group_by in ("mineral", "technology", "organisation"):
        notes.append(
            "Grouping by an entity uses extracted mentions, which depend on coverage of "
            "the gazetteer — an entity absent from a record is not evidence of absence."
        )
    return notes


def map_country_activity(
    session: Session,
    *,
    mineral_id: uuid.UUID | None = None,
    technology_id: uuid.UUID | None = None,
    organisation_id: uuid.UUID | None = None,
    document_type: str | None = None,
    source: str | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
    limit: int = 120,
) -> dict[str, Any]:
    """Country-level activity for the Global Activity Map.

    Geography comes from the upstream payload, not from this application: the
    ``authorships[].countries`` ISO-2 codes OpenAlex recorded for each work,
    stored verbatim in ``documents.raw_metadata``. One document can list several
    countries, so per-country counts may overlap; the response reports both the
    scope total and how many of those documents carry any country at all, so the
    UI can say exactly what a bubble is and what it is not.
    """
    conditions = document_scope_conditions(
        mineral_id=mineral_id,
        technology_id=technology_id,
        organisation_id=organisation_id,
        document_type=document_type,
        source=source,
        year_from=year_from,
        year_to=year_to,
    )
    scope_total = scoped_count(session, conditions=conditions)

    # One country code per row. The jsonpath ends in [*] so each code arrives as
    # a scalar: jsonb_path_query_array then returns a FLAT array of codes, and a
    # single jsonb_array_elements_text unwraps it. Stopping at
    # authorships[*].countries would nest arrays one level deeper and yield
    # serialized sub-arrays like '["IN"]' instead of 'IN'. Documents without
    # authorships, and authorships without countries, contribute no rows.
    #
    # The jsonpath is inlined as a typed literal rather than bound as a
    # parameter: Postgres resolves jsonb_path_query_array(jsonb, jsonpath), and
    # a driver bind arrives as varchar, which does not resolve to that function.
    country_path = literal_column("'$.authorships[*].countries[*]'::jsonpath")
    country_column = (
        func.jsonb_array_elements_text(
            func.jsonb_path_query_array(Document.raw_metadata, country_path)
        )
        .table_valued("value")
        .alias("country")
    )

    base = (
        select(Document.id)
        .select_from(Document)
        .join(Source, Document.source_id == Source.id)
        .join(country_column, true())
        .where(*conditions)
    )
    # Count the subquery's own column. Referring to Document.id from outside
    # auto-correlates against the enclosing FROM and the country join is
    # dropped, which inflates this to the whole scope (47 of 47 instead of
    # 34 of 47 on the development corpus) — a silently wrong honesty figure.
    base_rows = base.subquery()
    with_country = session.scalar(
        select(func.count(func.distinct(base_rows.c.id))).select_from(base_rows)
    )

    ranked = (
        base.with_only_columns(
            country_column.c.value.label("country_code"),
            func.count(func.distinct(Document.id)).label("document_count"),
        )
        .group_by(country_column.c.value)
        .order_by(desc("document_count"), asc("country_code"))
        .limit(limit)
    )
    items = [
        {"country_code": code, "document_count": count}
        for code, count in session.execute(ranked).all()
    ]

    if scope_total == 0:
        notes = ["No records match the selected filters."]
    else:
        without_country = scope_total - (with_country or 0)
        notes = [
            (
                "Geography reflects author affiliations recorded by the upstream "
                "source (OpenAlex). It is not the location of mineral deposits, "
                "projects or demand."
            ),
            (
                f"{without_country} of {scope_total} record(s) in scope list no author "
                "country and are therefore not drawn on the map."
            ),
        ]
        if conditions:
            notes.append(
                "Counts are live reads for this scope; changing filters redraws "
                "the map, nothing is cached."
            )
    return {
        "total_documents": scope_total,
        "documents_with_country": with_country or 0,
        "countries": items,
        "filters": {
            "mineral_id": str(mineral_id) if mineral_id else None,
            "technology_id": str(technology_id) if technology_id else None,
            "organisation_id": str(organisation_id) if organisation_id else None,
            "document_type": document_type,
            "source": source,
            "year_from": year_from,
            "year_to": year_to,
        },
        "notes": notes,
    }

