"""
Setup wizard router — 5-step onboarding with connection testing.

Steps:
1. Plex connection (URL + token or OAuth)
2. Overseerr connection (URL + API key)
3. Radarr/Sonarr connection (URLs + API keys)
4. TMDb API key
5. Optional LLM configuration
6. Admin account creation
"""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.config import settings
from app.core.database import get_config_value, set_config_value
from app.models.schemas import SetupStepResult
from app.services.plex_client import PlexClient
from app.services.tmdb_client import TMDbClient
from app.services.overseerr_client import OverseerrClient
from app.services.radarr_client import RadarrClient
from app.services.sonarr_client import SonarrClient
from app.services.llm_client import LLMClient

logger = logging.getLogger(__name__)

router = APIRouter()


class PlexSetupRequest(BaseModel):
    url: str
    token: str | None = None
    media_server: str = "plex"
    use_oauth: bool = False


class OverseerrSetupRequest(BaseModel):
    url: str
    api_key: str


class ArrSetupRequest(BaseModel):
    radarr_url: str | None = None
    radarr_api_key: str | None = None
    sonarr_url: str | None = None
    sonarr_api_key: str | None = None


class TMDbSetupRequest(BaseModel):
    api_key: str


class LLMSetupRequest(BaseModel):
    provider: str = "openai_compatible"
    endpoint: str = ""
    api_key: str = ""
    model: str = ""
    enabled: bool = False


class AdminSetupRequest(BaseModel):
    """Create initial admin account during setup."""
    username: str
    password: str


@router.post("/plex", response_model=SetupStepResult, summary="Step 1: Configure Plex")
async def setup_plex(req: PlexSetupRequest):
    """Test and save Plex connection."""
    if not req.url:
        return SetupStepResult(step="plex", success=False, message="Plex URL is required")

    # Save config first
    await set_config_value("plex_url", req.url)
    await set_config_value("media_server", req.media_server)
    if req.token:
        await set_config_value("plex_token", req.token)

    # Test connection if we have a token
    if req.token:
        client = PlexClient(url=req.url, token=req.token)
        try:
            result = await client.test_connection()
            if result.get("success"):
                return SetupStepResult(
                    step="plex",
                    success=True,
                    message=f"Connected to Plex server '{result.get('name', 'Unknown')}' (v{result.get('version', '?')})",
                    details=result,
                )
            else:
                return SetupStepResult(
                    step="plex",
                    success=False,
                    message=f"Plex connection failed: {result.get('error', 'Unknown error')}",
                )
        finally:
            await client.close()
    else:
        return SetupStepResult(
            step="plex",
            success=True,
            message="Plex URL saved. Token is required for watch history sync — you can add it later.",
        )


@router.post("/overseerr", response_model=SetupStepResult, summary="Step 2: Configure Overseerr")
async def setup_overseerr(req: OverseerrSetupRequest):
    """Test and save Overseerr connection."""
    if not req.url or not req.api_key:
        return SetupStepResult(step="overseerr", success=False, message="Overseerr URL and API key are required")

    await set_config_value("overseerr_url", req.url)
    await set_config_value("overseerr_api_key", req.api_key)

    client = OverseerrClient(url=req.url, api_key=req.api_key)
    try:
        result = await client.test_connection()
        if result.get("success"):
            return SetupStepResult(
                step="overseerr",
                success=True,
                message=f"Connected to {result.get('app_name', 'Overseerr')} v{result.get('version', '?')}",
                details=result,
            )
        else:
            return SetupStepResult(
                step="overseerr",
                success=False,
                message=f"Overseerr connection failed: {result.get('error', 'Unknown error')}",
            )
    finally:
        await client.close()


@router.post("/arrs", response_model=SetupStepResult, summary="Step 3: Configure Radarr/Sonarr")
async def setup_arrs(req: ArrSetupRequest):
    """Test and save Radarr/Sonarr connections."""
    results = {}

    if req.radarr_url and req.radarr_api_key:
        await set_config_value("radarr_url", req.radarr_url)
        await set_config_value("radarr_api_key", req.radarr_api_key)
        client = RadarrClient(url=req.radarr_url, api_key=req.radarr_api_key)
        try:
            result = await client.test_connection()
            results["radarr"] = result
        finally:
            await client.close()

    if req.sonarr_url and req.sonarr_api_key:
        await set_config_value("sonarr_url", req.sonarr_url)
        await set_config_value("sonarr_api_key", req.sonarr_api_key)
        client = SonarrClient(url=req.sonarr_url, api_key=req.sonarr_api_key)
        try:
            result = await client.test_connection()
            results["sonarr"] = result
        finally:
            await client.close()

    all_success = all(r.get("success", False) for r in results.values()) if results else True
    messages = []
    for name, result in results.items():
        if result.get("success"):
            messages.append(f"{name}: Connected (v{result.get('version', '?')})")
        else:
            messages.append(f"{name}: Failed — {result.get('error', 'Unknown')}")

    return SetupStepResult(
        step="arrs",
        success=all_success,
        message="; ".join(messages) if messages else "No services configured (optional for basic functionality)",
        details=results,
    )


@router.post("/tmdb", response_model=SetupStepResult, summary="Step 4: Configure TMDb")
async def setup_tmdb(req: TMDbSetupRequest):
    """Test and save TMDb API key."""
    if not req.api_key:
        return SetupStepResult(step="tmdb", success=False, message="TMDb API key is required")

    await set_config_value("tmdb_api_key", req.api_key)

    client = TMDbClient(api_key=req.api_key)
    try:
        result = await client.test_connection()
        if result.get("success"):
            return SetupStepResult(
                step="tmdb",
                success=True,
                message="Connected to TMDb API",
                details=result,
            )
        else:
            return SetupStepResult(
                step="tmdb",
                success=False,
                message=f"TMDb connection failed: {result.get('error', 'Invalid API key')}",
            )
    finally:
        await client.close()


@router.post("/llm", response_model=SetupStepResult, summary="Step 5: Configure LLM (optional)")
async def setup_llm(req: LLMSetupRequest):
    """Test and save LLM configuration."""
    await set_config_value("llm_provider", req.provider)
    await set_config_value("llm_endpoint", req.endpoint)
    await set_config_value("llm_api_key", req.api_key)
    await set_config_value("llm_model", req.model)
    await set_config_value("llm_enabled", "true" if req.enabled else "false")

    if not req.enabled:
        return SetupStepResult(
            step="llm",
            success=True,
            message="LLM disabled. Deterministic-only scoring will be used.",
        )

    if not req.model:
        return SetupStepResult(
            step="llm",
            success=False,
            message="LLM model name is required when LLM is enabled",
        )

    client = LLMClient(
        provider=req.provider,
        endpoint=req.endpoint,
        api_key=req.api_key,
        model=req.model,
    )
    try:
        result = await client.test_connection()
        if result.get("success"):
            return SetupStepResult(
                step="llm",
                success=True,
                message=f"Connected to {req.provider} LLM (model: {req.model})",
                details=result,
            )
        else:
            # Save config but report failure
            await set_config_value("llm_enabled", "false")
            return SetupStepResult(
                step="llm",
                success=False,
                message=f"LLM connection failed: {result.get('error', 'Check endpoint and model name')}",
            )
    finally:
        await client.close()


@router.post("/admin", response_model=SetupStepResult, summary="Create admin account")
async def setup_admin(req: AdminSetupRequest):
    """Create the initial admin account."""
    from app.core.security import hash_password, generate_api_key

    if not req.username or not req.password:
        return SetupStepResult(step="admin", success=False, message="Username and password are required")

    await set_config_value("admin_username", req.username)
    await set_config_value("admin_password_hash", hash_password(req.password))

    # Generate API key if one doesn't exist
    existing_key = await get_config_value("api_key")
    if not existing_key:
        api_key = generate_api_key()
        await set_config_value("api_key", api_key)
    else:
        api_key = existing_key

    # Generate JWT secret if not set
    if not settings.jwt_secret:
        import secrets as sec
        await set_config_value("jwt_secret", sec.token_urlsafe(64))

    return SetupStepResult(
        step="admin",
        success=True,
        message="Admin account created. Save your API key securely.",
        details={"api_key": api_key},
    )


@router.get("/status", summary="Check setup completion status")
async def setup_status():
    """Check which setup steps are complete."""
    steps = {
        "plex": bool(await get_config_value("plex_url")),
        "overseerr": bool(await get_config_value("overseerr_url")),
        "radarr": bool(await get_config_value("radarr_url")),
        "sonarr": bool(await get_config_value("sonarr_url")),
        "tmdb": bool(await get_config_value("tmdb_api_key")),
        "llm": (await get_config_value("llm_enabled", "false")) == "true",
        "admin": bool(await get_config_value("admin_username")),
    }
    all_complete = steps["plex"] and steps["overseerr"] and steps["tmdb"] and steps["admin"]
    return {"complete": all_complete, "steps": steps}
