"""Schema tests that need no database server.

These compile the SQLAlchemy metadata into PostgreSQL DDL, which catches dialect
mistakes - invalid types, an illegal generated-column expression, or an index
option the dialect does not understand - before any migration is applied. They
also configure the ORM mappers, which fails loudly if a relationship cannot be
resolved (for example a missing import).
"""

from __future__ import annotations

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import configure_mappers
from sqlalchemy.schema import CreateIndex, CreateTable

from app.models import Base

EXPECTED_TABLES = {
    "alerts",
    "audit_logs",
    "document_entities",
    "document_versions",
    "documents",
    "entities",
    "entity_relationships",
    "ingestion_jobs",
    "relationship_evidence",
    "research_evidence",
    "research_sessions",
    "site_contents",
    "sources",
}


def test_expected_tables_are_registered():
    assert set(Base.metadata.tables) == EXPECTED_TABLES


def test_orm_mappers_configure_cleanly():
    # Raises on an unresolvable relationship, e.g. a model that was never imported.
    configure_mappers()


@pytest.mark.parametrize("table_name", sorted(EXPECTED_TABLES))
def test_table_ddl_compiles_for_postgresql(table_name):
    table = Base.metadata.tables[table_name]
    # CreateTable DDL begins with a newline, hence strip() before the prefix check.
    ddl = str(CreateTable(table).compile(dialect=postgresql.dialect())).strip()
    assert ddl.startswith("CREATE TABLE")


@pytest.mark.parametrize("table_name", sorted(EXPECTED_TABLES))
def test_index_ddl_compiles_for_postgresql(table_name):
    table = Base.metadata.tables[table_name]
    for index in table.indexes:
        ddl = str(CreateIndex(index).compile(dialect=postgresql.dialect()))
        # Unique indexes compile as "CREATE UNIQUE INDEX".
        assert "CREATE" in ddl and "INDEX" in ddl


def test_search_vector_is_a_stored_generated_column():
    """Full-text search is maintained by PostgreSQL, not by trigger code."""
    ddl = str(CreateTable(Base.metadata.tables["documents"]).compile(dialect=postgresql.dialect()))
    assert "to_tsvector" in ddl
    assert "GENERATED ALWAYS AS" in ddl
    assert "STORED" in ddl


def test_search_vector_index_is_gin():
    table = Base.metadata.tables["documents"]
    gin_indexes = [i for i in table.indexes if i.name == "ix_documents_search_vector"]
    assert len(gin_indexes) == 1
    assert gin_indexes[0].dialect_options["postgresql"]["using"] == "gin"


def test_identity_constraints_are_enforced_in_schema():
    """Idempotency and entity resolution must be database-level guarantees."""
    documents = Base.metadata.tables["documents"]
    unique_sets = [
        tuple(sorted(c.name for c in constraint.columns))
        for constraint in documents.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    ]
    assert ("source_id", "source_record_id") in unique_sets

    entities = Base.metadata.tables["entities"]
    entity_unique_sets = [
        tuple(sorted(c.name for c in constraint.columns))
        for constraint in entities.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    ]
    assert ("entity_type", "normalized_name") in entity_unique_sets


def test_no_self_loop_relationships():
    table = Base.metadata.tables["entity_relationships"]
    checks = [
        constraint.sqltext.text
        for constraint in table.constraints
        if constraint.__class__.__name__ == "CheckConstraint"
    ]
    assert any("subject_entity_id <> object_entity_id" in text for text in checks)


def test_provenance_columns_exist_on_documents():
    columns = Base.metadata.tables["documents"].columns
    for required in (
        "source_id",
        "source_record_id",
        "source_url",
        "retrieved_at",
        "raw_metadata",
        "license",
        "content_hash",
        "normalized_title",
    ):
        assert required in columns, f"documents is missing provenance column {required!r}"