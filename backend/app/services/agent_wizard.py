"""Agent wizard: retrieval, grouping, synthesis, and JSON pointer-file run store.

Phases 2–3 deliberately avoid new tables: each run is a small JSON pointer file
under ``data/runs/``. Documents are never denormalised into that file — only
ids, filters, timestamps, and (Phase 3) an optional ``synthesis`` key — so the
main platform database remains the single source of truth for evidence.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import extract, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import REPO_ROOT
from app.models import Document, DocumentEntity, Entity, Source
from app.services.rag.llm import (
    Completion,
    LLMError,
    LLMProvider,
)
from app.services.rag.llm import (
    get_provider as _rag_get_provider,
)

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
    "What this result does NOT show: This page presents retrieved document "
    "metadata, database grouping counts, and synthesis generated from the "
    "retrieved documents only. It does not contain cross-source correlation "
    "narratives, generated diagrams, forecasts, or PDF/DOCX export. Those "
    "capabilities belong to later phases."
)

#: Whole evidence context budget (characters, proxy for provider input tokens).
CONTEXT_CHAR_BUDGET = 24_000
EXCERPT_CHAR_CAP = 800
CITATION_PATTERN = re.compile(r"\[doc:([0-9a-fA-F-]{36})\]")
SECTION_LIST_KEYS = ("key_findings", "techniques_identified", "institutions_and_sources")

SYNTH_SYSTEM_PROMPT = (
    "You are an evidence analyst. Use only the documents provided. "
    "Cite every factual claim as [doc:<uuid>]. Do not invent sources, patents, "
    "institutions, or numbers. If the evidence is insufficient for a section, "
    "say so and stop. Respond with a single JSON object only — no markdown "
    "fence, no commentary — with keys in this order: "
    "executive_summary (string), "
    "key_findings (array of {claim, citations}), "
    "techniques_identified (array of {name, summary, citations}), "
    "institutions_and_sources (array of {name, kind, citations} where kind is "
    "\"institution\" or \"source\"), "
    "limitations (string), "
    "insufficient_evidence (boolean)."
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


# ---- Phase 3: grounded synthesis over a run's retrieved documents ----


def get_llm_provider() -> LLMProvider | None:
    """Reuse the Intelligence Lab RAG provider (tokenharbor / deepseek)."""
    return _rag_get_provider()


def load_documents_for_synthesis(session: Session, run_id: str) -> list[dict[str, Any]]:
    """Full evidence rows (with abstract) for the run's document ids, ranked."""
    pointer = load_run(run_id)
    ids = _ids_from_pointer(pointer)
    if not ids:
        return []
    rows = session.scalars(
        select(Document)
        .options(joinedload(Document.source))
        .where(Document.id.in_(ids))
    ).all()
    by_id = {str(doc.id): doc for doc in rows}
    ordered: list[dict[str, Any]] = []
    for raw in pointer.get("document_ids") or []:
        doc = by_id.get(str(raw))
        if doc is None:
            continue
        source = doc.source
        year = str(doc.publication_date.year) if doc.publication_date else "unknown"
        ordered.append(
            {
                "id": str(doc.id),
                "title": doc.title or "(untitled)",
                "document_type": doc.document_type or "unknown",
                "year": year,
                "source": source.name if source is not None else "unknown",
                "abstract": doc.abstract or "",
            }
        )
    return ordered


def _evidence_block(doc: dict[str, Any]) -> str:
    excerpt = str(doc.get("abstract") or "").strip()
    if len(excerpt) > EXCERPT_CHAR_CAP:
        excerpt = excerpt[:EXCERPT_CHAR_CAP] + "…"
    if not excerpt:
        excerpt = str(doc.get("title") or "(no abstract available)")
    return (
        f"[doc:{doc['id']}] {doc.get('title') or '(untitled)'} "
        f"({doc.get('document_type', 'unknown')}, {doc.get('year', 'unknown')}, "
        f"{doc.get('source', 'unknown')})\n{excerpt}"
    )


def build_evidence_context(documents: list[dict[str, Any]]) -> str:
    """Bounded context; drop lowest-ranked whole documents until it fits."""
    blocks: list[str] = []
    total = 0
    for doc in documents:
        block = _evidence_block(doc)
        projected = total + len(block) + (2 if blocks else 0)
        if blocks and projected > CONTEXT_CHAR_BUDGET:
            break
        blocks.append(block)
        total = projected
        if total >= CONTEXT_CHAR_BUDGET:
            break
    return "\n\n".join(blocks)


def build_synthesis_prompts(query: str, context: str) -> tuple[str, str]:
    user = (
        f"Query: {query}\n\n"
        f"Evidence documents (each begins with its [doc:<uuid>] token — copy "
        f"those tokens verbatim into citations):\n\n{context}\n\n"
        "Return the JSON object only."
    )
    return SYNTH_SYSTEM_PROMPT, user


def _try_parse_uuid(raw: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(raw)
    except (ValueError, TypeError):
        return None


def _extract_json(text: str) -> dict[str, Any] | None:
    """Parse a JSON object from raw model text, tolerating markdown fences."""
    candidate = text.strip()
    if candidate.startswith("```"):
        candidate = re.sub(r"^```(?:json)?\s*", "", candidate)
        candidate = re.sub(r"\s*```$", "", candidate)
    try:
        data = json.loads(candidate)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start >= 0 and end > start:
        try:
            data = json.loads(candidate[start : end + 1])
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            return None
    return None


def _as_str(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _as_citation_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for item in value:
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict) and isinstance(item.get("document_id"), str):
            out.append(item["document_id"])
    return out


def _normalise_sections(raw: dict[str, Any]) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    for item in raw.get("key_findings") if isinstance(raw.get("key_findings"), list) else []:
        if not isinstance(item, dict):
            continue
        findings.append(
            {
                "claim": _as_str(item.get("claim")),
                "citations": _as_citation_list(item.get("citations")),
            }
        )
    techniques: list[dict[str, Any]] = []
    for item in (
        raw.get("techniques_identified")
        if isinstance(raw.get("techniques_identified"), list)
        else []
    ):
        if not isinstance(item, dict):
            continue
        techniques.append(
            {
                "name": _as_str(item.get("name")),
                "summary": _as_str(item.get("summary")),
                "citations": _as_citation_list(item.get("citations")),
            }
        )
    institutions: list[dict[str, Any]] = []
    for item in (
        raw.get("institutions_and_sources")
        if isinstance(raw.get("institutions_and_sources"), list)
        else []
    ):
        if not isinstance(item, dict):
            continue
        kind = _as_str(item.get("kind"))
        if kind not in ("institution", "source"):
            kind = "institution"
        institutions.append(
            {
                "name": _as_str(item.get("name")),
                "kind": kind,
                "citations": _as_citation_list(item.get("citations")),
            }
        )
    return {
        "executive_summary": _as_str(raw.get("executive_summary")),
        "key_findings": findings,
        "techniques_identified": techniques,
        "institutions_and_sources": institutions,
        "limitations": _as_str(raw.get("limitations")),
        "insufficient_evidence": bool(raw.get("insufficient_evidence")),
    }


def _validate_synthesis_citations(
    sections: dict[str, Any], valid_ids: set[str]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Drop unknown citations and claims that end up with none. Service-enforced."""
    dropped: list[str] = []
    dropped_seen: set[str] = set()
    kept_count = 0

    def filter_ids(ids: list[str]) -> list[str]:
        nonlocal kept_count
        good: list[str] = []
        for raw in ids:
            parsed = _try_parse_uuid(str(raw))
            cid = str(parsed) if parsed is not None else str(raw)
            if cid in valid_ids:
                if cid not in good:
                    good.append(cid)
                kept_count += 1
            else:
                if cid not in dropped_seen:
                    dropped_seen.add(cid)
                    dropped.append(cid)
        return good

    def clean_text(text: str) -> str:
        def repl(match: re.Match[str]) -> str:
            nonlocal kept_count
            parsed = _try_parse_uuid(match.group(1))
            cid = str(parsed) if parsed is not None else match.group(1)
            if cid in valid_ids:
                kept_count += 1
                return match.group(0)
            if cid not in dropped_seen:
                dropped_seen.add(cid)
                dropped.append(cid)
            return ""

        return CITATION_PATTERN.sub(repl, text)

    findings_out: list[dict[str, Any]] = []
    findings_dropped_all = bool(sections.get("key_findings"))
    for item in sections.get("key_findings") or []:
        citations = filter_ids(list(item.get("citations") or []))
        if citations:
            findings_dropped_all = False
            findings_out.append(
                {"claim": item.get("claim", ""), "citations": citations}
            )
        else:
            # Claim without any valid citation is dropped (service rule).
            pass

    techniques_out: list[dict[str, Any]] = []
    techniques_dropped_all = bool(sections.get("techniques_identified"))
    for item in sections.get("techniques_identified") or []:
        citations = filter_ids(list(item.get("citations") or []))
        if citations:
            techniques_dropped_all = False
            techniques_out.append(
                {
                    "name": item.get("name", ""),
                    "summary": item.get("summary", ""),
                    "citations": citations,
                }
            )

    institutions_out: list[dict[str, Any]] = []
    institutions_dropped_all = bool(sections.get("institutions_and_sources"))
    for item in sections.get("institutions_and_sources") or []:
        citations = filter_ids(list(item.get("citations") or []))
        if citations:
            institutions_dropped_all = False
            institutions_out.append(
                {
                    "name": item.get("name", ""),
                    "kind": item.get("kind", "institution"),
                    "citations": citations,
                }
            )

    validated = {
        "executive_summary": clean_text(str(sections.get("executive_summary") or "")),
        "key_findings": findings_out,
        "techniques_identified": techniques_out,
        "institutions_and_sources": institutions_out,
        "limitations": clean_text(str(sections.get("limitations") or "")),
        "insufficient_evidence": bool(sections.get("insufficient_evidence")),
    }
    if findings_dropped_all:
        validated["key_findings_insufficient"] = True
    if techniques_dropped_all:
        validated["techniques_identified_insufficient"] = True
    if institutions_dropped_all:
        validated["institutions_and_sources_insufficient"] = True

    # Section-level insufficient flag when every citation in that section was dropped.
    if findings_dropped_all and sections.get("key_findings"):
        validated["key_findings"] = []
    if techniques_dropped_all and sections.get("techniques_identified"):
        validated["techniques_identified"] = []
    if institutions_dropped_all and sections.get("institutions_and_sources"):
        validated["institutions_and_sources"] = []

    has_any = bool(
        findings_out or techniques_out or institutions_out
        or (validated["executive_summary"] and not validated["insufficient_evidence"])
    )
    had_list_items = bool(
        sections.get("key_findings")
        or sections.get("techniques_identified")
        or sections.get("institutions_and_sources")
    )
    if not has_any and not validated["insufficient_evidence"] and had_list_items:
        # Everything useful was fabricated away — do not present a hollow synthesis.
        validated["insufficient_evidence"] = True

    validation = {"kept": kept_count, "dropped": dropped}
    return validated, validation


def _finalize_sections_flags(sections: dict[str, Any]) -> dict[str, Any]:
    """Attach per-section insufficient_evidence flags for the UI."""
    out = {
        "executive_summary": sections.get("executive_summary", ""),
        "key_findings": list(sections.get("key_findings") or []),
        "techniques_identified": list(sections.get("techniques_identified") or []),
        "institutions_and_sources": list(sections.get("institutions_and_sources") or []),
        "limitations": sections.get("limitations", ""),
        "insufficient_evidence": bool(sections.get("insufficient_evidence")),
    }
    if sections.get("key_findings_insufficient"):
        out["key_findings"] = []
        out["key_findings_insufficient_evidence"] = True
    if sections.get("techniques_identified_insufficient"):
        out["techniques_identified"] = []
        out["techniques_identified_insufficient_evidence"] = True
    if sections.get("institutions_and_sources_insufficient"):
        out["institutions_and_sources"] = []
        out["institutions_and_sources_insufficient_evidence"] = True
    return out


async def synthesize_run(
    run_id: str,
    documents: list[dict[str, Any]],
    grouping: dict[str, Any],
    *,
    provider: LLMProvider | None = None,
) -> dict[str, Any]:
    """One grounded, cited synthesis for a run. Max two provider calls."""
    generated_at = _utc_now().isoformat()
    query = str(grouping.get("query") or "")
    valid_ids = {str(d.get("id")) for d in documents if d.get("id")}

    if provider is None:
        provider = get_llm_provider()

    if not documents:
        return {
            "status": "insufficient_evidence",
            "model": None,
            "message": "No retrieved documents in this run, so synthesis is impossible.",
            "sections": {
                "executive_summary": "",
                "key_findings": [],
                "techniques_identified": [],
                "institutions_and_sources": [],
                "limitations": "No documents were retrieved for this run.",
                "insufficient_evidence": True,
            },
            "citation_validation": {"kept": 0, "dropped": []},
            "generated_at": generated_at,
        }

    if provider is None:
        return {
            "status": "provider_unavailable",
            "model": None,
            "message": "LLM provider is not configured or failed to initialise.",
            "sections": None,
            "citation_validation": {"kept": 0, "dropped": []},
            "generated_at": generated_at,
        }

    context = build_evidence_context(documents)
    system_prompt, user_prompt = build_synthesis_prompts(query, context)

    raw_text: str | None = None
    model_name: str | None = None
    last_error: str | None = None

    for attempt in range(2):  # once + one retry; no loops beyond that
        try:
            completion: Completion = provider.complete(
                system=system_prompt,
                user=user_prompt if attempt == 0 else user_prompt + STRICT_RETRY_SUFFIX,
                max_tokens=1200,
            )
        except LLMError as exc:
            last_error = str(exc)
            break
        raw_text = completion.text
        model_name = completion.model
        parsed = _extract_json(raw_text)
        if parsed is not None:
            sections_raw = _normalise_sections(parsed)
            sections, validation = _validate_synthesis_citations(sections_raw, valid_ids)
            sections = _finalize_sections_flags(sections)
            if sections.get("insufficient_evidence"):
                status = "insufficient_evidence"
            elif not (
                sections.get("key_findings")
                or sections.get("techniques_identified")
                or sections.get("institutions_and_sources")
                or sections.get("executive_summary")
            ):
                status = "insufficient_evidence"
                sections["insufficient_evidence"] = True
            else:
                status = "synthesized"
            return {
                "status": status,
                "model": model_name,
                "sections": sections,
                "citation_validation": validation,
                "generated_at": generated_at,
            }

    if last_error is not None and raw_text is None:
        return {
            "status": "provider_unavailable",
            "model": model_name,
            "message": f"AI provider error: {last_error}",
            "sections": None,
            "citation_validation": {"kept": 0, "dropped": []},
            "generated_at": generated_at,
        }

    return {
        "status": "unparsable_model_output",
        "model": model_name,
        "message": "Model output was not valid JSON after one retry.",
        "raw": raw_text or "",
        "sections": None,
        "citation_validation": {"kept": 0, "dropped": []},
        "generated_at": generated_at,
    }


STRICT_RETRY_SUFFIX = (
    "\n\nYour previous reply was not a single valid JSON object. "
    "Reply again with ONLY the JSON object (no markdown, no prose)."
)


def persist_synthesis(run_id: str, synthesis: dict[str, Any]) -> dict[str, Any]:
    """Attach (or overwrite) the synthesis key on the run pointer file."""
    pointer = load_run(run_id)
    pointer["synthesis"] = synthesis
    save_run(pointer)
    return pointer


def load_synthesis(run_id: str) -> dict[str, Any] | None:
    pointer = load_run(run_id)
    synth = pointer.get("synthesis")
    if isinstance(synth, dict):
        return synth
    return None
