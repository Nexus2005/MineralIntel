"""Intelligence Lab: retrieval, grounded synthesis, and session persistence.

A research session is *user-triggered*. Nothing in this module runs on a timer
and there is no queue behind it, so a session cannot claim to be continuously
watching a topic.

Two things the module is careful about:

* The retrieved set is frozen into ``research_evidence`` at run time. A reopened
  report reads those rows, never a fresh search, so the prose on screen and the
  records it cites cannot drift apart later.
* The status distinguishes outcomes that look similar but are not: an empty
  corpus answer (``insufficient_evidence``), a missing model
  (``ai_unavailable``, which still returns the evidence set), and a genuine
  failure (``failed``). "The corpus does not cover this" is never reported as if
  it were an AI outage, or the other way round.
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Document, DocumentEntity, Entity, ResearchEvidence, ResearchSession, Source
from app.repositories.analytics import document_excerpt, record_card
from app.services.rag.assistant import _candidate_queries as candidate_queries
from app.services.rag.llm import LLMError, LLMProvider

DEFAULT_MAX_RECORDS = 25
SNIPPET_CHARS = 700

# Deterministic section keys. These are always produced, with or without a model,
# because they are measured rather than written.
SCOPE_SECTION = "scope"
EVIDENCE_SECTION = "evidence_base"
ACTIVITY_SECTION = "activity_by_year"
LIMITS_SECTION = "limits"

AI_SUMMARY_SECTION = "summary"
AI_FINDINGS_SECTION = "findings"
AI_THIN_SECTION = "thin_evidence"

SYNTHESIS_SYSTEM_PROMPT = (
    "You are MineralIntel's research synthesiser for India's critical-minerals "
    "ecosystem. You are given a set of indexed records and must write an analyst "
    "briefing. Rules you must follow:\n"
    "1. Use ONLY the records provided. Never invent patents, projects, "
    "institutions, figures or scientific conclusions.\n"
    "2. Organise the briefing into exactly these sections, each introduced by its "
    "literal heading on its own line:\n"
    "## Summary\n## What the evidence shows\n## Where the evidence is thin\n"
    "3. Cite claims with the record's bracketed token, copied verbatim, e.g. "
    "[doc:123e4567-e89b-...].\n"
    "4. In 'Where the evidence is thin', state explicitly what the provided "
    "records do not establish. If they settle nothing on a point, say so.\n"
    "5. Be concise and factual; separate what the records state from any "
    "interpretation."
)


def _filters_payload(filters: dict[str, Any]) -> dict[str, Any]:
    """Echo of the applied scope, in the shape the frontend already types."""
    return {
        "mineral": None,
        "mineral_id": filters.get("mineral_id"),
        "technology": None,
        "technology_id": filters.get("technology_id"),
        "organisation": None,
        "organisation_id": filters.get("organisation_id"),
        "document_type": filters.get("document_type"),
        "source": filters.get("source"),
        "year_from": filters.get("year_from"),
        "year_to": filters.get("year_to"),
        "group_by": "document_type",
    }


def _names_for_filters(session: Session, filters: dict[str, Any]) -> dict[str, Any]:
    """Attach entity names to the echoed filters so the UI can caption its scope."""
    payload = _filters_payload(filters)
    for key, name_key in (
        ("mineral_id", "mineral"),
        ("technology_id", "technology"),
        ("organisation_id", "organisation"),
    ):
        raw = filters.get(key)
        if not raw:
            continue
        try:
            entity = session.get(Entity, uuid.UUID(str(raw)))
        except (ValueError, TypeError):
            entity = None
        if entity is not None:
            payload[name_key] = entity.canonical_name
    return payload


def _scope_conditions(filters: dict[str, Any]) -> list[Any]:
    """Build the same scope predicates the analysis screens use."""
    from app.repositories.analytics import document_scope_conditions, uuid_or_none

    return document_scope_conditions(
        mineral_id=uuid_or_none(filters.get("mineral_id")),
        technology_id=uuid_or_none(filters.get("technology_id")),
        organisation_id=uuid_or_none(filters.get("organisation_id")),
        document_type=filters.get("document_type"),
        source=filters.get("source"),
        year_from=filters.get("year_from"),
        year_to=filters.get("year_to"),
    )


def retrieve_evidence(
    session: Session,
    *,
    question: str,
    filters: dict[str, Any],
    max_records: int = DEFAULT_MAX_RECORDS,
) -> list[dict[str, Any]]:
    """Ranked records inside the requested scope, with the relevance score kept.

    Ranking is PostgreSQL ``ts_rank`` over the generated ``search_vector``. When
    a query returns nothing the retrieval is retried with progressively relaxed
    term sets — the same ladder the assistant uses — so a long question does not
    silently produce an empty briefing.
    """
    conditions = _scope_conditions(filters)

    for attempt in candidate_queries(question) or [question]:
        match = func.websearch_to_tsquery("english", attempt)
        ranked = func.ts_rank(Document.search_vector, match)
        rows = session.execute(
            select(Document, ranked.label("rank"))
            .join(Source, Document.source_id == Source.id)
            .where(*conditions, Document.search_vector.op("@@")(match))
            .order_by(ranked.desc(), Document.publication_date.desc().nullslast())
            .limit(max_records)
        ).all()
        if rows:
            return [
                {
                    "document": document,
                    "rank": index,
                    "score": float(score or 0.0),
                    "snippet": document_excerpt(document, width=SNIPPET_CHARS),
                    "matched_query": attempt,
                }
                for index, (document, score) in enumerate(rows, start=1)
            ]

    # No lexical match: fall back to the scope itself so the briefing can still
    # state what the corpus holds, clearly labelled as an unscored browse list.
    from app.repositories.analytics import scoped_documents

    documents = scoped_documents(session, conditions=conditions, limit=max_records)
    return [
        {
            "document": document,
            "rank": index,
            "score": None,
            "snippet": document_excerpt(document, width=SNIPPET_CHARS),
            "matched_query": None,
        }
        for index, document in enumerate(documents, start=1)
    ]


def _activity_by_year(session: Session, *, document_ids: list[uuid.UUID]) -> dict[int, int]:
    from sqlalchemy import Integer, cast

    year = cast(func.extract("year", Document.publication_date), Integer)
    rows = session.execute(
        select(year, func.count())
        .where(Document.id.in_(document_ids), Document.publication_date.is_not(None))
        .group_by(year)
        .order_by(year)
    ).all()
    return {int(y): int(c) for y, c in rows}


def _deterministic_sections(
    session: Session,
    *,
    question: str,
    filters: dict[str, Any],
    evidence: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """The measured blocks of the report: always present, never model-written."""
    document_ids = [item["document"].id for item in evidence]
    years = _activity_by_year(session, document_ids=document_ids)
    scope_bits = [
        f"{key}={value}"
        for key, value in _names_for_filters(session, filters).items()
        if value not in (None, "", "document_type") and key not in {"group_by"}
    ]
    dated = sum(years.values())
    undated = len(document_ids) - dated
    year_span = (
        f"{min(years)}-{max(years)}" if years else "no dated records in scope"
    )

    sections = [
        {
            "key": SCOPE_SECTION,
            "heading": "Scope of this analysis",
            "body": (
                f"Question: {question}\n"
                f"Applied filters: {', '.join(scope_bits) if scope_bits else 'none — whole corpus'}\n"
                f"Retrieved records: {len(document_ids)} (frozen into this session)"
            ),
            "generated": False,
            "grounded_in": f"{len(document_ids)} retrieved record(s)",
        },
        {
            "key": EVIDENCE_SECTION,
            "heading": "Evidence base",
            "body": "\n".join(
                f"{item['rank']}. {item['document'].title} — "
                f"{item['document'].source.name}"
                + (
                    f", {item['document'].publication_date.isoformat()}"
                    if item["document"].publication_date
                    else ", no publication date"
                )
                + (f" (relevance {item['score']:.3f})" if item["score"] is not None else "")
                for item in evidence
            )
            or "No indexed record matched this question inside the selected scope.",
            "generated": False,
            "grounded_in": f"{len(document_ids)} retrieved record(s)",
        },
        {
            "key": ACTIVITY_SECTION,
            "heading": "Activity by publication year",
            "body": (
                "\n".join(f"{year}: {count} record(s)" for year, count in years.items())
                + (
                    f"\n{undated} retrieved record(s) carry no publication date and are "
                    "therefore excluded from this year breakdown."
                    if undated
                    else ""
                )
            ).strip()
            or "None of the retrieved records carry a publication date.",
            "generated": False,
            "grounded_in": f"observed range {year_span}",
        },
        {
            "key": LIMITS_SECTION,
            "heading": "Coverage limits of this result",
            "body": (
                "This briefing describes the records indexed by this platform that matched "
                "the question. It is not a systematic review, and the absence of a topic "
                "here means the indexed corpus did not surface it, not that no work exists."
            ),
            "generated": False,
            "grounded_in": "platform coverage",
        },
    ]
    return sections


AI_HEADINGS = {
    "Summary": (AI_SUMMARY_SECTION, "Summary"),
    "What the evidence shows": (AI_FINDINGS_SECTION, "What the evidence shows"),
    "Where the evidence is thin": (AI_THIN_SECTION, "Where the evidence is thin"),
}


def parse_synthesis(text: str) -> tuple[str | None, list[dict[str, Any]]]:
    """Split a model reply into the three sections it was asked to produce.

    Anything before the first heading becomes the summary. If the model ignores
    the format, the whole reply is kept as a single clearly-labelled block rather
    than being silently dropped or split at a guess.
    """
    if not text.strip():
        return None, []

    blocks: list[tuple[str, list[str]]] = []
    current_heading: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            current_heading = stripped[3:].strip()
            blocks.append((current_heading, []))
            continue
        if blocks:
            blocks[-1][1].append(line)
        elif stripped:
            blocks.append(("__preamble__", [line]))

    if not blocks:
        return None, []

    summary: str | None = None
    sections: list[dict[str, Any]] = []
    for heading, lines in blocks:
        body = "\n".join(lines).strip()
        if heading == "__preamble__":
            summary = body or None
            continue
        key, canonical = AI_HEADINGS.get(heading, (heading.casefold().replace(" ", "_"), heading))
        if key == AI_SUMMARY_SECTION:
            summary = body or summary
            continue
        sections.append(
            {
                "key": key,
                "heading": canonical,
                "body": body,
                "generated": True,
                "grounded_in": "retrieved records (model-written prose)",
            }
        )
    return summary, sections


def _synthesise(
    provider: LLMProvider,
    *,
    question: str,
    evidence: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]], str | None, int]:
    """Run one completion and split it. Returns (summary, sections, model, latency)."""
    context = "\n\n---\n\n".join(
        f"[doc:{item['document'].id}] {item['document'].title}\n"
        f"source: {item['document'].source.name} | published: "
        f"{item['document'].publication_date.isoformat() if item['document'].publication_date else 'unknown'}"
        f" | url: {item['document'].source_url or 'none'}\n{item['snippet']}"
        for item in evidence
    )
    user_prompt = (
        f"Question: {question}\n\n"
        f"Indexed records (each begins with its [doc:...] citation token — copy those "
        f"tokens verbatim when you cite):\n\n{context}\n\n"
        "Write the briefing following the system rules."
    )
    started = time.perf_counter()
    completion = provider.complete(
        system=SYNTHESIS_SYSTEM_PROMPT, user=user_prompt, max_tokens=1200
    )
    latency_ms = int((time.perf_counter() - started) * 1000)
    summary, sections = parse_synthesis(completion.text or "")
    return summary, sections, completion.model, latency_ms


def _gap_candidates(
    session: Session, *, filters: dict[str, Any], analysis_mode: str
) -> list[dict[str, Any]]:
    """Sparse combinations inside the requested scope, when the mode asks for them.

    A gap scan or an entity-filtered session reports combinations; a general
    evidence review does not, so the report never pads itself with unrelated
    analysis.
    """
    from app.repositories.analytics import uuid_or_none
    from app.repositories.gaps import sparse_combinations

    mineral_id = uuid_or_none(filters.get("mineral_id"))
    technology_id = uuid_or_none(filters.get("technology_id"))
    if analysis_mode != "gap_scan" and mineral_id is None and technology_id is None:
        return []

    candidates = sparse_combinations(
        session,
        limit=5,
        mineral_entity_id=mineral_id,
        technology_entity_id=technology_id,
    )
    return [
        {
            "id": candidate["id"],
            "mineral_name": candidate["mineral_name"],
            "technology_name": candidate["technology_name"],
            "record_count": candidate["record_count"],
            "coverage_ratio": candidate["coverage_ratio"],
            "opportunity_score": candidate["opportunity_score"],
            "statement": candidate["statement"],
            "rationale": candidate["rationale"],
        }
        for candidate in candidates
    ]


def run_session(
    session: Session,
    *,
    question: str,
    filters: dict[str, Any],
    analysis_mode: str = "evidence_review",
    max_records: int = DEFAULT_MAX_RECORDS,
    provider: LLMProvider | None = None,
    use_ai: bool = True,
) -> ResearchSession:
    """Retrieve, synthesise, and persist one user-triggered research session.

    The session row is written even when the AI layer is unavailable, because the
    retrieved records and the measured sections are the deliverable; the status
    records which of the two happened.
    """
    evidence = retrieve_evidence(
        session, question=question, filters=filters, max_records=max_records
    )
    messages: list[str] = []
    coverage: list[str] = []

    if not evidence:
        messages.append(
            "No indexed record matched this question inside the selected scope, so no "
            "grounded synthesis was attempted."
        )
        coverage.append(
            "The corpus contains no matching record for this scope. That is a statement "
            "about indexed coverage, not about the state of research or filing."
        )

    sections = _deterministic_sections(
        session, question=question, filters=filters, evidence=evidence
    )
    summary: str | None = None
    status = "completed"
    model_name: str | None = None
    latency_ms: int | None = None
    ai_used = False
    error_message: str | None = None

    if not evidence:
        status = "insufficient_evidence"
    elif not use_ai:
        messages.append(
            "AI synthesis was switched off for this session, so the briefing contains the "
            "evidence set and the measured summary sections only."
        )
    elif provider is None:
        status = "ai_unavailable"
        messages.append(
            "No AI provider is configured, so no written synthesis was produced. The "
            "retrieved records and measured sections are complete and unaffected."
        )
    else:
        try:
            summary, ai_sections, model_name, latency_ms = _synthesise(
                provider, question=question, evidence=evidence
            )
            sections = sections + ai_sections
            ai_used = bool(ai_sections or summary)
            if not ai_used:
                messages.append(
                    "The AI provider returned no usable text, so only the measured "
                    "sections are shown."
                )
        except LLMError as exc:
            status = "ai_unavailable"
            error_message = str(exc)
            messages.append(
                f"The AI provider could not be reached ({exc}). The retrieved records and "
                "measured sections are complete and unaffected."
            )

    gaps = _gap_candidates(session, filters=filters, analysis_mode=analysis_mode)

    record = ResearchSession(
        question=question,
        analysis_mode=analysis_mode,
        filters=_filters_payload(filters),
        status=status,
        summary=summary,
        sections=sections,
        model=model_name,
        latency_ms=latency_ms,
        evidence_count=len(evidence),
        ai_used=ai_used,
        error_message=error_message,
    )
    session.add(record)
    session.flush()

    for item in evidence:
        document = item["document"]
        session.add(
            ResearchEvidence(
                session_id=record.id,
                document_id=document.id,
                rank=item["rank"],
                title=document.title or "(untitled)",
                source_name=document.source.name,
                source_url=document.source_url,
                publication_date=document.publication_date,
                snippet=item["snippet"],
                score=item["score"],
            )
        )

    session.commit()
    session.refresh(record)
    # Carried on the instance for serialisation in the same request; the values
    # are derived from persisted rows, never recomputed later.
    record.messages_snapshot = messages
    record.coverage_snapshot = coverage
    record.gaps_snapshot = gaps
    return record


def _record_cards(session: Session, record: ResearchSession) -> list[dict[str, Any]]:
    """The frozen evidence set, rendered as record cards.

    Read from ``research_evidence`` (not from a live search) so a reopened report
    cites exactly what the original run retrieved.
    """
    rows = list(
        session.scalars(
            select(ResearchEvidence)
            .where(ResearchEvidence.session_id == record.id)
            .order_by(ResearchEvidence.rank)
        ).all()
    )
    document_ids = [row.document_id for row in rows if row.document_id is not None]
    documents = (
        {
            document.id: document
            for document in session.scalars(
                select(Document).where(Document.id.in_(document_ids))
            ).unique()
        }
        if document_ids
        else {}
    )

    cards: list[dict[str, Any]] = []
    for row in rows:
        document = documents.get(row.document_id) if row.document_id else None
        if document is not None:
            cards.append(record_card(document))
            continue
        # The record was deleted after the session ran (document_id is SET NULL).
        # The denormalised row still states what was retrieved, so the report keeps
        # its citation instead of quietly losing a source.
        cards.append(
            {
                "id": str(row.id),
                "document_type": "unknown",
                "title": row.title,
                "abstract": row.snippet,
                "publication_date": (
                    row.publication_date.isoformat() if row.publication_date else None
                ),
                "source_url": row.source_url,
                "doi": None,
                "patent_number": None,
                "processing_status": "deleted_from_corpus",
                "source": {
                    "id": "unavailable",
                    "name": row.source_name or "unavailable",
                    "source_type": "unknown",
                },
            }
        )
    return cards


def _evidence_spans(session: Session, record: ResearchSession) -> list[dict[str, Any]]:
    """Verbatim spans underpinning the retrieved records, straight from the links.

    Only links that actually carry a span are returned: a mention without
    supporting text is not evidence and is not presented as such.
    """
    document_ids = [
        row.document_id
        for row in session.scalars(
            select(ResearchEvidence).where(ResearchEvidence.session_id == record.id)
        ).all()
        if row.document_id is not None
    ]
    if not document_ids:
        return []

    rows = session.execute(
        select(
            DocumentEntity.document_id,
            Document.title,
            Document.publication_date,
            DocumentEntity.mention_type,
            DocumentEntity.extraction_method,
            DocumentEntity.confidence,
            DocumentEntity.review_status,
            DocumentEntity.evidence_text,
            DocumentEntity.evidence_location,
            Entity.canonical_name,
        )
        .join(Document, Document.id == DocumentEntity.document_id)
        .join(Entity, Entity.id == DocumentEntity.entity_id)
        .where(
            DocumentEntity.document_id.in_(document_ids),
            DocumentEntity.evidence_text.is_not(None),
        )
        .order_by(DocumentEntity.document_id)
        .limit(60)
    ).all()

    spans: list[dict[str, Any]] = []
    for (
        document_id,
        title,
        publication_date,
        mention_type,
        extraction_method,
        confidence,
        review_status,
        evidence_text,
        evidence_location,
        entity_name,
    ) in rows:
        spans.append(
            {
                "document_id": str(document_id),
                "title": f"{entity_name} — {title}",
                "publication_date": publication_date.isoformat() if publication_date else None,
                "mention_type": mention_type,
                "extraction_method": extraction_method,
                "confidence": float(confidence) if confidence is not None else None,
                "review_status": review_status,
                "evidence_text": evidence_text,
                "evidence_location": evidence_location,
                "excerpt": evidence_text,
                "evidence_url": None,
            }
        )
    return spans


def serialize_session(session: Session, record: ResearchSession) -> dict[str, Any]:
    """A persisted session as the API returns it, including its frozen evidence."""
    return {
        "id": str(record.id),
        "question": record.question,
        "status": record.status,
        "created_at": record.created_at.isoformat(),
        "evidence_count": record.evidence_count,
        "model": record.model,
        "latency_ms": record.latency_ms,
        "analysis_mode": record.analysis_mode,
        "filters": record.filters or {},
        "summary": record.summary,
        "sections": list(record.sections or []),
        "records": _record_cards(session, record),
        "evidence": _evidence_spans(session, record),
        "gaps": list(getattr(record, "gaps_snapshot", []) or []),
        "messages": list(getattr(record, "messages_snapshot", []) or []),
        "coverage": list(getattr(record, "coverage_snapshot", []) or []),
        "ai_used": record.ai_used,
        "scheduling_active": False,
        "report_available": True,
    }


def list_sessions(
    session: Session, *, limit: int = 20, offset: int = 0, status: str | None = None
) -> dict[str, Any]:
    """Session history, newest first, with a true total for pagination."""
    count_stmt = select(func.count()).select_from(ResearchSession)
    stmt = select(ResearchSession).order_by(ResearchSession.created_at.desc())
    if status:
        count_stmt = count_stmt.where(ResearchSession.status == status)
        stmt = stmt.where(ResearchSession.status == status)
    total = int(session.scalar(count_stmt) or 0)
    rows = list(session.scalars(stmt.limit(limit).offset(offset)).all())
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [
            {
                "id": str(record.id),
                "question": record.question,
                "status": record.status,
                "created_at": record.created_at.isoformat(),
                "evidence_count": record.evidence_count,
                "model": record.model,
                "latency_ms": record.latency_ms,
                "analysis_mode": record.analysis_mode,
                "filters": record.filters or {},
            }
            for record in rows
        ],
    }


def get_session(session: Session, session_id: uuid.UUID) -> ResearchSession | None:
    return session.get(ResearchSession, session_id)


def delete_session(session: Session, record: ResearchSession) -> None:
    session.delete(record)
    session.commit()




