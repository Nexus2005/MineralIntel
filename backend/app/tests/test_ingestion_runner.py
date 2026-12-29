"""Ingestion runner tests: idempotency, retry policy, and per-record isolation.

A scripted fake connector is used so these tests never touch the network. They do use a
real database (and skip if none is reachable), because idempotency and the job log are
database behaviour rather than logic that can be asserted purely in memory.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy import func, select

from app.core.db import SessionLocal, engine
from app.models import Document, DocumentVersion, IngestionJob, Source
from app.services.ingestion.base import (
    FetchPage,
    MappedRecord,
    PermanentSourceError,
    RateLimitedError,
    SourceConnector,
    TransientSourceError,
)
from app.services.ingestion.runner import IngestionRunner

MARKER = "pytest-runner"


@pytest.fixture(scope="module")
def session():
    try:
        with engine.connect() as connection:
            connection.execute(select(1))
    except Exception as exc:  # noqa: BLE001 - any failure means "no database here"
        pytest.skip(f"no reachable database: {type(exc).__name__}")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def clean_source(session):
    """This module's source row is removed before and after every test."""
    def teardown() -> None:
        source = session.scalar(select(Source).where(Source.name == MARKER))
        if source is not None:
            session.delete(source)  # documents/jobs cascade
            session.commit()

    teardown()
    yield
    teardown()


class FakeConnector(SourceConnector):
    """Scripted connector: `script` is consumed one entry per fetch_page call."""

    name = MARKER
    base_url = "https://example.invalid"
    source_type = "api"
    access_method = "REST"

    def __init__(self, script: list[Any]) -> None:
        self.script = list(script)
        self.calls = 0

    def fetch_page(self, *, cursor: str | None, limit: int) -> FetchPage:
        self.calls += 1
        item = self.script.pop(0) if self.script else FetchPage([], None)
        if isinstance(item, Exception):
            raise item
        return item

    def map_record(self, record: dict[str, Any]) -> MappedRecord:
        if record["id"].startswith("boom"):
            raise PermanentSourceError("unmappable record")
        return MappedRecord(
            source_record_id=record["id"],
            values={
                "document_type": "paper",
                "title": record.get("title", f"Title {record['id']}"),
                "abstract": record.get("abstract"),
                "source_url": f"https://example.invalid/{record['id']}",
                "raw_metadata": {"upstream": record},
            },
        )


def record(record_id: str, title: str = "") -> dict[str, Any]:
    """A record with a unique id, so tests never collide across runs."""
    unique = f"{record_id}-{uuid.uuid4().hex[:8]}"
    return {"id": unique, "title": title or f"Title {record_id}"}


def page(records: list[dict[str, Any]], next_cursor: str | None = None) -> FetchPage:
    return FetchPage(records=records, next_cursor=next_cursor)


def run(session, script: list[Any], **kwargs):
    """Run the runner with sleeps disabled, returning (result, connector)."""
    connector = FakeConnector(script)
    runner = IngestionRunner(session, connector, sleep=lambda _seconds: None, **kwargs)
    return runner.run(config={"test": MARKER}), connector


def count_documents(session) -> int:
    source = session.scalar(select(Source).where(Source.name == MARKER))
    if source is None:
        return 0
    return int(
        session.scalar(
            select(func.count()).select_from(Document).where(Document.source_id == source.id)
        )
        or 0
    )


def test_first_run_creates_documents_and_a_succeeded_job(session):
    result, _ = run(session, [page([record("a"), record("b")])])

    assert result.status == "succeeded"
    assert result.records_fetched == 2
    assert result.records_created == 2
    assert result.records_failed == 0

    job = session.get(IngestionJob, result.job_id)
    assert job is not None
    assert job.status == "succeeded"
    assert job.records_fetched == 2
    assert job.records_created == 2
    assert job.finished_at is not None


def test_second_identical_run_is_idempotent(session):
    """The core anti-duplication guarantee: re-running must not create records."""
    records = [record("dup-1"), record("dup-2")]

    first, _ = run(session, [page([dict(item) for item in records])])
    assert first.records_created == 2
    assert count_documents(session) == 2

    second, _ = run(session, [page([dict(item) for item in records])])

    assert second.records_created == 0
    assert second.records_unchanged == 2
    assert second.status == "succeeded"
    assert count_documents(session) == 2  # still 2, not 4


def test_changed_upstream_record_updates_and_snapshots_history(session):
    original = record("changing")
    first, _ = run(session, [page([original])])
    assert first.records_created == 1

    document = session.scalar(
        select(Document).where(Document.source_record_id == original["id"])
    )
    changed = dict(original)
    changed["title"] = "A materially different title"
    second, _ = run(session, [page([changed])])

    assert second.records_updated == 1
    assert second.records_created == 0

    session.refresh(document)
    assert document.title == "A materially different title"

    versions = session.scalars(
        select(DocumentVersion).where(DocumentVersion.document_id == document.id)
    ).all()
    assert len(versions) == 1
    assert versions[0].snapshot["title"] == original["title"]


def test_one_bad_record_does_not_abort_the_run(session):
    result, _ = run(session, [page([record("good-1"), record("boom"), record("good-2")])])

    assert result.records_fetched == 3
    assert result.records_created == 2
    assert result.records_failed == 1
    assert result.status == "partial"
    assert any(error["stage"] == "map" for error in result.errors)


def test_permanent_error_stops_the_run_without_retrying(session):
    connector = FakeConnector([PermanentSourceError("bad filter")])
    runner = IngestionRunner(session, connector, sleep=lambda _s: None)

    result = runner.run(config={"test": MARKER})

    assert result.status == "failed"
    assert connector.calls == 1  # called exactly once: a 400 is never retried
    assert result.records_fetched == 0

    job = session.get(IngestionJob, result.job_id)
    assert job.status == "failed"
    assert job.error_log


def test_rate_limit_is_retried_and_honours_retry_after(session):
    slept: list[float] = []
    connector = FakeConnector(
        [RateLimitedError("slow down", retry_after=3.0), page([record("after-retry")])]
    )
    runner = IngestionRunner(session, connector, sleep=slept.append)

    result = runner.run(config={"test": MARKER})

    assert connector.calls == 2
    assert slept == [3.0]  # the server's Retry-After, not our back-off guess
    assert result.status == "succeeded"
    assert result.records_created == 1


def test_transient_error_gives_up_after_max_retries(session):
    slept: list[float] = []
    connector = FakeConnector([TransientSourceError("upstream down")] * 5)
    runner = IngestionRunner(
        session,
        connector,
        max_retries=2,
        base_backoff_seconds=0.5,
        sleep=slept.append,
    )

    result = runner.run(config={"test": MARKER})

    assert connector.calls == 3  # 1 initial attempt + 2 retries
    assert slept == [1.0, 2.0]  # exponential back-off
    assert result.status == "failed"


def test_pagination_follows_the_cursor(session):
    result, connector = run(
        session,
        [
            page([record("p1")], next_cursor="C1"),
            page([record("p2")], next_cursor="C2"),
            page([record("p3")], next_cursor=None),
        ],
    )

    assert connector.calls == 3
    assert result.pages_fetched == 3
    assert result.records_created == 3


def test_max_records_caps_fetched_and_trims_the_final_page(session):
    """The record budget ends the run and shrinks the last page's request.

    Without it ``--limit 50`` with a 100-record page size stored double what
    the caller asked for (and overspent quota).
    """
    connector = FakeConnector(
        [
            page([record(f"m{i}") for i in range(100)], next_cursor="C2"),
        ]
    )
    runner = IngestionRunner(
        session,
        connector,
        page_size=100,
        max_pages=10,
        max_records=50,
        sleep=lambda _s: None,
    )

    result = runner.run(config={"test": MARKER})

    assert result.records_fetched == 50
    assert result.records_created == 50
    assert result.status == "succeeded"


def test_source_row_records_config_and_last_ingested_at(session):
    run(session, [page([record("cfg")])])

    source = session.scalar(select(Source).where(Source.name == MARKER))
    assert source is not None
    assert source.source_type == "api"
    assert source.last_ingested_at is not None
    assert source.config == {"test": MARKER}


def test_job_records_the_source_and_can_be_reported_on(session):
    result, _ = run(session, [page([record("job")])])

    job = session.get(IngestionJob, result.job_id)
    source = session.get(Source, job.source_id)
    assert source.name == MARKER
    assert "created=1" in result.summary