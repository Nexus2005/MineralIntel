"""MineralIntel FastAPI application entrypoint."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.agent import router as agent_router
from app.api.v1.alerts import router as alerts_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.assistant import router as assistant_router
from app.api.v1.catalog import router as catalog_router
from app.api.v1.entities import router as entities_router
from app.api.v1.gaps import router as gaps_router
from app.api.v1.graph import router as graph_router
from app.api.v1.health import router as health_router
from app.api.v1.ingestion import router as ingestion_router
from app.api.v1.media import router as media_router
from app.api.v1.records import router as records_router
from app.api.v1.research import router as research_router
from app.api.v1.site_content import router as site_content_router
from app.core.config import settings

STATIC_DIR = Path(__file__).resolve().parents[2] / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="MineralIntel API",
    version="0.1.0",
    description=(
        "Evidence-backed intelligence for India's critical-minerals ecosystem. "
        "Not a mineral-deposit prediction system."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1")
app.include_router(records_router, prefix="/api/v1")
app.include_router(entities_router, prefix="/api/v1")
app.include_router(graph_router, prefix="/api/v1")
app.include_router(ingestion_router, prefix="/api/v1")
app.include_router(assistant_router, prefix="/api/v1")
app.include_router(analytics_router, prefix="/api/v1")
app.include_router(catalog_router, prefix="/api/v1")
app.include_router(gaps_router, prefix="/api/v1")
app.include_router(research_router, prefix="/api/v1")
app.include_router(alerts_router, prefix="/api/v1")
app.include_router(site_content_router, prefix="/api/v1")
app.include_router(media_router, prefix="/api/v1")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def root():
    return {
        "name": "MineralIntel API",
        "version": app.version,
        "docs": "/docs",
        "health": "/api/v1/health",
    }
