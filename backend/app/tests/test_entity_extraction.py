"""Phase 5 unit tests: dictionary extraction, no database required.

The matcher is pure logic against a fake session, so these run everywhere and
fast. Database-backed behaviour (constraints, idempotency under the unique
index) is covered in test_entities_api.py against the real database.
"""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

from app.services.entity_linking.extractor import (
    STOP_FORMS,
    EntityExtractor,
    load_dictionary,
)


class _FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


class _FakeSession:
    """Just enough of Session for load_dictionary()."""

    def __init__(self, rows):
        self._rows = rows
        self.executed = 0

    def execute(self, *_args, **_kwargs):
        self.executed += 1
        return _FakeResult(self._rows)


def _entity_row(name, aliases=(), entity_type="mineral"):
    return (entity_type, name, list(aliases), uuid4())


def test_stop_forms_are_not_matchable():
    assert "li" in STOP_FORMS


def test_load_dictionary_includes_aliases_and_skips_stop_forms():
    rows = [_entity_row("Lithium", aliases=["Li", "lithium carbonate"])]
    session = _FakeSession(rows)
    entries = load_dictionary(session)  # type: ignore[arg-type]
    surfaces = {entry.surface for entry in entries}
    assert surfaces == {"Lithium", "lithium carbonate"}  # "Li" is a stop form
    assert all(entry.entity_type == "mineral" for entry in entries)


def test_extract_finds_title_and_abstract_separately():
    uid = str(uuid4())
    rows = [(  # noqa: FURB - readability: single tuple row for one entity
        "mineral",
        "Cobalt",
        [],
        uid,
    )]
    extractor = EntityExtractor(_FakeSession(rows))  # type: ignore[arg-type]
    document = SimpleNamespace(
        title="Cobalt recycling pathways",
        abstract="Recovery of cobalt from battery waste.",
    )
    mentions = extractor.extract(document)
    by_location = {m.location: m for m in mentions}
    assert set(by_location) == {"title", "abstract"}
    assert by_location["title"].evidence_text == "Cobalt"
    assert by_location["abstract"].evidence_text == "cobalt"  # verbatim surface
    assert by_location["title"].entity_id == uid


def test_word_boundaries_prevent_substring_matches():
    uid = str(uuid4())
    rows = [("mineral", "Tin", [], uid)]
    extractor = EntityExtractor(_FakeSession(rows))  # type: ignore[arg-type]
    document = SimpleNamespace(
        # Every word here contains the literal substring "tin" but none is the
        # element: Testing, sorting, tinting, stations.
        title="Testing sorting and tinting stations",
        abstract="A tint becomes tin.",
    )
    mentions = extractor.extract(document)
    # Only the standalone "tin" (even followed by punctuation) matches.
    assert [(m.location, m.evidence_text) for m in mentions] == [("abstract", "tin")]


def test_longest_surface_wins_over_substring_entity():
    """Alias 'lithium iron phosphate' must beat a bare 'iron' entity."""
    iron_id = str(uuid4())
    lfp_id = str(uuid4())
    rows = [
        ("mineral", "Iron", [], iron_id),
        ("mineral", "Lithium iron phosphate", ["LiFePO4", "lithium iron phosphate"], lfp_id),
    ]
    extractor = EntityExtractor(_FakeSession(rows))  # type: ignore[arg-type]
    document = SimpleNamespace(
        title="Degradation of lithium iron phosphate cathodes",
        abstract=None,
    )
    mentions = extractor.extract(document)
    matched = {m.entity_id for m in mentions}
    assert matched == {lfp_id}  # iron is shadowed by the longer alias
    assert mentions[0].evidence_text == "lithium iron phosphate"


def test_confidence_prior_depends_on_entity_type():
    rows = [
        ("mineral", "Nickel", [], uuid4()),
        ("institution", "CSIR Labs", [], uuid4()),
    ]
    extractor = EntityExtractor(_FakeSession(rows))  # type: ignore[arg-type]
    mineral_mention = extractor.extract(SimpleNamespace(title="Nickel", abstract=None))[0]
    inst_mention = extractor.extract(SimpleNamespace(title="CSIR Labs", abstract=None))[0]
    assert extractor.confidence_for(mineral_mention) > extractor.confidence_for(inst_mention)


def test_empty_fields_produce_no_mentions():
    uid = str(uuid4())
    rows = [("mineral", "Graphite", [], uid)]
    extractor = EntityExtractor(_FakeSession(rows))  # type: ignore[arg-type]
    document = SimpleNamespace(title="", abstract=None)
    assert extractor.extract(document) == []


def test_same_entity_in_both_fields_is_two_mentions_one_per_location():
    uid = str(uuid4())
    rows = [("mineral", "Manganese", [], uid)]
    extractor = EntityExtractor(_FakeSession(rows))  # type: ignore[arg-type]
    document = SimpleNamespace(title="Manganese oxides", abstract="Manganese recovery.")
    locations = sorted(m.location for m in extractor.extract(document))
    assert locations == ["abstract", "title"]