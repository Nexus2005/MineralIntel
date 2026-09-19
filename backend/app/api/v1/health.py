"""Health endpoints.

Phase 0: process health only. Phase 1 adds a database readiness check.
"""

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter()


@router.get("/health")
def health():
    """Liveness: the API process is up and serving requests."""
    return {"status": "ok", "env": settings.app_env}
