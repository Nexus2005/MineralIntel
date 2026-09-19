"""Read-side queries over documents and sources (search, detail, metrics)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import Integer, cast, func, or_, select
from sqlalchemy.orm import Session

from app.models import Document, IngestionJob, Source

# Constrained sort keys — never interpolate user input into order_by.
SORTABLE = {
    "relevance": None,  # filled in by the search query itself
    "date_desc": Document.publication_date.desc().nullslast(),
    "date_asc": Document.publication_date.asc().nullslast(),
    "title": Document.title.asc(),
}


def search_documents(
    session: Session,
    *,
    query: str | None = None,
    document_type: str | None = None,
    source_name: str | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
    sort: str = "relevance",
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    """FTS search over title+abstract with filters. Returns items + total count.

    Lexical ranking uses ts_rank over the database-generated search_vector column;
    with no query, the result is a filtered browse list ordered by date.
    """
    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    base = select(Document).join(Source, Document.source_id == Source.id)
    count_q = (
        select(func.count())
        .select_from(Document)
        .join(Source, Document.source_id == Source.id)
    )

    if query:
        match = func.websearch_to_tsquery("english", query)
        fts = Document.search_vector.op("@@")(match)
        rank = func.ts_rank(Document.search_vector, match)
        base = base.where(fts).add_columns(rank.label("rank")).order_by(
            rank.desc()
        )
        count_q = count_q.where(fts)
    elif sort == "relevance":
        base = base.order_by(SORTABLE["date_desc"])
    else:
        base = base.order_by(SORTABLE.get(sort, SORTABLE["date_desc"]))

    if document_type:
        base = base.where(Document.document_type == document_type)
        count_q = count_q.where(Document.document_type == document_type)
    if source_name:
        base = base.where(Source.name == source_name)
        count_q = count_q.where(Source.name == source_name)
    if year_from:
        base = base.where(
            or_(
                Document.publication_date >= func.make_date(year_from, 1, 1),
                Document.publication_date.is_(None),
            )
        )
        count_q = count_q.where(
            Document.publication_date >= func.make_date(year_from, 1, 1)
        )
    if year_to:
        base = base.where(
            Document.publication_date <= func.make_date(year_to, 12, 31)
        )
        count_q = count_q.where(
            Document.publication_date <= func.make_date(year_to, 12, 31)
        )

    if query and sort == "relevance":
        rows = session.execute(base.limit(limit).offset(offset)).all()
        total = session.scalar(count_q) or 0
        documents = [row[0] for row in rows]
    else:
        documents = session.scalars(base.limit(limit).offset(offset)).all()
        total = session.scalar(count_q) or 0

    return {
        "items": documents,
        "total": int(total),
        "limit": limit,
        "offset": offset,
        "query": query,
    }


def get_document(session: Session, document_id: uuid.UUID) -> Document | None:
    return session.get(Document, document_id)


def list_sources_with_status(session: Session) -> list[dict[str, Any]]:
    """Each source with its most recent job summary, for the sources admin view."""
    sources = session.scalars(select(Source).order_by(Source.name)).all()
    result: list[dict[str, Any]] = []
    for source in sources:
        last_job = session.scalar(
            select(IngestionJob)
            .where(IngestionJob.source_id == source.id)
            .order_by(IngestionJob.created_at.desc())
            .limit(1)
        )
        doc_count = int(
            session.scalar(
                select(func.count())
                .select_from(Document)
                .where(Document.source_id == source.id)
            )
            or 0
        )
        result.append(
            {
                "source": source,
                "document_count": doc_count,
                "last_job": last_job,
            }
        )
    return result


def platform_metrics(session: Session) -> dict[str, Any]:
    """DB-backed counts only — every number here is traceable to a table."""
    by_type = dict(
        session.execute(
            select(Document.document_type, func.count())
            .group_by(Document.document_type)
            .order_by(func.count().desc())
        ).all()
    )
    by_year = dict(
        session.execute(
            select(
                cast(func.extract("year", Document.publication_date), Integer),
                func.count(),
            )
            .group_by(func.extract("year", Document.publication_date))
            .order_by(func.extract("year", Document.publication_date))
        ).all()
    )
    # Strip None year (records with no publication date) into its own bucket.
    unknown_year = by_year.pop(None, None)
    return {
        "documents_total": int(session.scalar(select(func.count()).select_from(Document)) or 0),
        "sources_active": int(
            session.scalar(
                select(func.count()).select_from(Source).where(Source.is_active)
            )
            or 0
        ),
        "jobs_total": int(session.scalar(select(func.count()).select_from(IngestionJob)) or 0),
        "documents_by_type": {k: int(v) for k, v in by_type.items()},
        "documents_by_year": {str(int(k)): int(v) for k, v in by_year.items() if k is not None},
        "documents_missing_year": int(unknown_year or 0),
    }
