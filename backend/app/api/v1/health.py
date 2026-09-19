"""Health endpoints.

`/health` is liveness only (Phase 0). `/health/db` is readiness: it proves the
configured database is actually reachable, and reports the failure honestly
instead of pretending the service is fine.
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import settings
from app.core.db import engine

router = APIRouter()


@router.get("/health")
def health():
    """Liveness: the API process is up and serving requests."""
    return {"status": "ok", "env": settings.app_env}


@router.get("/health/db")
def health_db():
    """Readiness: confirm a real connection to the configured database."""
    try:
        with engine.connect() as connection:
            database = connection.execute(text("select current_database()")).scalar()
            version = connection.execute(text("show server_version")).scalar()
        return {"status": "ok", "database": database, "server_version": version}
    except Exception as exc:  # noqa: BLE001 - the failure reason *is* the payload
        return JSONResponse(
            status_code=503,
            content={
                "status": "unavailable",
                "error_type": type(exc).__name__,
                "detail": str(exc).splitlines()[0][:200],
            },
        )
