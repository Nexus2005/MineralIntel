"""RAG assistant tests: citation validation + honest degradation paths.

The LLM is always faked here (no network): a StubProvider with scripted
completions exercises the grounding logic deterministically.
"""

from __future__ import annotations

import uuid

import pytest

from app.services.rag import assistant as assistant_mod
from app.services.rag.llm import Completion, LLMProvider, LLMUnavailableError


class StubProvider(LLMProvider):
    name = "stub"

    def __init__(self, text: str | Exception) -> None:
        self.text = text

    def complete(self, *, system: str, user: str, max_tokens: int = 900) -> Completion:
        if isinstance(self.text, Exception):
            raise self.text
        return Completion(text=self.text, model="stub-model", latency_ms=1)


REAL_ID_A = None  # filled by fixture at runtime


@pytest.fixture()
def real_ids(monkeypatch):
    """Two fake retrieved documents so citation validation has a known set."""
    id_a, id_b = uuid.uuid4(), uuid.uuid4()

    class FakeDoc:
        pass

    def fake_search(session, query, *, limit, offset, **_):
        docs = []
        for i, (doc_id, title) in enumerate(
            [(id_a, "Lithium extraction from spodumene"), (id_b, "Cobalt recycling")]
        ):
            doc = FakeDoc()
            doc.id = doc_id
            doc.title = title
            doc.abstract = f"Abstract for {title}"
            doc.source_url = f"https://example.invalid/{i}"
            doc.publication_date = None

            class Src:
                name = "stub-source"

            doc.source = Src()
            docs.append(doc)
        return {"items": docs, "total": 2, "limit": limit, "offset": 0, "query": query}

    monkeypatch.setattr(assistant_mod.search_repo, "search_documents", fake_search)
    return id_a, id_b


def test_validate_citations_keeps_valid_and_drops_fabricated(real_ids):
    id_a, id_b = real_ids
    fabricated = uuid.uuid4()
    answer = f"Claim one [doc:{id_a}]. Claim two [doc:{fabricated}]. Claim three [doc:{id_b}]."
    evidence_by_id = {id_a: object(), id_b: object()}
    cleaned, citations, had_invalid = assistant_mod._validate_citations(
        answer, evidence_by_id  # type: ignore[arg-type]
    )
    assert f"[doc:{id_a}]" in cleaned and f"[doc:{id_b}]" in cleaned
    assert f"[doc:{fabricated}]" not in cleaned
    assert had_invalid is True
    assert {c["document_id"] for c in citations} == {str(id_a), str(id_b)}


def test_ask_without_provider_returns_honest_fallback_with_evidence(real_ids):
    result = assistant_mod.ask(None, "lithium extraction", provider=None)  # type: ignore[arg-type]
    assert result.status == "ai_unavailable"
    assert result.evidence, "retrieved evidence must still be returned for review"
    assert result.answer is None


def test_ask_with_stubbed_provider_returns_grounded_answer(real_ids):
    id_a, _ = real_ids
    provider = StubProvider(f"Lithium is extracted from spodumene [doc:{id_a}].")
    result = assistant_mod.ask(None, "how is lithium extracted", provider=provider)  # type: ignore[arg-type]
    assert result.status == "answered"
    assert result.model == "stub-model"
    assert len(result.citations) == 1
    assert result.citations[0]["document_id"] == str(id_a)
    assert "Insufficient" not in (result.answer or "")


def test_ask_strips_fabricated_citation_and_discloses(real_ids):
    id_a, _ = real_ids
    fabricated = uuid.uuid4()
    provider = StubProvider(
        f"Real claim [doc:{id_a}]. Made-up claim [doc:{fabricated}]."
    )
    result = assistant_mod.ask(None, "lithium", provider=provider)  # type: ignore[arg-type]
    assert result.status == "answered"
    assert f"[doc:{fabricated}]" not in (result.answer or "")
    assert "were not in the retrieved evidence set" in (result.answer or "")
    assert {c["document_id"] for c in result.citations} == {str(id_a)}


def test_ask_with_no_matching_records_is_insufficient_evidence(monkeypatch):
    def fake_search(session, query, *, limit, offset, **_):
        return {"items": [], "total": 0, "limit": limit, "offset": 0, "query": query}

    monkeypatch.setattr(assistant_mod.search_repo, "search_documents", fake_search)
    result = assistant_mod.ask(None, "totally unknown topic", provider=StubProvider("x"))  # type: ignore[arg-type]
    assert result.status == "insufficient_evidence"
    assert result.evidence == []


def test_ask_provider_failure_degrades_to_ai_unavailable(real_ids):
    provider = StubProvider(LLMUnavailableError("timeout"))
    result = assistant_mod.ask(None, "lithium", provider=provider)  # type: ignore[arg-type]
    assert result.status == "ai_unavailable"
    # The fallback message must carry the provider's actual reason for honesty.
    assert "timeout" in (result.message or "")
    assert result.evidence  # retrieval still worked


def test_ask_rejects_empty_and_oversized_questions(real_ids):
    assert assistant_mod.ask(None, "   ", provider=None).status == "error"  # type: ignore[arg-type]
    assert assistant_mod.ask(None, "x" * 501, provider=None).status == "error"  # type: ignore[arg-type]
