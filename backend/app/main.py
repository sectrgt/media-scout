"""
MediaScout — Application entry point.

AI-powered media recommendation engine for Plex + Overseerr/Radarr/Sonarr.
Deterministic-first scoring with optional LLM enhancement.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.api import api_router
from app.core.config import settings
from app.core.database import init_db
from app.core.logging import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown."""
    setup_logging()
    await init_db()
    # Start scheduler if enabled
    from app.scheduler.scheduler import start_scheduler

    scheduler = await start_scheduler()
    app.state.scheduler = scheduler
    yield
    # Shutdown
    if scheduler:
        scheduler.shutdown(wait=False)


app = FastAPI(
    title="MediaScout",
    description="AI-powered media recommendation engine for Plex + Overseerr/Radarr/Sonarr",
    version="0.1.0",
    license_info={"name": "MIT", "url": "https://opensource.org/license/mit"},
    lifespan=lifespan,
)

# CORS — allow frontend in dev mode; in production behind Traefik it's same-origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routes
app.include_router(api_router, prefix="/api")

# Health check
@app.get("/healthz", tags=["health"])
async def healthz():
    """Liveness probe."""
    return {"status": "ok", "version": "0.1.0"}


@app.get("/", tags=["health"])
async def root():
    """Root — serve SPA or redirect to docs."""
    frontend_dist = Path(__file__).parent / "frontend_dist"
    if frontend_dist.exists():
        return StaticFiles(directory=frontend_dist, html=True)
    return {"name": "MediaScout", "docs": "/docs", "health": "/healthz"}


# Serve static frontend files if they exist (production Docker build)
_frontend_path = Path(__file__).parent / "frontend_dist"
if _frontend_path.exists():
    app.mount("/app", StaticFiles(directory=_frontend_path, html=True), name="frontend")
