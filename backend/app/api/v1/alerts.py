"""Alerts (Beta): create, list, edit, evaluate.

The API refuses to imply a monitor that does not exist:

* there is no schedule field and no ``/run`` background endpoint;
* ``POST /alerts/{id}/check`` is the only way a match is computed, and it is a
  synchronous request;
* ``last_checked_at`` is written only by that endpoint, so the timestamp means
  "a request evaluated this", never "a worker is watching this";
* ``scheduling_active`` is returned as ``false`` everywhere it appears, and every
  payload carries the same explanatory note.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.repositories import alerts as alerts_repo
from app.repositories.analytics import uuid_or_none
from app.schemas.research import AlertCreate, AlertUpdate

router = APIRouter(tags=["alerts"])

SCHEDULING_NOTES = [
    (
        "Alerts are evaluated on request. This platform runs no scheduler and no "
        "background worker, so no alert runs unless a request asks it to."
    ),
    (
        "A match count is a live figure measured when the alert was read or checked, "
        "not a stored hit list that could go stale."
    ),
]


def _detail(payload: AlertCreate | AlertUpdate) -> dict[str, Any]:
    """Exclude unset fields so PATCH never clears a value the caller omitted."""
    return payload.model_dump(exclude_unset=True)


@router.get("/alerts")
def list_alerts(
    enabled: bool | None = Query(default=None),
    preview: int = Query(default=alerts_repo.MAX_PREVIEW, ge=0, le=20),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Every saved alert, each with its match count measured on this request."""
    records = alerts_repo.list_alerts(session, enabled=enabled)
    return {
        "total": len(records),
        "items": [
            alerts_repo.serialize_alert(session, alert, preview=preview) for alert in records
        ],
        "scheduling_active": False,
        "notes": SCHEDULING_NOTES,
    }


@router.post("/alerts", status_code=201)
def create_alert(
    payload: AlertCreate, session: Session = Depends(get_session)
) -> dict[str, Any]:
    """Save a watched query.

    An alert must have something to evaluate: a non-empty query, or an entity of
    the matching type. Anything else is rejected rather than stored as a row that
    could never return a result.
    """
    try:
        alert = alerts_repo.create_alert(
            session,
            name=payload.name,
            alert_type=payload.alert_type,
            query=payload.query,
            entity_id=uuid_or_none(payload.entity_id),
            document_types=payload.document_types,
            frequency=payload.frequency,
            enabled=payload.enabled,
        )
    except alerts_repo.AlertValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return alerts_repo.serialize_alert(session, alert)


@router.get("/alerts/{alert_id}")
def alert_detail(
    alert_id: uuid.UUID,
    preview: int = Query(default=alerts_repo.MAX_PREVIEW, ge=0, le=20),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    alert = alerts_repo.get_alert(session, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="alert not found")
    return alerts_repo.serialize_alert(session, alert, preview=preview)


@router.patch("/alerts/{alert_id}")
def update_alert(
    alert_id: uuid.UUID, payload: AlertUpdate, session: Session = Depends(get_session)
) -> dict[str, Any]:
    alert = alerts_repo.get_alert(session, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="alert not found")
    try:
        alert = alerts_repo.update_alert(session, alert, _detail(payload))
    except alerts_repo.AlertValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return alerts_repo.serialize_alert(session, alert)


@router.delete("/alerts/{alert_id}")
def delete_alert(alert_id: uuid.UUID, session: Session = Depends(get_session)) -> dict[str, Any]:
    alert = alerts_repo.get_alert(session, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="alert not found")
    alerts_repo.delete_alert(session, alert)
    return {"deleted": True, "id": str(alert_id)}


@router.post("/alerts/{alert_id}/check")
def check_alert(
    alert_id: uuid.UUID,
    preview: int = Query(default=alerts_repo.MAX_PREVIEW, ge=0, le=20),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Evaluate one alert against the live corpus, now, inside this request.

    This is the only code path that writes ``last_checked_at``, which is what
    makes that timestamp honest.
    """
    alert = alerts_repo.get_alert(session, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="alert not found")
    if not alert.enabled:
        raise HTTPException(
            status_code=409,
            detail="alert is disabled; enable it before checking",
        )
    evaluated = alerts_repo.evaluate_alert(session, alert, preview=preview)
    result = alerts_repo.serialize_alert(session, alert, evaluated=evaluated)
    result["notes"] = SCHEDULING_NOTES
    return result
