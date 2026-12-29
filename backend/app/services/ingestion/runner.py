"""Ingestion job runner: fetch -> map -> persist, with an honest job log.

Responsibilities are deliberately separate:

* The connector knows HTTP and field mapping.
* This runner owns **pagination, retry policy, counters and the job row**.
* The repository owns idempotent persistence.

Failure policy (the part that is easy to get wrong):

* A **permanent** source error (e.g. HTTP 400) aborts the run immediately. Retrying a
  malformed request can never succeed, so looping on it only wastes quota.
* A **transient** error (429 / 5xx / network) is retried with exponential back-off,
  honouring ``Retry-After`` when the source supplies it.
* A **single bad record** never aborts the run. Each record is written inside its own
  SAVEPOINT, so one constraint violation cannot poison the surrounding transaction.
  Counters and ``error_log`` record exactly what happened.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import IngestionJob
from app.repositories.documents import get_or_create_source, upsert_document
from app.services.ingestion.base import (
    PermanentSourceError,
    RateLimitedError,
    SourceConnector,
    TransientSourceError,
)
from app.services.ingestion.jobs import guard_active_idempotency_key


#: Keys that identify a raw upstream record, in preference order. OpenAlex uses
#: ``id``, Lens uses ``lens_id``, EPO uses docdb numbers. Without this an error
#: log entry for a non-OpenAlex record carries ``null`` and cannot be
#: investigated, which is the opposite of the point of keeping an error log.
_RECORD_HINT_KEYS = (
    "id",
    "lens_id",
    "paperId",
    "source_record_id",
    "doc_number",
    "doi",
    "arn",
    "url",
)


def _record_hint(record: dict[str, Any]) -> str | None:
    """Best-effort identifier for a raw record, for the job's error log."""
    for key in _RECORD_HINT_KEYS:
        value = record.get(key)
        if value:
            return str(value)
    return None


@dataclass
class IngestionResult:
    job_id: UUID
    status: str
    source_name: str
    pages_fetched: int = 0
    records_fetched: int = 0
    records_created: int = 0
    records_updated: int = 0
    records_unchanged: int = 0
    records_failed: int = 0
    errors: list[dict[str, Any]] = field(default_factory=list)

    @property
    def summary(self) -> str:
        return (
            f"{self.status}: fetched={self.records_fetched} "
            f"created={self.records_created} updated={self.records_updated} "
            f"unchanged={self.records_unchanged} failed={self.records_failed} "
            f"pages={self.pages_fetched}"
        )


class IngestionRunner:
    def __init__(
        self,
        session: Session,
        connector: SourceConnector,
        *,
        page_size: int = 100,
        max_pages: int | None = None,
        max_records: int | None = None,
        max_retries: int = 3,
        base_backoff_seconds: float = 1.0,
        sleep=time.sleep,
    ) -> None:
        self.session = session
        self.connector = connector
        self.page_size = page_size
        self.max_pages = max_pages
        #: Hard ceiling on ingested records. Without it a ``--limit 50`` run
        #: with a 100-record page size would store double what was asked for.
        self.max_records = max_records
        self.max_retries = max_retries
        self.base_backoff_seconds = base_backoff_seconds
        # Injectable so tests never actually sleep.
        self._sleep = sleep

    def run(
        self,
        *,
        idempotency_key: str | None = None,
        config: dict[str, Any] | None = None,
    ) -> IngestionResult:
        source, _ = get_or_create_source(
            self.session,
            name=self.connector.name,
            base_url=self.connector.base_url,
            source_type=self.connector.source_type,
            access_method=self.connector.access_method,
            config=config or {},
        )

        job = IngestionJob(
            source_id=source.id,
            status="running",
            started_at=datetime.now(timezone.utc),
            idempotency_key=idempotency_key,
        )
        # Retire any abandoned run holding this key first, and refuse a genuinely
        # concurrent duplicate with a readable message. Without this the insert
        # below violates the partial-unique active-idempotency index and the caller
        # sees a raw IntegrityError that never mentions the abandoned run.
        guard_active_idempotency_key(self.session, idempotency_key)
        self.session.add(job)
        self.session.commit()

        result = IngestionResult(
            job_id=job.id, status="running", source_name=source.name
        )
        cursor: str | None = None
        fatal: str | None = None

        while True:
            # The record budget stops the loop and shrinks the final page's
            # request, so the run never fetches past what the caller asked for.
            if self.max_records is not None and result.records_fetched >= self.max_records:
                break
            remaining = (
                self.max_records - result.records_fetched
                if self.max_records is not None
                else self.page_size
            )
            try:
                page = self._fetch_with_retry(
                    cursor=cursor, limit=min(self.page_size, remaining)
                )
            except PermanentSourceError as exc:
                fatal = f"{exc.kind}: {exc}"
                result.errors.append(
                    {"stage": "fetch", "kind": exc.kind, "message": str(exc)}
                )
                break

            except (TransientSourceError, RateLimitedError) as exc:
                # Retries were exhausted: the run is over, but the job must be
                # closed out (counts + error_log), never left dangling as "running".
                fatal = f"{exc.kind}: {exc}"
                result.errors.append(
                    {"stage": "fetch", "kind": exc.kind, "message": str(exc)}
                )
                break

            result.pages_fetched += 1

            # A misbehaving (or cached) connector may return more than the
            # remaining budget; trim so the run never exceeds the caller's ask.
            budget = self.max_records - result.records_fetched if self.max_records is not None else None
            records = page.records[:budget] if budget is not None else page.records
            for record in records:
                result.records_fetched += 1
                self._ingest_record(record, source.id, result)

            cursor = page.next_cursor
            if not cursor:
                break
            if self.max_pages is not None and result.pages_fetched >= self.max_pages:
                break

        self._finish(job, source, result, fatal)
        return result

    # ----------------------------------------------------------------- internals

    def _ingest_record(
        self, record: dict[str, Any], source_id: UUID, result: IngestionResult
    ) -> None:
        """Ingest one record inside a SAVEPOINT so a bad record cannot poison the batch."""
        try:
            with self.session.begin_nested():
                mapped = self.connector.map_record(record)
                outcome = upsert_document(
                    self.session,
                    source_id=source_id,
                    source_record_id=mapped.source_record_id,
                    values=mapped.values,
                )
            if outcome.created:
                result.records_created += 1
            elif outcome.changed:
                result.records_updated += 1
            else:
                result.records_unchanged += 1
        except PermanentSourceError as exc:
            result.records_failed += 1
            result.errors.append(
                {
                    "stage": "map",
                    "kind": exc.kind,
                    "source_record_id": _record_hint(record),
                    "message": str(exc)[:300],
                }
            )
        except Exception as exc:  # noqa: BLE001 - one bad record must not abort the run
            result.records_failed += 1
            result.errors.append(
                {
                    "stage": "persist",
                    "kind": type(exc).__name__,
                    "source_record_id": _record_hint(record),
                    "message": str(exc)[:300],
                }
            )

    def _fetch_with_retry(self, *, cursor: str | None, limit: int | None = None):
        """Fetch one page, retrying only failures that can succeed later.

        PermanentSourceError deliberately propagates: a 400 will never become a 200.
        """
        attempt = 0
        page_limit = limit if limit is not None else self.page_size
        while True:
            try:
                return self.connector.fetch_page(cursor=cursor, limit=page_limit)
            except RateLimitedError as exc:
                attempt += 1
                if attempt > self.max_retries:
                    raise
                # Prefer the server's own Retry-After over our exponential guess.
                delay = exc.retry_after or self.base_backoff_seconds * (2**attempt)
                self._sleep(delay)
            except TransientSourceError:
                attempt += 1
                if attempt > self.max_retries:
                    raise
                self._sleep(self.base_backoff_seconds * (2**attempt))

    def _finish(
        self,
        job: IngestionJob,
        source,
        result: IngestionResult,
        fatal: str | None,
    ) -> None:
        """Write the definitive job outcome: counts, status and error log."""
        if fatal is not None and result.records_fetched == 0:
            status = "failed"
        elif fatal is not None or result.records_failed:
            status = "partial"
        else:
            status = "succeeded"

        result.status = status
        job.status = status
        job.finished_at = datetime.now(timezone.utc)
        job.records_fetched = result.records_fetched
        # records_created counts newly inserted rows; updates are tracked separately.
        job.records_created = result.records_created
        job.records_updated = result.records_updated
        job.records_unchanged = result.records_unchanged
        job.records_failed = result.records_failed + (0 if fatal is None else 1)
        job.error_log = result.errors + (
            [{"stage": "fetch", "message": fatal}] if fatal else []
        )

        if result.records_fetched:
            source.last_ingested_at = job.finished_at

        self.session.commit()