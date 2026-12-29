"""SQLAlchemy models.

Importing this package imports every model, which is what allows
`Base.metadata` to be complete for Alembic autogeneration and for
`create_all` in tests. Keep this list in sync when adding a model.
"""

from app.models.alert import ALERT_FREQUENCIES, ALERT_TYPES, Alert
from app.models.audit_log import AuditLog
from app.models.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.document import DOCUMENT_TYPES, PROCESSING_STATUSES, Document
from app.models.document_entity import DocumentEntity
from app.models.document_version import DocumentVersion
from app.models.entity import ENTITY_TYPES, Entity
from app.models.entity_relationship import EntityRelationship
from app.models.ingestion_job import IngestionJob
from app.models.relationship_evidence import RelationshipEvidence
from app.models.research_session import (
    ANALYSIS_MODES,
    SESSION_STATUSES,
    ResearchEvidence,
    ResearchSession,
)
from app.models.site_content import VALUE_TYPES, SiteContent
from app.models.source import Source

__all__ = [
    "ALERT_FREQUENCIES",
    "ALERT_TYPES",
    "ANALYSIS_MODES",
    "Alert",
    "AuditLog",
    "Base",
    "CreatedAtMixin",
    "DOCUMENT_TYPES",
    "Document",
    "DocumentEntity",
    "DocumentVersion",
    "ENTITY_TYPES",
    "Entity",
    "EntityRelationship",
    "IngestionJob",
    "PROCESSING_STATUSES",
    "RelationshipEvidence",
    "ResearchEvidence",
    "ResearchSession",
    "SESSION_STATUSES",
    "SiteContent",
    "Source",
    "TimestampMixin",
    "UUIDPrimaryKeyMixin",
    "VALUE_TYPES",
]
