"""Persistence for ingested documents.

Two invariants live here:

* **Idempotency.** Re-running an ingestion job must not duplicate a record. This is
  enforced twice: a lookup on ``(source_id, source_record_id)`` before insert, and a
  database ``UNIQUE`` constraint behind it so a race cannot slip past the check.
* **A re-fetch must not silently overwrite history.** When the upstream record has
  genuinely changed, the previous state is snapshotted into ``document_versions``
  before the columns are updated. An unchanged re-fetch writes nothing at all.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Document, DocumentVersion, Source

# Excluded from the change-detection hash: raw_metadata is large and includes
# upstream "updated_date" churn, and processing_status is ours, not the source's.
_HASH_EXCLUDED = {"raw_metadata", "processing_status"}

# Columns captured into a document_versions snapshot when a record changes.
_SNAPSHOT_COLUMNS = (
    "title",
    "abstract",
    "document_type",
    "publication_date",
    "source_url",
    "license",
    "attribution",
    "doi",
    "patent_number",
)


@dataclass
class UpsertOutcome:
    document: Document
    created: bool
    changed: bool


def content_hash(values: dict[str, Any]) -> str:
    """Stable fingerprint of the fields that matter for change detection."""
    payload = {key: value for key, value in values.items() if key not in _HASH_EXCLUDED}
    blob = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def get_or_create_source(
    session: Session,
    *,
    name: str,
    base_url: str,
    source_type: str,
    access_method: str,
    config: dict[str, Any] | None = None,
) -> tuple[Source, bool]:
    """Return (source, created). Keeps connector runs from creating duplicates."""
    source = session.scalar(select(Source).where(Source.name == name))
    if source is not None:
        # Refresh the recorded configuration rather than freezing the first run's.
        # It describes how this source is retrieved *now* - filters, page size,
        # which upstream resource ids - and the sources page displays it. Leaving
        # it untouched meant a corrected setting never appeared: the data.gov.in
        # row kept advertising the API key that had been pasted into the resource
        # list, so the UI showed a configuration the connector no longer used.
        if config and config != source.config:
            source.config = config
            session.flush()
        return source, False

    source = Source(
        name=name,
        base_url=base_url,
        source_type=source_type,
        access_method=access_method,
        config=config or {},
    )
    session.add(source)
    session.flush()
    return source, True


def _next_version(session: Session, document_id: UUID) -> int:
    current = session.scalar(
        select(func.max(DocumentVersion.version)).where(
            DocumentVersion.document_id == document_id
        )
    )
    return int(current or 0) + 1


def upsert_document(
    session: Session,
    *,
    source_id: UUID,
    source_record_id: str,
    values: dict[str, Any],
) -> UpsertOutcome:
    """Insert or update one document keyed on (source_id, source_record_id)."""
    existing = session.scalar(
        select(Document).where(
            Document.source_id == source_id,
            Document.source_record_id == source_record_id,
        )
    )
    fingerprint = content_hash(values)

    if existing is None:
        document = Document(
            source_id=source_id,
            source_record_id=source_record_id,
            content_hash=fingerprint,
            **values,
        )
        session.add(document)
        session.flush()
        return UpsertOutcome(document=document, created=True, changed=True)

    if existing.content_hash == fingerprint:
        # Same upstream content: touch nothing, so re-runs are cheap and quiet.
        return UpsertOutcome(document=existing, created=False, changed=False)

    # Upstream changed: keep what we had before overwriting it.
    snapshot = {column: str(getattr(existing, column)) for column in _SNAPSHOT_COLUMNS}
    session.add(
        DocumentVersion(
            document_id=existing.id,
            version=_next_version(session, existing.id),
            snapshot=snapshot,
        )
    )

    for key, value in values.items():
        setattr(existing, key, value)
    existing.content_hash = fingerprint
    session.flush()
    return UpsertOutcome(document=existing, created=False, changed=True)