"""Job-row housekeeping: abandoned runs and active-idempotency guard.

Split out of the API router because the CLI worker needs the identical policy.
The API checked for a duplicate active run before starting a thread, but
``python -m app.workers.ingest`` did not, so a run interrupted mid-flight left a
``running`` row whose partial-unique idempotency key then made **every**
identical CLI re-run die with a raw ``IntegrityError`` traceback — the single
most confusing failure this pipeline can produce, because the message names a
constraint rather than the abandoned run that causes it.

Two rules, both driven from here:

1. **Reap.** A ``queued``/``running`` row older than :data:`STALE_JOB_AFTER` was
   abandoned by a process that died. Nothing is rolled back — the counters keep
   showing what actually landed — but the row is closed as ``failed`` with a
   ``reconcile`` entry naming the real cause.
2. **Guard.** A *recent* active row with the same key is a genuine concurrent
   duplicate. That is refused with an actionable message, still a 409-shaped
   outcome for the API but no longer a constraint violation.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import IngestionJob

#: A run left active longer than this was abandoned. One hour comfortably
#: exceeds the longest run this app permits (20 pages at the slowest configured
#: per-request throttle), so a healthy long run is never reaped and a dead one
#: always is.
STALE_JOB_AFTER = timedelta(minutes=60)

ACTIVE_STATUSES = ("queued", "running")

_REAP_MESSAGE = (
    "Marked failed: this run was still queued/running after "
    "{minutes:.0f} minutes, so the process that started it is gone (restart or "
    "crash). Nothing was rolled back; the counters show what actually landed. "
    "Re-run to retry."
)


class ActiveJobConflict(RuntimeError):
    """A concurrent run with the same idempotency key is genuinely in flight."""

    def __init__(self, job: IngestionJob) -> None:
        super().__init__(
            f"An identical ingestion is already {job.status} (job {job.id}). "
            "Wait for it to finish, or re-run once it is no longer active. If it "
            "belongs to a process that is already gone, it is closed automatically "
            f"once it is older than {STALE_JOB_AFTER.total_seconds() // 60:.0f} minutes."
        )
        self.job = job


def reap_stale_jobs(session: Session) -> int:
    """Close out abandoned queued/running jobs; return how many were reaped."""
    cutoff = datetime.now(timezone.utc) - STALE_JOB_AFTER
    stale = session.scalars(
        select(IngestionJob).where(
            IngestionJob.status.in_(ACTIVE_STATUSES),
            IngestionJob.created_at < cutoff,
        )
    ).all()
    if not stale:
        return 0

    finished = datetime.now(timezone.utc)
    message = _REAP_MESSAGE.format(minutes=STALE_JOB_AFTER.total_seconds() // 60)
    for job in stale:
        job.status = "failed"
        job.finished_at = finished
        job.records_failed = job.records_failed + 1
        job.error_log = list(job.error_log or []) + [
            {"stage": "reconcile", "message": message}
        ]
    session.commit()
    return len(stale)


def guard_active_idempotency_key(session: Session, idempotency_key: str | None) -> None:
    """Make ``idempotency_key`` safe to insert, or raise :class:`ActiveJobConflict`.

    Stale rows are reaped first, which is what turns "the same command can never
    run again" into "the same command runs again after the dead row is retired".
    """
    if not idempotency_key:
        return
    reap_stale_jobs(session)

    active = session.scalar(
        select(IngestionJob).where(
            IngestionJob.idempotency_key == idempotency_key,
            IngestionJob.status.in_(ACTIVE_STATUSES),
        )
    )
    if active is not None:
        raise ActiveJobConflict(active)
