"""Grounded assistant: retrieve first, then generate with validated citations.

Pipeline (Master Contract §5):
  1. Retrieve top-K documents via PostgreSQL FTS for the user's question.
  2. Build a bounded evidence context with real record IDs + URLs.
  3. Ask the LLM to answer ONLY from that context, citing record IDs.
  4. Validate every cited ID exists in the retrieved set; strip invalid ones.
  5. If the provider is unavailable/unconfigured, return the documented
     ai_unavailable fallback. Never fabricate patents, projects, or numbers.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.repositories import search as search_repo
from app.services.rag.llm import Completion, LLMError, LLMProvider

# Group 1 must be ONLY the hex UUID — "doc:" is matched literally, never captured,
# so uuid.UUID() can parse the citation id.
CITATION_PATTERN = re.compile(r"\[doc:([0-9a-fA-F-]{36})\]")

# Retrieval relaxation: websearch_to_tsquery ANDs every term, so a full
# natural-language question ("What X methods appear in the indexed records?")
# matches nothing — filler words are not in the documents. We try progressively
# looser FTS queries until something is retrieved, keeping ranking quality high
# for the first variant that hits. Pure PostgreSQL FTS; no extra infrastructure.
_STOPWORDS = {
    "what", "which", "who", "whom", "whose", "when", "where", "why", "how",
    "is", "are", "was", "were", "be", "been", "being", "do", "does", "did",
    "the", "a", "an", "of", "in", "on", "for", "to", "with", "by", "from",
    "and", "or", "not", "any", "some", "all", "can", "could", "should",
    "would", "may", "might", "will", "shall", "there", "their", "this",
    "that", "these", "those", "it", "its", "as", "at", "into", "about",
    "appear", "appears", "indexed", "index", "record", "records", "database",
    "list", "tell", "show", "give", "please", "many", "much", "used", "using",
    "methods", "method", "types", "kind", "kinds", "exist", "available",
}


def _candidate_queries(question: str) -> list[str]:
    """Progressively relaxed FTS queries: exact → content words → OR-expanded."""
    content = [
        w for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9-]*", question.lower())
        if w not in _STOPWORDS and len(w) > 2
    ]
    candidates = [question]
    if content:
        joined = " ".join(content)
        if joined.lower() != question.lower():
            candidates.append(joined)
        or_expanded = " OR ".join(content[:8])
        if or_expanded not in candidates:
            candidates.append(or_expanded)
    return candidates

FALLBACK_AI_UNAVAILABLE_MESSAGE = (
    "The AI layer is not reachable right now. Search, records, and the "
    "evidence graph remain fully available without it."
)


@dataclass
class Evidence:
    document_id: uuid.UUID
    title: str
    source_url: str | None
    snippet: str
    publication_date: str | None
    source_name: str


@dataclass
class AssistantResult:
    status: str  # answered | insufficient_evidence | ai_unavailable | error
    answer: str | None = None
    citations: list[dict[str, Any]] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    model: str | None = None
    latency_ms: int | None = None
    message: str | None = None


def _build_context(evidence: list[Evidence]) -> str:
    # IDs MUST be shown exactly in the citable [doc:<uuid>] form: models copy the
    # format they are shown, so demonstrating a different one (bare ids) reliably
    # produces zero valid citations.
    blocks = [
        f"[doc:{e.document_id}] {e.title}\n"
        f"source: {e.source_name} | published: {e.publication_date or 'unknown'} "
        f"| url: {e.source_url or 'none'}\n{e.snippet}"
        for e in evidence
    ]
    return "\n\n---\n\n".join(blocks)


def build_prompts(question: str, evidence: list[Evidence]) -> tuple[str, str]:
    """System + user prompt builders, module-level for testability."""
    system_prompt = (
        "You are MineralIntel's evidence assistant for India's critical-minerals "
        "ecosystem. Rules you must follow:\n"
        "1. Use ONLY the evidence records provided. Never invent patents, "
        "institutions, projects, statistics, or scientific conclusions.\n"
        "2. Cite every factual claim by copying the bracketed record token "
        "verbatim, e.g. [doc:123e4567-e89b-...]. Each record below begins with "
        "its token.\n"
        "3. If the evidence does not contain the answer, say exactly: "
        "\"Insufficient evidence in the indexed records to answer this.\"\n"
        "4. Keep the answer under 250 words, factual, and clearly separate what "
        "the records state from any interpretation."
    )
    user_prompt = (
        f"Question: {question}\n\n"
        f"Evidence records (each starts with its [doc:...] citation token — copy "
        f"those tokens verbatim into your answer):\n\n{_build_context(evidence)}\n\n"
        "Answer following the system rules."
    )
    return system_prompt, user_prompt


def _try_parse_uuid(raw: str) -> uuid.UUID | None:
    """The citation regex matches 36 chars of [hex-], which is not always a valid
    UUID shape (e.g. 36 letters, no hyphens). A malformed model citation must be
    dropped, never allowed to crash the endpoint."""
    try:
        return uuid.UUID(raw)
    except (ValueError, TypeError):
        return None


def _validate_citations(
    answer: str, evidence_by_id: dict[uuid.UUID, Evidence]
) -> tuple[str, list[dict[str, Any]], bool]:
    """Keep only citations referencing retrieved records; drop fabricated ones.

    Returns (cleaned_answer, citations, had_invalid_citations).
    """
    found = CITATION_PATTERN.findall(answer)
    citations: list[dict[str, Any]] = []
    seen: set[uuid.UUID] = set()
    for raw_id in found:
        document_id = _try_parse_uuid(raw_id)
        if document_id is None or document_id in seen:
            continue
        seen.add(document_id)
        evidence = evidence_by_id.get(document_id)
        if evidence is None:
            continue  # fabricated reference: dropped
        # Tolerate both Evidence objects and plain dicts (tests pass simple dicts).
        citations.append(
            {
                "document_id": str(document_id),
                "title": getattr(evidence, "title", None)
                or (evidence.get("title") if isinstance(evidence, dict) else None),
                "source_url": getattr(evidence, "source_url", None)
                or (evidence.get("source_url") if isinstance(evidence, dict) else None),
                "source_name": getattr(evidence, "source_name", None)
                or (evidence.get("source_name") if isinstance(evidence, dict) else None),
            }
        )
    cleaned = CITATION_PATTERN.sub(
        lambda m: m.group(0)
        if (parsed := _try_parse_uuid(m.group(1))) in evidence_by_id
        else "",
        answer,
    )
    had_invalid = len(found) > len(citations)
    return cleaned, citations, had_invalid


def ask(
    session: Session,
    question: str,
    *,
    provider: LLMProvider | None,
    top_k: int = 5,
) -> AssistantResult:
    """Grounded Q&A over ingested records. Degrades honestly at every step."""
    question = (question or "").strip()
    if not question:
        return AssistantResult(status="error", message="Question must not be empty.")
    if len(question) > 500:
        return AssistantResult(status="error", message="Question too long (max 500 chars).")

    result: dict[str, Any] | None = None
    for candidate in _candidate_queries(question):
        result = search_repo.search_documents(session, query=candidate, limit=top_k, offset=0)
        if result["items"]:
            break
    documents = (result or {}).get("items", [])
    if not documents:
        return AssistantResult(
            status="insufficient_evidence",
            message="No ingested records match this question, so no grounded answer is possible.",
        )

    evidence: list[Evidence] = []
    evidence_by_id: dict[uuid.UUID, Evidence] = {}
    for document in documents:
        snippet = (document.abstract or document.title or "").strip()
        if len(snippet) > 700:
            snippet = snippet[:700] + "…"
        item = Evidence(
            document_id=document.id,
            title=document.title or "(untitled)",
            source_url=document.source_url,
            snippet=snippet,
            publication_date=(
                document.publication_date.isoformat() if document.publication_date else None
            ),
            source_name=document.source.name,
        )
        evidence.append(item)
        evidence_by_id[document.id] = item

    if provider is None:
        return AssistantResult(
            status="ai_unavailable",
            message=FALLBACK_AI_UNAVAILABLE_MESSAGE,
            evidence=evidence,
        )

    system_prompt, user_prompt = build_prompts(question, evidence)

    try:
        completion: Completion = provider.complete(
            system=system_prompt, user=user_prompt, max_tokens=800
        )
    except LLMError as exc:
        # Include the provider's own detail: honest diagnostics without leaking
        # anything sensitive (no keys are ever embedded in error strings).
        return AssistantResult(
            status="ai_unavailable",
            message=f"AI provider error: {exc}",
            evidence=evidence,
        )

    cleaned, citations, had_invalid = _validate_citations(completion.text, evidence_by_id)
    if had_invalid:
        cleaned += (
            "\n\nNote: one or more cited references were not in the retrieved "
            "evidence set and were removed."
        )
    status = "answered" if citations else "insufficient_evidence"
    if status == "insufficient_evidence":
        cleaned = (
            "Insufficient evidence in the indexed records to answer this with "
            "citations. Records retrieved for review are listed below."
        )
    return AssistantResult(
        status=status,
        answer=cleaned,
        citations=citations,
        evidence=evidence,
        model=completion.model,
        latency_ms=completion.latency_ms,
    )
