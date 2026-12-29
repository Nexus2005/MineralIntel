"""Intelligence Lab endpoints: run an analysis, list sessions, reopen a report.

The AI layer is optional by design. A session completes and persists without it,
and the ``status`` field says which of four things happened:

``completed``              prose was written, grounded in the retrieved records
``insufficient_evidence``  the corpus returned nothing for this scope
``ai_unavailable``         the records were retrieved but no model ran
``failed``                 the run itself could not complete

The endpoint never returns a session that claims more than its evidence supports,
and it never starts anything in the background: a run finishes inside the request
that asked for it.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.repositories import research as research_repo
from app.schemas.research import ResearchRequest
from app.services.rag.llm import get_provider

router = APIRouter(tags=["research"])


@router.post("/research/sessions")
def create_session(
    payload: ResearchRequest, session: Session = Depends(get_session)
) -> dict[str, Any]:
    """Run one user-triggered analysis and persist it.

    Fails only if the database write itself fails; a missing model or an empty
    corpus is reported through ``status`` instead of an error code, because both
    are legitimate outcomes the UI must be able to explain.
    """
    filters = payload.filters.model_dump()
    if not payload.use_ai:
        provider = None
    else:
        provider = get_provider()

    record = research_repo.run_session(
        session,
        question=payload.question.strip(),
        filters=filters,
        analysis_mode=payload.analysis_mode,
        max_records=payload.max_records,
        provider=provider,
        use_ai=payload.use_ai,
    )
    return research_repo.serialize_session(session, record)


@router.get("/research/sessions")
def list_sessions(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: str | None = Query(
        default=None,
        pattern="^(completed|insufficient_evidence|ai_unavailable|failed)$",
    ),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Session history, newest first, with a true total."""
    return research_repo.list_sessions(session, limit=limit, offset=offset, status=status)


@router.get("/research/sessions/{session_id}")
def session_detail(
    session_id: uuid.UUID, session: Session = Depends(get_session)
) -> dict[str, Any]:
    """Reopen a past analysis.

    Reads the frozen evidence rows and the stored sections, so the report shows
    what was actually retrieved at the time rather than a fresh search that could
    disagree with the prose.
    """
    record = research_repo.get_session(session, session_id)
    if record is None:
        raise HTTPException(status_code=404, detail="research session not found")
    return research_repo.serialize_session(session, record)


@router.delete("/research/sessions/{session_id}")
def delete_session(
    session_id: uuid.UUID, session: Session = Depends(get_session)
) -> dict[str, Any]:
    record = research_repo.get_session(session, session_id)
    if record is None:
        raise HTTPException(status_code=404, detail="research session not found")
    research_repo.delete_session(session, record)
    return {"deleted": True, "id": str(session_id)}
