"""Shared fixtures for the API/repository test suite.

**Why a purge fixture exists at all.** These tests run against the same
PostgreSQL database the development server reads, and several modules commit
real rows so that queries, constraints and cascades are exercised for real
rather than against mocks. Each module removes its own rows in a ``finally``
block — but that block never runs if the suite is interrupted (Ctrl-C, a crash,
a CI timeout), and the leftovers are not harmless:

* ``GET /api/v1/overview`` counts every active source, so abandoned ``pytest-*``
  rows inflate ``sources_active`` on the dashboard, mixing test scaffolding into
  a number an analyst is meant to trust;
* a job left ``running`` by an interrupted test refuses an identical re-run with
  a 409 and shows a run that can never finish.

Every source a test creates is named ``pytest-...``, so the debris is
identifiable by prefix. This fixture deletes exactly those, at the start and end
of the session, so one interrupted run cannot poison the next one's numbers.
Their documents, entity links and ingestion jobs go with them through the
schema's ``ON DELETE CASCADE``.
"""

from __future__ import annotations

import pytest
from sqlalchemy import delete, select

from app.core.config import settings
from app.core.db import SessionLocal, engine
from app.models import Source

#: Every test-created source starts with this, which is what makes the clean-up
#: safe to run against a database that also holds real ingested records.
TEST_SOURCE_PREFIX = "pytest-%"

#: A known-good data.gov.in resource id (verified 2026-09-22 against the live API).
#: Tests only *build* this connector, so no request is ever made with it.
SAMPLE_DATA_GOV_IN_RESOURCE_ID = "9f5cf5ab-507a-46f6-8104-71c98c565a2d"


@pytest.fixture(scope="session", autouse=True)
def pin_data_gov_in_resources():
    """Hold the data.gov.in resource list to a verified sample for the suite.

    Environment variables outrank ``.env`` in pydantic-settings, so the
    developer's shell decides whether ``DataGovInConnector`` builds at all. A
    stale value - someone pasting the API key into ``DATA_GOV_IN_RESOURCES`` -
    previously produced a read-timeout on every run; the connector now refuses
    that configuration outright instead of hanging. But this suite exists to
    assert *dispatch*, not to audit whoever ran it, so the value is pinned here:
    otherwise two connector tests fail for a reason unrelated to the code they
    are checking, and the suite's result depends on the machine.
    """
    previous = settings.data_gov_in_resources
    settings.data_gov_in_resources = SAMPLE_DATA_GOV_IN_RESOURCE_ID
    try:
        yield
    finally:
        settings.data_gov_in_resources = previous


def _purge_test_sources() -> int:
    """Delete leftover test sources; returns how many were removed."""
    session = SessionLocal()
    try:
        count = len(
            session.scalars(
                select(Source.id).where(Source.name.like(TEST_SOURCE_PREFIX))
            ).all()
        )
        if count:
            session.execute(delete(Source).where(Source.name.like(TEST_SOURCE_PREFIX)))
            session.commit()
        return count
    except Exception:  # noqa: BLE001 - clean-up must never fail the suite
        session.rollback()
        return 0
    finally:
        session.close()


@pytest.fixture(scope="session", autouse=True)
def purge_leftover_test_sources():
    """Remove ``pytest-*`` debris before and after the whole suite runs."""
    try:
        with engine.connect() as connection:
            connection.execute(select(1))
    except Exception:  # noqa: BLE001 - no database: modules skip themselves
        yield
        return

    _purge_test_sources()
    yield
    _purge_test_sources()
