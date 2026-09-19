"""Assistant API: grounded Q&A with validated citations, honest fallbacks."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.services.rag import assistant as assistant_service
from app.services.rag.llm import get_provider

router = APIRouter()


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


def _serialize(result: assistant_service.AssistantResult) -> dict[str, Any]:
    return {
        "status": result.status,
        "answer": result.answer,
        "message": result.message,
        "citations": result.citations,
        "evidence": [
            {
                "document_id": str(e.document_id),
                "title": e.title,
                "source_url": e.source_url,
                "snippet": e.snippet,
                "publication_date": e.publication_date,
                "source_name": e.source_name,
            }
            for e in result.evidence
        ],
        "model": result.model,
        "latency_ms": result.latency_ms,
    }


@router.post("/assistant/ask")
def ask(payload: AskRequest, session: Session = Depends(get_session)) -> dict[str, Any]:
    """Grounded answer over ingested records, or an honest fallback.

    Always returns HTTP 200 with a status field: 'answered',
    'insufficient_evidence', 'ai_unavailable', or 'error'. The AI layer is
    optional by design - failures here never break the rest of the app.
    """
    result = assistant_service.ask(
        session, payload.question, provider=get_provider()
    )
    return _serialize(result)
