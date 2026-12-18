"""
Health check router — system status, service connectivity, job state.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter

from app.core.config import settings
from app.core.database import get_config_value
from app.services.factory import (
    get_plex_client,
    get_tmdb_client,
    get_overseerr_client,
    get_radarr_client,
    get_sonarr_client,
    get_llm_client,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("", summary="Full health check")
async def health_check():
    """Return overall system health including configured service connectivity status."""
    plex_configured = bool(await get_config_value("plex_url"))
    overseerr_configured = bool(await get_config_value("overseerr_url"))
    radarr_configured = bool(await get_config_value("radarr_url"))
    sonarr_configured = bool(await get_config_value("sonarr_url"))
    tmdb_configured = bool(await get_config_value("tmdb_api_key"))
    llm_configured = (await get_config_value("llm_enabled", "false")) == "true"

    setup_complete = bool(plex_configured and overseerr_configured and tmdb_configured)

    # Quick connectivity checks (non-blocking, just test if we can create clients)
    service_status: dict[str, dict[str, bool | str]] = {}
    for name, configured in {
        "plex": plex_configured,
        "overseerr": overseerr_configured,
        "radarr": radarr_configured,
        "sonarr": sonarr_configured,
        "tmdb": tmdb_configured,
    }.items():
        service_status[name] = {"configured": configured}

    service_status["llm"] = {
        "configured": bool(llm_configured),
        "enabled": llm_configured,
    }

    return {
        "status": "ok" if setup_complete else "needs_setup",
        "version": settings.version,
        "services": service_status,
        "setup_complete": setup_complete,
    }


@router.get("/services", summary="Test all service connections")
async def test_all_services():
    """Test connectivity to all configured services and return results."""
    results = {}

    # Plex
    plex = await get_plex_client()
    if plex:
        results["plex"] = await plex.test_connection()
        await plex.close()
    else:
        results["plex"] = {"success": False, "error": "Not configured"}

    # TMDb
    tmdb = await get_tmdb_client()
    if tmdb:
        results["tmdb"] = await tmdb.test_connection()
        await tmdb.close()
    else:
        results["tmdb"] = {"success": False, "error": "Not configured"}

    # Overseerr
    overseerr = await get_overseerr_client()
    if overseerr:
        results["overseerr"] = await overseerr.test_connection()
        await overseerr.close()
    else:
        results["overseerr"] = {"success": False, "error": "Not configured"}

    # Radarr
    radarr = await get_radarr_client()
    if radarr:
        results["radarr"] = await radarr.test_connection()
        await radarr.close()
    else:
        results["radarr"] = {"success": False, "error": "Not configured"}

    # Sonarr
    sonarr = await get_sonarr_client()
    if sonarr:
        results["sonarr"] = await sonarr.test_connection()
        await sonarr.close()
    else:
        results["sonarr"] = {"success": False, "error": "Not configured"}

    # LLM
    llm = await get_llm_client()
    if llm:
        results["llm"] = await llm.test_connection()
        await llm.close()
    else:
        results["llm"] = {"success": False, "error": "Not configured or disabled"}

    return results
