"""Ingestion API: list jobs, list sources, trigger a real connector run.

Honest scope note: the run executes in a background thread inside this API
process, which is the DB-backed-job model chosen for the MVP (no Redis/Celery).
If the process restarts mid-run the job row stays `running`; the CLI
(`python -m app.workers.ingest`) is the durable path for large backfills.

Source dispatch goes through ``app.services.ingestion.registry``, so one endpoint
covers every configured evidence source (OpenAlex, Semantic Scholar, Lens Patents,
EPO OPS, arXiv, CORDIS, data.gov.in, Kaggle). A source whose credentials are missing is
refused with the exact environment variable named, before any run is queued.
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
from app.services.ingestion.jobs import reap_stale_jobs
from app.services.ingestion.openalex import OpenAlexConnector
from app.services.ingestion.registry import (
    SOURCE_KEYS,
    SourceNotConfigured,
    build_connector,
    get_spec,
    source_status,
)
from app.services.ingestion.runner import IngestionRunner

router = APIRouter()

ACTIVE_STATUSES = ("queued", "running")



class RunRequest(BaseModel):
    source: str = Field(
        default="openalex",
        description=f"Which evidence source to run. One of: {', '.join(SOURCE_KEYS)}",
    )
    query: str = Field(default="", max_length=200)
    country: str | None = Field(default=None, max_length=3)
    limit: int = Field(default=25, ge=1, le=200)
    pages: int = Field(default=1, ge=1, le=20)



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


@router.get("/ingestion/sources")
def list_sources() -> dict[str, Any]:
    """Every known evidence source, with live configured/unconfigured status.

    ``configured=false`` means the credential is absent; ``detail`` names the
    environment variable to set. The UI can therefore grey a source out honestly
    instead of offering a button that could only fail.
    """
    return {
        "items": source_status(),
        "notes": [
            "A source marked configured=false has no credential; its detail names the "
            "environment variable to set.",
            "arXiv needs no key: it requires a query or category plus a 3-second delay "
            "between requests, which the connector enforces.",
        ],
    }


@router.get("/ingestion/jobs")
def list_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Most recent ingestion jobs with their real counters and error log.

    Abandoned runs are reconciled first, so the list never shows a job that can
    no longer finish.
    """
    reap_stale_jobs(session)
    rows = session.execute(
        select(IngestionJob, Source.name)
        .join(Source, IngestionJob.source_id == Source.id)
        .order_by(IngestionJob.created_at.desc())
        .limit(limit)
    ).all()
    return {"items": [_job_payload(job, name) for job, name in rows]}


def _run_in_background(
    idempotency_key: str, connector: Any, pages: int, limit: int
) -> None:
    """Execute the connector run with its own session; never raise into the thread."""
    session = SessionLocal()
    try:
        runner = IngestionRunner(
            session,
            connector,
            page_size=min(limit, 100),
            max_pages=pages,
        )
        runner.run(
            idempotency_key=idempotency_key,
            config=connector.describe_config(cli_limit=limit, cli_pages=pages),
        )
    except Exception:  # noqa: BLE001 - background thread must not crash the process
        session.rollback()
    finally:
        connector.close()
        session.close()


@router.post("/ingestion/run", status_code=202)
def trigger_run(payload: RunRequest, session: Session = Depends(get_session)) -> dict[str, Any]:
    """Start a real ingestion run against the chosen source.

    Returns 409 when an identical run is already queued/running (backed by the
    partial unique index on active idempotency keys), 404 for an unknown source,
    and 503 - naming the missing environment variable - when the source is not
    configured.
    """
    try:
        spec = get_spec(payload.source)
    except SourceNotConfigured as exc:
        raise HTTPException(status_code=404, detail=exc.detail) from exc

    # Reconcile before the duplicate check: a job abandoned by a crashed process
    # must not block this legitimate re-run with a misleading 409.
    reap_stale_jobs(session)

    # A keyless source may still need a *scope*: arXiv refuses an unbounded fetch.
    if spec.key == "arxiv" and not payload.query and not settings.arxiv_categories:
        raise HTTPException(
            status_code=422,
            detail="arXiv needs a query or ARXIV_CATEGORIES; refusing an unbounded fetch.",
        )

    try:
        connector = build_connector(
            spec.key, query=payload.query, country=payload.country
        )
    except SourceNotConfigured as exc:
        raise HTTPException(status_code=503, detail=exc.detail) from exc

    key_source = (
        connector.build_filter()  # type: ignore[attr-defined]
        if spec.key == "openalex"
        else (payload.query or "all")
    )
    idempotency_key = f"{spec.key}:{key_source}:{payload.limit}:{payload.pages}"

    active = session.scalar(
        select(IngestionJob).where(
            IngestionJob.idempotency_key == idempotency_key,
            IngestionJob.status.in_(ACTIVE_STATUSES),
        )
    )
    if active is not None:
        connector.close()
        raise HTTPException(
            status_code=409,
            detail=f"An identical ingestion is already {active.status} (job {active.id}).",
        )

    thread = threading.Thread(
        target=_run_in_background,
        args=(idempotency_key, connector, payload.pages, payload.limit),
        name=f"mineralintel-ingest-{spec.key}",
        daemon=True,
    )
    thread.start()
    return {
        "status": "queued",
        "source": spec.key,
        "source_label": spec.label,
        "document_type": spec.document_type,
        "idempotency_key": idempotency_key,
        "message": "Ingestion started. Poll /api/v1/ingestion/jobs for real counters.",
    }


# Kept for the existing OpenAlex-specific test suite and callers.
_OPENALEX = OpenAlexConnector