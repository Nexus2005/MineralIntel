"""Persistence for Phase 5 entity extraction.

Two invariants live here:

* **Idempotency.** Re-running extraction must not duplicate links. Enforced by
  a lookup before insert plus the database unique constraint
  ``uq_document_entities_doc_entity_location`` (NULLS NOT DISTINCT) behind it.
* **Every link carries its evidence.** Rows are written with the verbatim
  span and where it came from, or they are not written at all.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Document, DocumentEntity, Entity
from app.services.entity_linking.extractor import DictionaryEntry, EntityExtractor, load_dictionary

# Extraction method recorded on every link this module creates.
EXTRACTION_METHOD = "dictionary"
# mention_type: the surface form literally occurs in the stored text, so the
# document *itself* states the mention; nothing is inferred here.
MENTION_TYPE = "explicit"


@dataclass
class ExtractionStats:
    documents_scanned: int
    documents_processed: int
    links_created: int
    links_existing: int
    #: Documents that raised and were marked `failed` rather than aborting the sweep.
    documents_failed: int = 0


def get_or_create_entity(
    session: Session,
    *,
    entity_type: str,
    canonical_name: str,
    aliases: list[str] | None = None,
) -> tuple[Entity, bool]:
    """Return (entity, created); resolution is (type, normalized_name)."""
    normalized = " ".join(canonical_name.casefold().split())
    entity = session.scalar(
        select(Entity).where(
            Entity.entity_type == entity_type, Entity.normalized_name == normalized
        )
    )
    if entity is not None:
        # Merge unseen surface forms into aliases so future runs match them.
        if aliases:
            known = set(entity.aliases or [])
            fresh = [a for a in aliases if a not in known and a != entity.canonical_name]
            if fresh:
                entity.aliases = sorted(known | set(fresh))
        return entity, False

    entity = Entity(
        entity_type=entity_type,
        canonical_name=canonical_name,
        normalized_name=normalized,
        aliases=sorted({a for a in (aliases or []) if a != canonical_name}),
    )
    session.add(entity)
    session.flush()  # assign id before callers link documents
    return entity, True


def link_document_to_entity(
    session: Session,
    *,
    document_id: UUID,
    entity_id: UUID,
    evidence_text: str | None,
    evidence_location: str | None,
    extraction_method: str = EXTRACTION_METHOD,
    confidence: float | None = None,
    mention_type: str = MENTION_TYPE,
) -> tuple[DocumentEntity | None, bool]:
    """Insert one link if absent. Returns (row, created).

    Absence is checked in two places, because a document may mention the same
    entity several times in one field and this function is called once per
    mention within a single transaction:

    * ``session.new`` — pending inserts from this transaction. The session runs
      with ``autoflush=False``, so a plain SELECT would NOT see them and the
      batch flush would violate ``uq_document_entities_doc_entity_location``
      (caught live: one abstract mentioning "lithium" five times produced five
      pending rows with the same key).
    * the database — links persisted by earlier runs (committed visibility).

    The first mention in a field wins: repeated mentions of the same entity in
    the same location collapse into one link carrying the first evidence span.
    """
    for obj in session.new:
        if (
            isinstance(obj, DocumentEntity)
            and obj.document_id == document_id
            and obj.entity_id == entity_id
            and obj.evidence_location == evidence_location
        ):
            return obj, False

    existing = session.scalar(
        select(DocumentEntity).where(
            DocumentEntity.document_id == document_id,
            DocumentEntity.entity_id == entity_id,
            DocumentEntity.evidence_location == evidence_location,
        )
    )
    if existing is not None:
        return existing, False

    # Guard against values that would violate ck_document_entities_extraction_method.
    if extraction_method not in ("dictionary", "rule", "ner", "llm", "manual"):
        extraction_method = EXTRACTION_METHOD

    row = DocumentEntity(
        document_id=document_id,
        entity_id=entity_id,
        mention_type=mention_type,
        evidence_text=evidence_text,
        evidence_location=evidence_location,
        extraction_method=extraction_method,
        confidence=confidence,
        review_status="auto",
    )
    session.add(row)
    return row, True


def extract_for_document(
    session: Session,
    document: Document,
    *,
    dictionary: list[DictionaryEntry] | None = None,
) -> dict[str, Any]:
    """Match one document against the dictionary and persist its links.

    Nothing is written when there are no mentions; the document keeps its
    status so a future, richer dictionary can pick it up again.

    ``dictionary`` lets a caller sweeping many documents supply one already-loaded
    dictionary, instead of paying a query per document.
    """
    extractor = EntityExtractor(session, dictionary=dictionary)
    mentions = extractor.extract(document)

    created = 0
    existing = 0
    for mention in mentions:
        row, was_created = link_document_to_entity(
            session,
            document_id=document.id,
            entity_id=UUID(mention.entity_id),
            evidence_text=mention.evidence_text,
            evidence_location=mention.location,
            confidence=extractor.confidence_for(mention),
        )
        if was_created:
            created += 1
        else:
            existing += 1

    if created or existing:
        document.processing_status = "processed"

    return {
        "document_id": str(document.id),
        "mentions": len(mentions),
        "created": created,
        "existing": existing,
    }


def extract_pending_documents(
    session: Session, *, limit: int | None = None, document_id: UUID | None = None
) -> ExtractionStats:
    """Run extraction over pending documents; idempotent and re-runnable.

    Each document is written in its own SAVEPOINT and committed immediately.
    This is a deliberate departure from "one transaction for the whole sweep",
    and both halves of it fixed real failures observed against the live stack:

    * **A short transaction cannot be dropped while idle.** The sweep spends
      most of its wall clock doing dictionary matching in Python between
      queries, so a single transaction stayed open - and idle - for minutes. The
      pooled connection behind it was then reclaimed, leaving the server "idle
      in transaction" waiting for a command the client would never send, while
      the client blocked forever in recv() with ~2s of CPU and no error
      anywhere. The connection now returns to the pool between documents.
    * **Progress survives an interruption.** Committing once at the end meant an
      interrupted sweep rolled every document back to `pending`, so repeated
      runs appeared to write nothing at all. Each document now lands as it
      completes and a re-run resumes where the last one stopped.

    A single bad document follows the same policy as ingestion: it is recorded
    (marked `failed` with the error) and never aborts the run.
    """
    stmt = (
        select(Document)
        .where(Document.processing_status == "pending")
        .order_by(Document.created_at)
    )
    if document_id is not None:
        stmt = (
            select(Document)
            .where(Document.id == document_id)
            .order_by(Document.created_at)
        )
    if limit is not None:
        stmt = stmt.limit(limit)

    documents = session.scalars(stmt).all()
    stats = ExtractionStats(
        documents_scanned=len(documents),
        documents_processed=0,
        links_created=0,
        links_existing=0,
    )

    # One dictionary read for the whole sweep. Each document used to build its own
    # EntityExtractor and issue its own SELECT, so a 700-record sweep made ~700
    # needless round-trips - each one another chance to meet the pooler desync
    # described above, and most of the sweep's wall clock.
    dictionary: list[DictionaryEntry] = load_dictionary(session)

    for document in documents:
        try:
            with session.begin_nested():  # SAVEPOINT: one bad document, not one bad run
                result = extract_for_document(session, document, dictionary=dictionary)
        except Exception as exc:  # noqa: BLE001 - mirror the ingestion runner's policy
            stats.documents_failed += 1
            session.rollback()
            document.processing_status = "failed"
            document.processing_error = str(exc)[:500]
            session.commit()
            continue

        session.commit()
        if result["created"] or result["existing"]:
            stats.documents_processed += 1
        stats.links_created += result["created"]
        stats.links_existing += result["existing"]

    return stats