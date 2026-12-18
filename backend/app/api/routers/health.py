"""
Health check router — system status, service connectivity, job state.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import settings
from app.core.database import get_config_value

router = APIRouter()


@router.get("", summary="Full health check")
async def health_check():
    """Return overall system health including configured service connectivity status."""
    # Check which services are configured
    plex_configured = bool(await get_config_value("plex_url"))
    overseerr_configured = bool(await get_config_value("overseerr_url"))
    radarr_configured = bool(await get_config_value("radarr_url"))
    sonarr_configured = bool(await get_config_value("sonarr_url"))
    tmdb_configured = bool(await get_config_value("tmdb_api_key"))
    llm_configured = bool(await get_config_value("llm_enabled", "false"))

    setup_complete = all([plex_configured, overseerr_configured, tmdb_configured])

    return {
        "status": "ok" if setup_complete else "needs_setup",
        "version": settings.version,
        "services": {
            "plex": {"configured": bool(plex_configured)},
            "overseerr": {"configured": bool(overseerr_configured)},
            "radarr": {"configured": bool(radarr_configured)},
            "sonarr": {"configured": bool(sonarr_configured)},
            "tmdb": {"configured": bool(tmdb_configured)},
            "llm": {"configured": bool(llm_configured), "enabled": llm_configured == "true"},
        },
        "setup_complete": setup_complete,
    }
