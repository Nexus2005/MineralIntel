"""Ingestion API: list jobs and trigger a real connector run.

Honest scope note: the run executes in a background thread inside this API
process, which is the DB-backed-job model chosen for the MVP (no Redis/Celery).
If the process restarts mid-run the job row stays `running`; the CLI
(`python -m app.workers.ingest`) is the durable path for large backfills.
"""

from __future__ import annotations

import threading
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import SessionLocal, get_session
from app.models import IngestionJob, Source
from app.services.ingestion.openalex import OpenAlexConnector
from app.services.ingestion.runner import IngestionRunner

router = APIRouter()

ACTIVE_STATUSES = ("queued", "running")


class RunRequest(BaseModel):
    query: str = Field(min_length=2, max_length=200)
    country: str | None = Field(default=None, max_length=3)
    limit: int = Field(default=25, ge=1, le=200)


def _job_payload(job: IngestionJob, source_name: str | None) -> dict[str, Any]:
    return {
        "id": str(job.id),
        "source_name": source_name,
        "status": job.status,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        "records_fetched": job.records_fetched,
        "records_created": job.records_created,
        "records_updated": job.records_updated,
        "records_unchanged": job.records_unchanged,
        "records_failed": job.records_failed,
        "error_log": job.error_log,
        "created_at": job.created_at.isoformat() if job.created_at else None,
    }


@router.get("/ingestion/jobs")
def list_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Most recent ingestion jobs with their real counters and error log."""
    rows = session.execute(
        select(IngestionJob, Source.name)
        .join(Source, IngestionJob.source_id == Source.id)
        .order_by(IngestionJob.created_at.desc())
        .limit(limit)
    ).all()
    return {"items": [_job_payload(job, name) for job, name in rows]}


def _run_in_background(idempotency_key: str, payload: RunRequest) -> None:
    """Execute the connector run with its own session; never raise into the thread."""
    session = SessionLocal()
    connector = OpenAlexConnector(
        query=payload.query,
        api_key=settings.openalex_api_key,
        country_code=payload.country,
        contact_email=settings.contact_email,
    )
    try:
        runner = IngestionRunner(
            session,
            connector,
            page_size=min(payload.limit, 100),
            max_pages=1,
        )
        runner.run(
            idempotency_key=idempotency_key,
            config=connector.describe_config(cli_limit=payload.limit),
        )
    except Exception:  # noqa: BLE001 - background thread must not crash the process
        session.rollback()
    finally:
        connector.close()
        session.close()


@router.post("/ingestion/run", status_code=202)
def trigger_run(payload: RunRequest, session: Session = Depends(get_session)) -> dict[str, Any]:
    """Start a real OpenAlex ingestion.

    Returns 409 when an identical run is already queued/running, backed by the
    partial unique index on active idempotency keys - so double-clicking the UI
    cannot enqueue the same fetch twice.
    """
    if not settings.openalex_api_key:
        raise HTTPException(
            status_code=503,
            detail="OPENALEX_API_KEY is not configured; refusing to run on the tiny anonymous quota.",
        )

    connector_key = OpenAlexConnector(
        query=payload.query,
        api_key=settings.openalex_api_key,
        country_code=payload.country,
        contact_email=settings.contact_email,
    )
    idempotency_key = f"openalex:{connector_key.build_filter()}:{payload.limit}"
    connector_key.close()

    active = session.scalar(
        select(IngestionJob).where(
            IngestionJob.idempotency_key == idempotency_key,
            IngestionJob.status.in_(ACTIVE_STATUSES),
        )
    )
    if active is not None:
        raise HTTPException(
            status_code=409,
            detail=f"An identical ingestion is already {active.status} (job {active.id}).",
        )

    thread = threading.Thread(
        target=_run_in_background,
        args=(idempotency_key, payload),
        name="mineralintel-ingest",
        daemon=True,
    )
    thread.start()
    return {
        "status": "queued",
        "idempotency_key": idempotency_key,
        "message": "Ingestion started. Poll /api/v1/ingestion/jobs for real counters.",
    }