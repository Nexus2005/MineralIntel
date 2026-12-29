"""Phase 5 — dictionary-based entity extraction.

Why dictionary matching, not LLM extraction, for the MVP:

* **Deterministic and auditable.** The same document always produces the same
  mentions; a reviewer can re-run the matcher and get identical output.
* **No fabricated evidence.** A match exists only if the exact surface form
  occurs in the stored title/abstract, so the RAG layer can cite the span
  verbatim.
* **Cost and honesty.** No API spend and no confidence theatre: a match is a
  match, the method is recorded as ``dictionary``.

Design constraints from the schema:

* Every link carries ``evidence_text`` (verbatim) and ``evidence_location``
  ("title" or "abstract"). ``evidence_location`` is set only where text
  actually exists.
* Idempotency is delegated to ``uq_document_entities_doc_entity_location``
  (``NULLS NOT DISTINCT``) — see the repository layer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Entity

# Surface forms too short/ambiguous for whole-word matching. "li" is the
# chemical symbol for lithium but is also a syllable in ordinary words
# ("list", "polymers"); the rest are element symbols that collide with
# English words or are meaningless alone in this corpus.
STOP_FORMS = {"li", "zn", "co", "re", "in", "ga", "ge", "as", "sn", "sb"}

# Coarse confidence prior by entity type. A dictionary match proves the
# *surface form* occurred; the prior reflects how ambiguous that type's
# names tend to be. Minerals are specific; institutions are not.
_CONFIDENCE_BY_TYPE = {
    "mineral": 0.9,
    "location": 0.85,
    "technology": 0.8,
    "institution": 0.7,
    "project": 0.7,
    "geological_record": 0.7,
}


@dataclass(frozen=True)
class DictionaryEntry:
    """One matchable surface form bound to its canonical entity."""

    surface: str
    entity_type: str
    entity_id: str
    canonical_name: str


@dataclass(frozen=True)
class Mention:
    """A candidate link between a document and an entity, with its evidence."""

    entity_id: str
    entity_type: str
    canonical_name: str
    surface: str
    location: str  # "title" | "abstract"
    evidence_text: str


def _normalize(name: str) -> str:
    """Casefold + collapse whitespace; mirrors the entity resolution rule."""
    return " ".join(name.casefold().split())


def load_dictionary(session: Session) -> list[DictionaryEntry]:
    """Every matchable surface form currently in the entities table.

    Both canonical names and aliases become entries; stop forms are dropped.
    Sorted longest-first so specific names win over their substrings.
    """
    rows = session.execute(
        select(Entity.entity_type, Entity.canonical_name, Entity.aliases, Entity.id)
    ).all()

    entries: list[DictionaryEntry] = []
    for entity_type, canonical_name, aliases, entity_id in rows:
        forms = {canonical_name, *(a for a in (aliases or []) if isinstance(a, str))}
        for form in forms:
            surface = " ".join(form.split())
            if not surface or _normalize(surface) in STOP_FORMS:
                continue
            entries.append(
                DictionaryEntry(
                    surface=surface,
                    entity_type=entity_type,
                    entity_id=str(entity_id),
                    canonical_name=canonical_name,
                )
            )

    entries.sort(key=lambda e: len(e.surface), reverse=True)
    return entries


class EntityExtractor:
    """Match dictionary entries against a document's title and abstract.

    Longest surface form wins at each position, so for text containing
    "lithium iron phosphate" the alias beats the mineral "iron". Boundary
    matching uses lookarounds rather than ``\\b`` because entity names may
    begin or end with non-word characters.
    """

    def __init__(
        self, session: Session, *, dictionary: list[DictionaryEntry] | None = None
    ) -> None:
        self._session = session
        # A sweep over hundreds of documents must not re-query the dictionary for
        # every one of them: the caller loads it once and shares it. Passing None
        # keeps the lazy, one-shot behaviour that single-document callers want.
        self._entries = dictionary

    @property
    def entries(self) -> list[DictionaryEntry]:
        if self._entries is None:
            self._entries = load_dictionary(self._session)
        return self._entries

    def _match_text(self, text: str, location: str) -> list[Mention]:
        """Scan one field, longest-first, without overlapping matches."""
        if not text:
            return []

        found: list[Mention] = []
        claimed: list[tuple[int, int]] = []

        for entry in self.entries:
            pattern = re.compile(
                r"(?<!\w)" + re.escape(entry.surface) + r"(?!\w)", re.IGNORECASE
            )
            for match in pattern.finditer(text):
                start, end = match.span()
                if any(start < c_end and c_start < end for c_start, c_end in claimed):
                    continue
                claimed.append((start, end))
                found.append(
                    Mention(
                        entity_id=entry.entity_id,
                        entity_type=entry.entity_type,
                        canonical_name=entry.canonical_name,
                        surface=entry.surface,
                        location=location,
                        evidence_text=match.group(0),
                    )
                )
        return found

    def extract(self, document: Any) -> list[Mention]:
        """Candidate mentions for one document, from title then abstract."""
        mentions: list[Mention] = []
        mentions.extend(self._match_text(document.title or "", "title"))
        mentions.extend(self._match_text(document.abstract or "", "abstract"))
        return mentions

    def confidence_for(self, mention: Mention) -> float:
        return _CONFIDENCE_BY_TYPE.get(mention.entity_type, 0.7)
