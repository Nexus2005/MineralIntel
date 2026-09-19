"""The connector contract shared by every evidence source.

Design rules this module enforces:

1. **Error classification is explicit.** A `400` (a malformed filter) is permanent and
   must never be retried; a `429` or `5xx` is transient and must back off. Collapsing
   these into one "request failed" case is what makes ingestion jobs hammer a source
   forever or give up on a record that would succeed on the next attempt.
2. **Provenance is captured at the boundary.** Connectors return the raw upstream record
   untouched (minus fields the platform reconstructs), so a mapping mistake never forces
   a re-fetch.
3. **Connectors do not touch the database.** They fetch and map; the runner persists.
   That keeps them unit-testable with a mocked HTTP transport.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


class SourceError(Exception):
    """Base class for source interaction failures."""

    #: True when retrying the identical request can never succeed.
    permanent: bool = False

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code

    @property
    def kind(self) -> str:
        return type(self).__name__


class PermanentSourceError(SourceError):
    """Bad request / bad filter / unknown identifier. Retrying is pointless."""

    permanent = True


class TransientSourceError(SourceError):
    """Rate limited or upstream fault. Back off and retry."""

    permanent = False


class RateLimitedError(TransientSourceError):
    """429 specifically, so the runner can honour Retry-After."""

    def __init__(
        self, message: str, *, status_code: int | None = 429, retry_after: float | None = None
    ) -> None:
        super().__init__(message, status_code=status_code)
        self.retry_after = retry_after


@dataclass(frozen=True)
class FetchPage:
    """One page of upstream results."""

    records: list[dict[str, Any]]
    next_cursor: str | None
    #: Total matches reported by the source, when it reports one. Informational only.
    total_available: int | None = None


@dataclass
class MappedRecord:
    """A raw upstream record mapped onto the platform's document model."""

    source_record_id: str
    values: dict[str, Any]
    #: Non-fatal problems with this record (e.g. missing abstract). Recorded, not raised.
    notes: list[str] = field(default_factory=list)


class SourceConnector(ABC):
    """Fetches records from one evidence source and maps them to documents."""

    #: Stable identifier used in the `sources` table.
    name: str
    #: Human description recorded on the source row.
    base_url: str
    source_type: str = "api"
    access_method: str = "REST"

    @abstractmethod
    def fetch_page(self, *, cursor: str | None, limit: int) -> FetchPage:
        """Fetch up to `limit` raw records starting at `cursor`."""

    @abstractmethod
    def map_record(self, record: dict[str, Any]) -> MappedRecord:
        """Map one raw upstream record to document fields. Must not perform I/O."""

    def describe_config(self, **config: Any) -> dict[str, Any]:
        """Non-secret configuration recorded on the `sources` row."""
        return dict(config)
