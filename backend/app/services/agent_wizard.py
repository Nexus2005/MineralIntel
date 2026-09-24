"""Agent wizard: retrieval, grouping, and JSON pointer-file run store.

Phase 2 deliberately avoids new tables: each run is a small JSON pointer file
under ``data/runs/``. Documents are never denormalised into that file — only
ids, filters, and timestamps — so the main platform database remains the single
source of truth for evidence.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import extract, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import REPO_ROOT
from app.models import Document, DocumentEntity, Entity, Source

RUNS_DIR = REPO_ROOT / "data" / "runs"

SOURCE_KEYS = ("paper", "patent", "project", "report", "dataset", "historical")
MAIN_DOCUMENT_TYPES = ("paper", "patent", "project", "report", "dataset")
DEPTHS = ("quick", "standard", "deep")
TIME_RANGES = ("1y", "5y", "10y", "all")

DEPTH_WINDOW = {"quick": 25, "standard": 100}
TIME_RANGE_YEARS = {"1y": 1, "5y": 5, "10y": 10}

#: Wizard checkbox labels → API source keys (historical stays IL-side).
SOURCE_LABELS = {
    "paper": "Research Papers",
    "patent": "Indian Patents",
    "project": "R&D Projects",
    "report": "Government Reports",
    "dataset": "Datasets",
    "historical": "Historical Records",
}

NO_SYNTHESIS_NOTICE = (
    "What this result does NOT show: This page presents only retrieved document "
    "metadata and database grouping counts. It does not contain synthesized "
    "findings, narrative conclusions, recommendations, trend charts, forecasts, "
    "or any LLM-generated analysis. Those capabilities belong to later phases."
)


class RunNotFoundError(Exception):
    """Raised when a run_id has no pointer file on disk."""


class RetrieveValidationError(ValueError):
    """Raised for malformed retrieve payloads (mapped to HTTP 400)."""


def _utc_now() -> datetime:
    return datetime.now(UTC)


def ensure_runs_dir() -> Path:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    return RUNS_DIR


def _run_path(run_id: str) -> Path:
    # run_id is always a UUID we generated; still refuse path separators.
    if not run_id or any(ch in run_id for ch in ("/", "\\", "..")):
        raise RunNotFoundError(run_id)
    return ensure_runs_dir() / f"{run_id}.json"


def save_run(pointer: dict[str, Any]) -> Path:
    path = _run_path(str(pointer["run_id"]))
    path.write_text(json.dumps(pointer, indent=2, sort_keys=True), encoding="utf-8")
    return path


def load_run(run_id: str) -> dict[str, Any]:
    path = _run_path(run_id)
    if not path.is_file():
        raise RunNotFoundError(run_id)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RunNotFoundError(run_id) from exc
    if not isinstance(data, dict) or "run_id" not in data:
        raise RunNotFoundError(run_id)
    return data


def list_runs(limit: int) -> list[dict[str, Any]]:
    ensure_runs_dir()
    rows: list[dict[str, Any]] = []
    for path in RUNS_DIR.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict) or "run_id" not in data:
            continue
        created = str(data.get("created_at") or "")
        rows.append(
            {
                "run_id": str(data.get("run_id")),
                "query": str(data.get("query") or ""),
                "document_count": int(data.get("document_count") or 0),
                "sources": list(data.get("sources") or []),
                "created_at": created,
                "status": str(data.get("status") or "succeeded"),
            }
        )
    rows.sort(key=lambda row: row["created_at"], reverse=True)
    return rows[:limit]


def _normalise_sources(raw: Any) -> list[str]:
    if raw is None:
        return list(MAIN_DOCUMENT_TYPES)
    if not isinstance(raw, list):
        raise RetrieveValidationError("sources must be a list of source keys")
    cleaned: list[str] = []
    for item in raw:
        if not isinstance(item, str) or item not in SOURCE_KEYS:
            raise RetrieveValidationError(
                f"unknown source key: {item!r}; allowed: {', '.join(SOURCE_KEYS)}"
            )
        if item not in cleaned:
            cleaned.append(item)
    return cleaned


def validate_retrieve_payload(payload: Any) -> dict[str, Any]:
    """Validate the retrieve body; raises RetrieveValidationError on 400s."""
    if not isinstance(payload, dict):
        raise RetrieveValidationError("body must be a JSON object")

    query = payload.get("query")
    if not isinstance(query, str) or not query.strip():
        raise RetrieveValidationError("query is required and must be a non-empty string")
    if len(query) > 500:
        raise RetrieveValidationError("query must be at most 500 characters")

    sources = _normalise_sources(payload.get("sources"))

    depth = payload.get("depth", "standard")
    if depth not in DEPTHS:
        raise RetrieveValidationError(
            f"depth must be one of {', '.join(DEPTHS)}"
        )

    time_range = payload.get("time_range", "10y")
    if time_range not in TIME_RANGES:
        raise RetrieveValidationError(
            f"time_range must be one of {', '.join(TIME_RANGES)}"
        )

    max_documents = payload.get("max_documents", 100)
    if not isinstance(max_documents, int) or isinstance(max_documents, bool):
        raise RetrieveValidationError("max_documents must be an integer")
    if max_documents < 1 or max_documents > 500:
        raise RetrieveValidationError("max_documents must be between 1 and 500")

    include_visualizations = payload.get("include_visualizations", True)
    if not isinstance(include_visualizations, bool):
        raise RetrieveValidationError("include_visualizations must be a boolean")

    return {
        "query": query.strip(),
        "sources": sources,
        "depth": depth,
        "time_range": time_range,
        "max_documents": max_documents,
        "include_visualizations": include_visualizations,
    }


def _year_floor(time_range: str) -> int | None:
    years = TIME_RANGE_YEARS.get(time_range)
    if years is None:
        return None
    return _utc_now().year - years


def _effective_limit(depth: str, max_documents: int) -> int:
    window = DEPTH_WINDOW.get(depth)
    if window is None:
        return max_documents
    return min(max_documents, window)


def _document_summary(document: Document) -> dict[str, Any]:
    source = document.source
    return {
        "id": str(document.id),
        "title": document.title,
        "document_type": document.document_type,
        "source": source.name if source is not None else None,
        "publication_date": (
            document.publication_date.isoformat() if document.publication_date else None
        ),
        "source_url": document.source_url,
    }


def retrieve_documents(
    session: Session, body: dict[str, Any]
) -> dict[str, Any]:
    """FTS retrieval with source / time / depth limits. Empty list is success."""
    query = body["query"]
    sources = [s for s in body["sources"] if s in MAIN_DOCUMENT_TYPES]
    historical_only = body["sources"] and not sources

    match = func.websearch_to_tsquery("english", query)
    rank = func.ts_rank(Document.search_vector, match)

    stmt = (
        select(Document)
        .join(Source, Document.source_id == Source.id)
        .where(Document.search_vector.op("@@")(match))
        .order_by(rank.desc())
    )

    if historical_only:
        documents: list[Document] = []
    else:
        if sources:
            stmt = stmt.where(Document.document_type.in_(sources))
        year_from = _year_floor(body["time_range"])
        if year_from is not None:
            stmt = stmt.where(
                or_(
                    Document.publication_date.is_(None),
                    Document.publication_date >= date(year_from, 1, 1),
                )
            )
        limit = _effective_limit(body["depth"], body["max_documents"])
        documents = list(session.scalars(stmt.limit(limit)).all())

    run_id = str(uuid.uuid4())
    created_at = _utc_now().isoformat()
    document_ids = [str(doc.id) for doc in documents]

    pointer = {
        "run_id": run_id,
        "query": query,
        "sources": list(body["sources"]),
        "depth": body["depth"],
        "time_range": body["time_range"],
        "max_documents": body["max_documents"],
        "include_visualizations": body["include_visualizations"],
        "document_ids": document_ids,
        "document_count": len(document_ids),
        "created_at": created_at,
        "status": "succeeded",
    }
    save_run(pointer)

    filters_applied = {
        "sources": list(body["sources"]),
        "time_range": body["time_range"],
        "depth": body["depth"],
        "max_documents": body["max_documents"],
        "historical_is_intelligent_layer_only": "historical" in body["sources"],
    }

    return {
        "run_id": run_id,
        "query": query,
        "documents": [_document_summary(doc) for doc in documents],
        "total_retrieved": len(documents),
        "filters_applied": filters_applied,
        "_via": "main_platform",
    }


def get_run_detail(session: Session, run_id: str) -> dict[str, Any]:
    """Pointer metadata plus documents rehydrated by id (order preserved)."""
    pointer = load_run(run_id)
    ids_raw = pointer.get("document_ids") or []
    ids: list[uuid.UUID] = []
    for raw in ids_raw:
        try:
            ids.append(uuid.UUID(str(raw)))
        except ValueError:
            continue

    by_id: dict[str, dict[str, Any]] = {}
    if ids:
        rows = session.scalars(
            select(Document)
            .options(joinedload(Document.source))
            .where(Document.id.in_(ids))
        ).all()
        by_id = {str(doc.id): _document_summary(doc) for doc in rows}

    documents = [by_id[str(i)] for i in ids if str(i) in by_id]
    return {
        "run_id": pointer["run_id"],
        "query": pointer.get("query", ""),
        "sources": list(pointer.get("sources") or []),
        "depth": pointer.get("depth"),
        "time_range": pointer.get("time_range"),
        "max_documents": pointer.get("max_documents"),
        "include_visualizations": bool(pointer.get("include_visualizations", True)),
        "created_at": pointer.get("created_at"),
        "status": pointer.get("status", "succeeded"),
        "document_count": int(pointer.get("document_count") or 0),
        "documents": documents,
        "filters_applied": {
            "sources": list(pointer.get("sources") or []),
            "time_range": pointer.get("time_range"),
            "depth": pointer.get("depth"),
            "max_documents": pointer.get("max_documents"),
        },
        "_via": "main_platform",
    }


def _ids_from_pointer(pointer: dict[str, Any]) -> list[uuid.UUID]:
    ids: list[uuid.UUID] = []
    for raw in pointer.get("document_ids") or []:
        try:
            ids.append(uuid.UUID(str(raw)))
        except ValueError:
            continue
    return ids


def group_run(session: Session, run_id: str) -> dict[str, Any]:
    """Real GROUP BY counts over the run's document ids only."""
    pointer = load_run(run_id)
    ids = _ids_from_pointer(pointer)
    empty: dict[str, Any] = {
        "by_document_type": {},
        "by_year": {},
        "by_source": {},
        "by_mineral": [],
        "by_technologies": [],
        "document_count": 0,
        "grouping_method": "postgres_group_by",
        "query": pointer.get("query", ""),
        "run_id": run_id,
        "created_at": pointer.get("created_at"),
        "_via": "main_platform",
    }
    if not ids:
        return empty

    by_type = dict(
        session.execute(
            select(Document.document_type, func.count())
            .where(Document.id.in_(ids))
            .group_by(Document.document_type)
        ).all()
    )

    year_rows = session.execute(
        select(
            extract("year", Document.publication_date).label("y"),
            func.count(),
        )
        .where(Document.id.in_(ids))
        .group_by("y")
    ).all()
    by_year: dict[str, int] = {}
    for year_val, count in year_rows:
        key = "unknown" if year_val is None else str(int(year_val))
        by_year[key] = by_year.get(key, 0) + int(count)

    by_source = dict(
        session.execute(
            select(Source.name, func.count())
            .join(Document, Document.source_id == Source.id)
            .where(Document.id.in_(ids))
            .group_by(Source.name)
        ).all()
    )

    mineral_rows = session.execute(
        select(Entity.canonical_name, func.count(func.distinct(DocumentEntity.document_id)))
        .join(DocumentEntity, DocumentEntity.entity_id == Entity.id)
        .where(
            DocumentEntity.document_id.in_(ids),
            Entity.entity_type == "mineral",
        )
        .group_by(Entity.canonical_name)
        .order_by(func.count(func.distinct(DocumentEntity.document_id)).desc())
    ).all()
    tech_rows = session.execute(
        select(Entity.canonical_name, func.count(func.distinct(DocumentEntity.document_id)))
        .join(DocumentEntity, DocumentEntity.entity_id == Entity.id)
        .where(
            DocumentEntity.document_id.in_(ids),
            Entity.entity_type == "technology",
        )
        .group_by(Entity.canonical_name)
        .order_by(func.count(func.distinct(DocumentEntity.document_id)).desc())
    ).all()

    return {
        "by_document_type": {str(k): int(v) for k, v in by_type.items()},
        "by_year": by_year,
        "by_source": {str(k): int(v) for k, v in by_source.items()},
        "by_mineral": [
            {"name": str(name), "document_count": int(count)}
            for name, count in mineral_rows
        ],
        "by_technologies": [
            {"name": str(name), "document_count": int(count)}
            for name, count in tech_rows
        ],
        "document_count": int(pointer.get("document_count") or 0),
        "grouping_method": "postgres_group_by",
        "query": pointer.get("query", ""),
        "run_id": run_id,
        "created_at": pointer.get("created_at"),
        "_via": "main_platform",
    }


def export_run(session: Session, run_id: str) -> dict[str, Any]:
    """Pointer file fields plus a live grouping snapshot for raw JSON export."""
    pointer = load_run(run_id)
    grouping = group_run(session, run_id)
    return {
        **pointer,
        "grouping": grouping,
        "_via": "main_platform",
    }


def document_type_counts(session: Session) -> dict[str, int]:
    rows = session.execute(
        select(Document.document_type, func.count()).group_by(Document.document_type)
    ).all()
    return {str(k): int(v) for k, v in rows}
