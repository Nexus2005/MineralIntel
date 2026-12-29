"""Agent routes: Intelligent Layer proxy + Phase 2–3 main-platform wizard.

Proxy routes under ``/api/v1/agent`` forward to the Intelligent Layer and stamp
``_via: intelligent_layer``. Phase 2 retrieve/runs/grouping and Phase 3
synthesize routes answer from the main platform database and JSON pointer files
under ``data/runs/``, with ``_via: main_platform``. Failures stay honest:
unreachable IL is 503 with the real transport error; malformed retrieve bodies
are 400; unknown run_ids are 404; provider outages are HTTP 200 with
status="provider_unavailable" on the synthesis body.
"""

from __future__ import annotations

import json
from typing import Any, Literal

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.db import get_session as get_db
from app.services import agent_wizard as wizard
from app.services import intelligent_layer as il

router = APIRouter(prefix="/agent", tags=["agent"])

PATTERN_STATUSES = ("pending", "verified", "rejected")


def _dumps(payload: Any) -> str:
    return json.dumps(payload)


def _ok(body: Any) -> dict[str, Any]:
    if isinstance(body, dict):
        return {**body, "_via": "intelligent_layer"}
    return {"data": body, "_via": "intelligent_layer"}


def _unreachable(exc: il.IntelligentLayerUnreachableError) -> dict[str, Any]:
    return {
        "error": {
            "code": "intelligent_layer_unreachable",
            "message": exc.message,
            "detail": exc.detail,
        }
    }


def _client_error(exc: il.IntelligentLayerClientError) -> dict[str, Any]:
    return {
        "error": {
            "code": "intelligent_layer_client_error",
            "message": exc.message,
            "detail": exc.detail,
            "upstream_status": exc.status_code,
            "upstream_body": exc.body,
        }
    }


def _server_error(exc: il.IntelligentLayerServerError) -> dict[str, Any]:
    return {
        "error": {
            "code": "intelligent_layer_server_error",
            "message": exc.message,
            "detail": exc.detail,
            "upstream_status": exc.status_code,
            "upstream_body": exc.body,
        }
    }


def _json_response(payload: dict[str, Any], status_code: int = 200) -> Response:
    return Response(
        content=_dumps(payload),
        status_code=status_code,
        media_type="application/json",
    )


async def _call(factory):
    """Run one client call, mapping typed errors to HTTP responses."""
    try:
        body = await factory()
    except il.IntelligentLayerUnreachableError as exc:
        return _json_response(_unreachable(exc), status_code=503)
    except il.IntelligentLayerClientError as exc:
        return _json_response(_client_error(exc), status_code=exc.status_code)
    except il.IntelligentLayerServerError as exc:
        return _json_response(_server_error(exc), status_code=exc.status_code)
    return _json_response(_ok(body), status_code=200)


def _normalise_status(status: str | None) -> str | None:
    """Map UI 'all'/empty to None; otherwise require a known status."""
    if status is None or status == "" or status == "all":
        return None
    if status not in PATTERN_STATUSES:
        raise il.IntelligentLayerClientError(
            f"status must be one of {', '.join(PATTERN_STATUSES)}, 'all', or omitted",
            status_code=400,
            body={
                "detail": (
                    f"status must be one of {', '.join(PATTERN_STATUSES)}, 'all', or omitted"
                )
            },
            detail=f"status must be one of {', '.join(PATTERN_STATUSES)}, 'all', or omitted",
        )
    return status


@router.get("/health")
async def agent_health():
    """Intelligent Layer /health plus a reachable boolean."""
    try:
        body = await il.health()
    except il.IntelligentLayerUnreachableError as exc:
        return _json_response(
            {
                "reachable": False,
                "error": {
                    "code": "intelligent_layer_unreachable",
                    "message": exc.message,
                    "detail": exc.detail,
                },
            },
            status_code=503,
        )
    except il.IntelligentLayerClientError as exc:
        return _json_response(_client_error(exc), status_code=exc.status_code)
    except il.IntelligentLayerServerError as exc:
        return _json_response(_server_error(exc), status_code=exc.status_code)
    if isinstance(body, dict):
        return {**body, "reachable": True, "_via": "intelligent_layer"}
    return {"reachable": True, "data": body, "_via": "intelligent_layer"}


@router.get("/version")
async def agent_version():
    return await _call(il.version)


@router.get("/patterns")
async def agent_patterns(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    try:
        normalised = _normalise_status(status)
    except il.IntelligentLayerClientError as exc:
        return _json_response(_client_error(exc), status_code=400)
    return await _call(lambda: il.list_patterns(normalised, limit, offset))


@router.get("/patterns/{pattern_id}")
async def agent_pattern(pattern_id: str):
    return await _call(lambda: il.get_pattern(pattern_id))


class PatternStatusBody(BaseModel):
    status: Literal["verified", "rejected"]


@router.patch("/patterns/{pattern_id}")
async def agent_update_pattern(pattern_id: str, payload: PatternStatusBody):
    return await _call(lambda: il.update_pattern(pattern_id, payload.status))


@router.get("/cycles")
async def agent_cycles(limit: int = Query(default=20, ge=1, le=50)):
    return await _call(lambda: il.list_cycles(limit))


@router.post("/cycles/run")
async def agent_run_cycle():
    return await _call(il.run_cycle)


@router.get("/errors")
async def agent_errors(
    run_id: str | None = Query(default=None),
    since: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
):
    return await _call(lambda: il.list_ingest_errors(run_id, since, limit))


# ---- Phase 2: retrieval, grouping, run store (main platform) ----


def _main(body: dict[str, Any], status_code: int = 200) -> Response:
    if body.get("_via") != "main_platform":
        body = {**body, "_via": "main_platform"}
    return _json_response(body, status_code=status_code)


@router.post("/retrieve")
async def agent_retrieve(
    payload: dict[str, Any] = Body(...),  # noqa: B008
    session: Session = Depends(get_db),  # noqa: B008
):
    try:
        body = wizard.validate_retrieve_payload(payload)
    except wizard.RetrieveValidationError as exc:
        return _json_response(
            {
                "error": {
                    "code": "invalid_retrieve_request",
                    "message": str(exc),
                    "detail": str(exc),
                },
                "detail": str(exc),
            },
            status_code=400,
        )
    result = wizard.retrieve_documents(session, body)
    session.commit()
    return _main(result)


@router.get("/runs")
def agent_runs(
    limit: int = Query(default=10, ge=1, le=50),
):
    items = wizard.list_runs(limit)
    return _main({"items": items, "total": len(items), "limit": limit})


@router.get("/runs/{run_id}")
def agent_run_detail(run_id: str, session: Session = Depends(get_db)):  # noqa: B008
    try:
        return _main(wizard.get_run_detail(session, run_id))
    except wizard.RunNotFoundError:
        raise HTTPException(status_code=404, detail=f"run {run_id} not found") from None


@router.get("/runs/{run_id}/grouping")
def agent_run_grouping(run_id: str, session: Session = Depends(get_db)):  # noqa: B008
    try:
        return _main(wizard.group_run(session, run_id))
    except wizard.RunNotFoundError:
        raise HTTPException(status_code=404, detail=f"run {run_id} not found") from None


@router.get("/runs/{run_id}/export")
def agent_run_export(run_id: str, session: Session = Depends(get_db)):  # noqa: B008
    try:
        return _main(wizard.export_run(session, run_id))
    except wizard.RunNotFoundError:
        raise HTTPException(status_code=404, detail=f"run {run_id} not found") from None


@router.get("/wizard-config")
async def agent_wizard_config(session: Session = Depends(get_db)):  # noqa: B008
    """Which source checkboxes have rows; historical needs the Intelligent Layer."""
    counts = wizard.document_type_counts(session)
    sources: list[dict[str, Any]] = []
    for key in ("paper", "patent", "project", "report", "dataset"):
        n = int(counts.get(key, 0))
        sources.append(
            {
                "key": key,
                "label": wizard.SOURCE_LABELS[key],
                "enabled": n > 0,
                "document_count": n,
                "reason": None if n > 0 else "No documents of this type in the platform yet.",
            }
        )

    historical_available = False
    historical_count = 0
    historical_reason = "See Agent > Patterns for historical evidence."
    try:
        patterns = await il.list_patterns(None, 1, 0)
        total = patterns.get("total") if isinstance(patterns, dict) else None
        # Patterns only exist after historical ingest; any row implies documents.
        if total is not None and int(total) > 0:
            historical_available = True
            historical_count = int(total)
            historical_reason = None
    except il.IntelligentLayerError:
        historical_reason = "Intelligent Layer unreachable; historical evidence unavailable."

    sources.append(
        {
            "key": "historical",
            "label": wizard.SOURCE_LABELS["historical"],
            "enabled": historical_available,
            "document_count": historical_count,
            "reason": historical_reason,
        }
    )
    return _main({"sources": sources, "no_synthesis_notice": wizard.NO_SYNTHESIS_NOTICE})


# ---- Phase 3: grounded synthesis over retrieved evidence ----


@router.post("/runs/{run_id}/synthesize")
async def agent_synthesize(run_id: str, session: Session = Depends(get_db)):  # noqa: B008
    """Generate (or regenerate) a cited synthesis for one run.

    Always HTTP 200 when the run exists — provider failures surface as
    status="provider_unavailable" so the UI can show them inline.
    """
    try:
        wizard.load_run(run_id)
    except wizard.RunNotFoundError:
        raise HTTPException(status_code=404, detail=f"run {run_id} not found") from None

    documents = wizard.load_documents_for_synthesis(session, run_id)
    grouping = wizard.group_run(session, run_id)
    synthesis = await wizard.synthesize_run(run_id, documents, grouping)
    wizard.persist_synthesis(run_id, synthesis)
    return _main(synthesis)


@router.get("/runs/{run_id}/synthesis")
def agent_get_synthesis(run_id: str):
    try:
        synthesis = wizard.load_synthesis(run_id)
    except wizard.RunNotFoundError:
        raise HTTPException(status_code=404, detail=f"run {run_id} not found") from None
    if synthesis is None:
        raise HTTPException(status_code=404, detail=f"no synthesis for run {run_id}") from None
    return _main({"run_id": run_id, "synthesis": synthesis})
