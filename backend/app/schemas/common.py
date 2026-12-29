"""Shared response primitives for the MineralIntel read API.

Every model in this package exists so that the OpenAPI document the frontend is
typed against is the *actual* shape the database produces. Two conventions are
deliberate:

* Anything the schema does not guarantee to be present is ``| None``. The UI must
  be able to tell "not available" from "zero", so a missing abstract is ``null``
  and never an empty string.
* Nothing here invents a field. If a screen needs a value the corpus cannot
  supply (mineral descriptions, TRL, legal status) the field simply does not
  exist and the frontend renders "Not available".
"""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ApiModel(BaseModel):
    """Base for every response model.

    ``from_attributes`` lets a model be built straight from an ORM row; ``extra``
    is left permissive so adding a column never breaks a running client.
    """

    model_config = ConfigDict(from_attributes=True)


class Page(ApiModel, Generic[T]):
    """A slice of a larger collection.

    ``total`` always counts every matching row, not just the returned page, so
    pagination controls can be rendered without a second request.
    """

    total: int = Field(ge=0, description="Rows matching the filter, ignoring limit/offset")
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    items: list[T]


class CountItem(ApiModel):
    """One labelled count: a chart bar, a list row, a facet value."""

    key: str = Field(description="Stable identifier (row value in the database)")
    label: str = Field(description="Human-readable form for display")
    count: int = Field(ge=0)


class YearCount(ApiModel):
    year: int
    count: int = Field(ge=0)


class NamedRef(ApiModel):
    """A link target: the id the UI navigates to, plus enough to render a chip."""

    id: str
    name: str
    entity_type: str | None = None


class SourceRef(ApiModel):
    id: str
    name: str
    source_type: str


class RecordCard(ApiModel):
    """A document rendered as a list row. Mirrors the search-result contract."""

    id: str
    document_type: str
    title: str
    abstract: str | None = None
    publication_date: str | None = None
    source_url: str | None = None
    doi: str | None = None
    patent_number: str | None = None
    processing_status: str
    source: SourceRef


class EvidenceSpan(ApiModel):
    """A verbatim span that justifies one document↔entity link."""

    document_id: str
    title: str
    publication_date: str | None = None
    mention_type: str
    extraction_method: str
    confidence: float | None = None
    review_status: str
    evidence_text: str | None = None
    evidence_location: str | None = None
    excerpt: str | None = Field(
        default=None, description="evidence_text widened with surrounding context"
    )
    evidence_url: str | None = Field(
        default=None, description="Link back to the record this span came from"
    )


class RelatedCounts(ApiModel):
    """How many records and entities of each class touch one catalog entity."""

    documents_total: int = Field(ge=0)
    documents_by_type: dict[str, int] = Field(default_factory=dict)
    technologies: int = Field(ge=0)
    organisations: int = Field(ge=0)
    minerals: int = Field(ge=0)
    relationships: int = Field(ge=0, description="Edges in the evidence graph touching this entity")


class CoverageNote(ApiModel):
    """A stated limitation. Rendered verbatim so it cannot drift from the data."""

    code: str
    message: str
    affected: int = Field(default=0, ge=0)
