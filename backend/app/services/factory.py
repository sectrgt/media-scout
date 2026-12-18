"""
Service factory — creates configured client instances from database config.

This is the central place where all service clients are instantiated.
It reads configuration from the database (set by the setup wizard) and
creates the appropriate client objects.
"""

from __future__ import annotations

import logging
from typing import Any

from app.core.database import get_config_value
from app.services.plex_client import PlexClient
from app.services.tmdb_client import TMDbClient
from app.services.overseerr_client import OverseerrClient
from app.services.radarr_client import RadarrClient
from app.services.sonarr_client import SonarrClient
from app.services.llm_client import LLMClient

logger = logging.getLogger(__name__)


async def get_plex_client() -> PlexClient | None:
    """Create a Plex client from stored configuration."""
    url = await get_config_value("plex_url")
    token = await get_config_value("plex_token")
    if not url or not token:
        return None
    return PlexClient(url=url, token=token)


async def get_tmdb_client() -> TMDbClient | None:
    """Create a TMDb client from stored configuration."""
    api_key = await get_config_value("tmdb_api_key")
    if not api_key:
        return None
    return TMDbClient(api_key=api_key)


async def get_overseerr_client() -> OverseerrClient | None:
    """Create an Overseerr client from stored configuration."""
    url = await get_config_value("overseerr_url")
    api_key = await get_config_value("overseerr_api_key")
    if not url or not api_key:
        return None
    return OverseerrClient(url=url, api_key=api_key)


async def get_radarr_client() -> RadarrClient | None:
    """Create a Radarr client from stored configuration."""
    url = await get_config_value("radarr_url")
    api_key = await get_config_value("radarr_api_key")
    if not url or not api_key:
        return None
    return RadarrClient(url=url, api_key=api_key)


async def get_sonarr_client() -> SonarrClient | None:
    """Create a Sonarr client from stored configuration."""
    url = await get_config_value("sonarr_url")
    api_key = await get_config_value("sonarr_api_key")
    if not url or not api_key:
        return None
    return SonarrClient(url=url, api_key=api_key)


async def get_llm_client() -> LLMClient | None:
    """Create an LLM client from stored configuration."""
    enabled = await get_config_value("llm_enabled", "false")
    if enabled != "true":
        return None

    provider = await get_config_value("llm_provider", "openai_compatible")
    endpoint = await get_config_value("llm_endpoint", "")
    api_key = await get_config_value("llm_api_key", "")
    model = await get_config_value("llm_model", "")

    if not model:
        return None

    return LLMClient(
        provider=provider,
        endpoint=endpoint,
        api_key=api_key,
        model=model,
    )
