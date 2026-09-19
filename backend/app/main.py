"""MineralIntel FastAPI application entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.assistant import router as assistant_router
from app.api.v1.health import router as health_router
from app.api.v1.ingestion import router as ingestion_router
from app.api.v1.records import router as records_router
from app.core.config import settings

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
app.include_router(records_router, prefix="/api/v1")
app.include_router(ingestion_router, prefix="/api/v1")
app.include_router(assistant_router, prefix="/api/v1")


@app.get("/")
def root():
    return {
        "name": "MineralIntel API",
        "version": app.version,
        "docs": "/docs",
        "health": "/api/v1/health",
    }
