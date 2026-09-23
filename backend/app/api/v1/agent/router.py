"""Agent proxy: read-and-trigger surface for the standalone Intelligent Layer.

Routes live under ``/api/v1/agent``. Successful responses are the upstream body
with a top-level ``_via`` marker so the frontend can prove the payload did not
come from the main platform's database. Failures are honest: unreachable is 503
with the real transport error; upstream 4xx/5xx preserve the status and message.
"""

from __future__ import annotations

import json
from typing import Any, Literal

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel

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
