"""Read API: search, documents, sources, metrics — all backed by real DB rows."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.db import get_session as get_db
from app.models import Document
from app.repositories import search as search_repo

router = APIRouter()


def _document_payload(document: Document) -> dict[str, Any]:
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


@router.get("/search")
def search(
    q: str | None = Query(default=None, max_length=300, description="FTS query"),
    document_type: str | None = Query(default=None),
    source: str | None = Query(default=None),
    year_from: int | None = Query(default=None, ge=1500, le=2100),
    year_to: int | None = Query(default=None, ge=1500, le=2100),
    sort: str = Query(default="relevance", pattern="^(relevance|date_desc|date_asc|title)$"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    result = search_repo.search_documents(
        session,
        query=q,
        document_type=document_type,
        source_name=source,
        year_from=year_from,
        year_to=year_to,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return {
        "total": result["total"],
        "limit": result["limit"],
        "offset": result["offset"],
        "query": result["query"],
        "items": [_document_payload(d) for d in result["items"]],
    }


@router.get("/documents/{document_id}")
def document_detail(
    document_id: uuid.UUID, session: Session = Depends(get_db)
) -> dict[str, Any]:
    document = search_repo.get_document(session, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="document not found")
    payload = _document_payload(document)
    payload["raw_metadata"] = document.raw_metadata
    return payload


@router.get("/sources")
def sources(session: Session = Depends(get_db)) -> dict[str, Any]:
    rows = search_repo.list_sources_with_status(session)
    return {
        "items": [
            {
                "id": str(row["source"].id),
                "name": row["source"].name,
                "source_type": row["source"].source_type,
                "base_url": row["source"].base_url,
                "is_active": row["source"].is_active,
                "last_ingested_at": (
                    row["source"].last_ingested_at.isoformat()
                    if row["source"].last_ingested_at
                    else None
                ),
                "document_count": row["document_count"],
                "last_job": (
                    {
                        "id": str(row["last_job"].id),
                        "status": row["last_job"].status,
                        "records_fetched": row["last_job"].records_fetched,
                        "records_created": row["last_job"].records_created,
                        "records_failed": row["last_job"].records_failed,
                        "created_at": row["last_job"].created_at.isoformat(),
                    }
                    if row["last_job"]
                    else None
                ),
            }
            for row in rows
        ]
    }


@router.get("/metrics")
def metrics(session: Session = Depends(get_db)) -> dict[str, Any]:
    """Every number is a live DB count — nothing cached, nothing fabricated."""
    return search_repo.platform_metrics(session)
