"""Saved alerts: CRUD plus on-demand evaluation.

The design rule this module enforces is that an alert is a *stored question*,
not a subscription to a background monitor:

* Nothing here schedules anything. There is no worker, no cron and no queue.
* ``last_checked_at`` is written in exactly one place — :func:`evaluate_alert`,
  which runs only because an HTTP request asked for it. So the timestamp can
  never be read as evidence of a monitor that does not exist.
* Matches are recomputed from the live corpus on every evaluation. Nothing is
  cached, so an alert can never show a stale or invented hit.

An alert is either text-backed (matched against the PostgreSQL full-text index)
or entity-backed (matched through ``document_entities``, where every link
carries a verbatim span). The two paths stay separate so the reason a record
matched is always reportable.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Alert, Document, DocumentEntity, Entity
from app.repositories.analytics import record_card
from app.repositories.search import search_documents

ENTITY_ALERT_TYPES = {"mineral", "technology", "organisation"}
ALERT_TYPE_ENTITY_TYPES = {
    "mineral": "mineral",
    "technology": "technology",
    "organisation": "institution",
}

# Alerts are evaluated on request, so the match list needs a ceiling to stay a
# single fast query rather than a full corpus scan rendered as a list.
MAX_PREVIEW = 5

PROVENANCE_NOTE = (
    "Alerts are evaluated when a request asks for them. This platform runs no "
    "scheduler and no background worker, so a match count is the live figure at "
    "the time it was requested."
)


class AlertValidationError(ValueError):
    """Raised when an alert would be stored in a state it could never evaluate."""


def validate_target(
    session: Session, *, alert_type: str, query: str | None, entity_id: uuid.UUID | None
) -> None:
    """Reject an alert that has no evaluable target, before it reaches the DB.

    The table has a CHECK constraint for this too; validating here means the API
    answers with an explanation instead of surfacing a constraint violation.
    """
    if alert_type in ENTITY_ALERT_TYPES:
        if entity_id is None:
            raise AlertValidationError(f"an alert of type '{alert_type}' requires entity_id")
        expected = ALERT_TYPE_ENTITY_TYPES[alert_type]
        entity = session.get(Entity, entity_id)
        if entity is None:
            raise AlertValidationError("entity_id does not match a stored entity")
        if entity.entity_type != expected:
            raise AlertValidationError(
                f"alert_type '{alert_type}' expects a '{expected}' entity, but the "
                f"given entity is '{entity.entity_type}'"
            )
        return

    if not (query or "").strip():
        raise AlertValidationError("an alert of type 'query' requires a non-empty query")


def get_alert(session: Session, alert_id: uuid.UUID) -> Alert | None:
    return session.get(Alert, alert_id)


def list_alerts(session: Session, *, enabled: bool | None = None) -> list[Alert]:
    stmt = select(Alert).order_by(Alert.created_at.desc())
    if enabled is not None:
        stmt = stmt.where(Alert.enabled.is_(enabled))
    return list(session.scalars(stmt).unique().all())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _matched_spans(
    session: Session, alert: Alert, document_ids: list[uuid.UUID]
) -> dict[uuid.UUID, tuple[str | None, str | None]]:
    """Which stored evidence span justified each match, for entity-backed alerts.

    This is what lets the UI show *why* a record matched instead of asserting it.
    """
    if not document_ids or alert.entity_id is None:
        return {}
    rows = session.execute(
        select(
            DocumentEntity.document_id,
            DocumentEntity.evidence_text,
            DocumentEntity.mention_type,
        ).where(
            DocumentEntity.entity_id == alert.entity_id,
            DocumentEntity.document_id.in_(document_ids),
        )
    ).all()
    spans: dict[uuid.UUID, tuple[str | None, str | None]] = {}
    for document_id, evidence_text, mention_type in rows:
        # Prefer a row that actually carries a span: an empty one is not evidence.
        if document_id not in spans or (evidence_text and not spans[document_id][0]):
            spans[document_id] = (evidence_text, mention_type)
    return spans


def _entity_matches(
    session: Session, alert: Alert, *, preview: int
) -> tuple[int, list[dict[str, Any]]]:
    """Records linked to the alert's entity, counted distinctly.

    The link is a plain join on ``DocumentEntity.entity_id`` rather than the
    shared ``entity_scope_condition`` EXISTS predicate: that subquery references
    both ``Document`` and ``DocumentEntity``, and inside a query that already
    joins ``DocumentEntity`` SQLAlchemy auto-correlates it away, leaving a select
    with no FROM clause. A join expresses the same scope without that trap.
    """
    conditions = [DocumentEntity.entity_id == alert.entity_id]
    document_types = [t for t in (alert.document_types or []) if isinstance(t, str)]
    if document_types:
        conditions.append(Document.document_type.in_(document_types))

    total = int(
        session.scalar(
            select(func.count(func.distinct(Document.id)))
            .select_from(Document)
            .join(DocumentEntity, DocumentEntity.document_id == Document.id)
            .where(*conditions)
        )
        or 0
    )
    documents = list(
        session.scalars(
            select(Document)
            .join(DocumentEntity, DocumentEntity.document_id == Document.id)
            .where(*conditions)
            .order_by(Document.publication_date.desc().nullslast(), Document.title)
            .limit(preview)
        )
        .unique()
        .all()
    )
    entity_name = alert.entity.canonical_name if alert.entity else None
    spans = _matched_spans(session, alert, [document.id for document in documents])
    matches: list[dict[str, Any]] = []
    for document in documents:
        evidence_text, mention_type = spans.get(document.id, (None, None))
        matches.append(
            {
                "record": record_card(document),
                "matched_term": entity_name,
                "reason": (
                    f"Mentions {entity_name} as an {mention_type or 'extracted'} mention; "
                    f'stored evidence: "{evidence_text}"'
                    if evidence_text
                    else f"Mentions {entity_name} in the indexed record."
                ),
            }
        )
    return total, matches


def _query_matches(
    session: Session, alert: Alert, *, preview: int
) -> tuple[int, list[dict[str, Any]]]:
    """Records matching the stored full-text query, ranked by the FTS index."""
    document_types = [t for t in (alert.document_types or []) if isinstance(t, str)]
    result = search_documents(
        session,
        query=alert.query,
        document_type=document_types[0] if len(document_types) == 1 else None,
        limit=preview,
        offset=0,
    )
    matches = [
        {
            "record": record_card(document),
            "matched_term": alert.query,
            "reason": (
                f"Matches the stored full-text query '{alert.query}' against the "
                "record's title or abstract."
            ),
        }
        for document in result["items"]
    ]
    return int(result["total"]), matches


def evaluate_alert(session: Session, alert: Alert, *, preview: int = MAX_PREVIEW) -> dict[str, Any]:
    """Run the stored query against the live corpus and timestamp the evaluation.

    ``last_checked_at`` is updated here — and only here — because this call
    really did run the match.
    """
    previous_check = alert.last_checked_at

    if alert.entity_id is not None:
        total, matches = _entity_matches(session, alert, preview=preview)
    else:
        total, matches = _query_matches(session, alert, preview=preview)

    new_since_last_check = 0
    if previous_check is not None and matches:
        new_since_last_check = int(
            session.scalar(
                select(func.count())
                .select_from(Document)
                .where(
                    Document.id.in_([m["record"]["id"] for m in matches]),
                    Document.created_at > previous_check,
                )
            )
            or 0
        )

    alert.last_checked_at = _utcnow()
    session.commit()
    session.refresh(alert)

    return {
        "matches": total,
        "new_since_last_check": new_since_last_check,
        "preview": matches,
        "checked_at": alert.last_checked_at,
    }


def serialize_alert(
    session: Session,
    alert: Alert,
    *,
    preview: int = MAX_PREVIEW,
    evaluated: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One alert as the API returns it, with a live match count and preview.

    The count is measured on read rather than stored, so it always reflects the
    corpus as it is now. Reading never touches ``last_checked_at`` — that
    timestamp is reserved for :func:`evaluate_alert`, which runs only from
    ``POST /alerts/{id}/check``.
    """
    if evaluated is not None:
        result = evaluated
    else:
        if alert.entity_id is not None:
            total, matches = _entity_matches(session, alert, preview=preview)
        else:
            total, matches = _query_matches(session, alert, preview=preview)
        result = {"matches": total, "new_since_last_check": 0, "preview": matches}
    return {
        "id": str(alert.id),
        "name": alert.name,
        "alert_type": alert.alert_type,
        "query": alert.query,
        "entity_id": str(alert.entity_id) if alert.entity_id else None,
        "entity_name": alert.entity.canonical_name if alert.entity else None,
        "document_types": list(alert.document_types or []),
        "frequency": alert.frequency,
        "enabled": alert.enabled,
        "created_at": alert.created_at.isoformat(),
        "last_checked_at": alert.last_checked_at.isoformat() if alert.last_checked_at else None,
        "match_count": result["matches"],
        "new_since_last_check": result["new_since_last_check"],
        "preview": result["preview"] if alert.enabled else [],
        "scheduling_active": False,
        "note": PROVENANCE_NOTE,
    }


def create_alert(
    session: Session,
    *,
    name: str,
    alert_type: str,
    query: str | None,
    entity_id: uuid.UUID | None,
    document_types: list[str],
    frequency: str,
    enabled: bool,
) -> Alert:
    validate_target(session, alert_type=alert_type, query=query, entity_id=entity_id)
    alert = Alert(
        name=name.strip(),
        alert_type=alert_type,
        query=(query or "").strip() or None,
        entity_id=entity_id,
        document_types=list(document_types),
        frequency=frequency,
        enabled=enabled,
    )
    session.add(alert)
    session.commit()
    session.refresh(alert)
    return alert


def update_alert(session: Session, alert: Alert, changes: dict[str, Any]) -> Alert:
    """Apply a partial update, re-validating the target if it changed."""
    if "name" in changes and changes["name"]:
        alert.name = str(changes["name"]).strip()
    if changes.get("query") is not None:
        alert.query = str(changes["query"]).strip() or alert.query
    if changes.get("frequency"):
        alert.frequency = changes["frequency"]
    if changes.get("enabled") is not None:
        alert.enabled = bool(changes["enabled"])
    if changes.get("document_types") is not None:
        alert.document_types = list(changes["document_types"])
    validate_target(
        session, alert_type=alert.alert_type, query=alert.query, entity_id=alert.entity_id
    )
    session.commit()
    session.refresh(alert)
    return alert


def delete_alert(session: Session, alert: Alert) -> None:
    session.delete(alert)
    session.commit()

