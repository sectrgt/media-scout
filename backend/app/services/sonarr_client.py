"""
Sonarr API client — check library status for duplicate prevention.

Sonarr v3+/v4+ API uses an API key in the X-Api-Key header.
Key endpoints:
- GET /api/v3/series — list all TV shows in library
- GET /api/v3/series/lookup — search for shows
- GET /api/v3/season — list seasons for a series
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.services.base_client import BaseAPIClient

logger = logging.getLogger(__name__)


class SonarrClient(BaseAPIClient):
    """Client for the Sonarr v3+/v4+ API."""

    def __init__(self, url: str, api_key: str):
        headers = {
            "X-Api-Key": api_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        base_url = url.rstrip("/")
        # Sonarr v4 uses /api/v4, v3 uses /api/v3. Try v3 first (more common).
        if not base_url.endswith("/api/v3"):
            base_url = f"{base_url}/api/v3"
        super().__init__(base_url, api_key=api_key, headers=headers)

    async def test_connection(self) -> dict[str, Any]:
        """Test the Sonarr connection."""
        try:
            response = await self.get("/system/status")
            data = response.json()
            return {
                "success": True,
                "version": data.get("version", "Unknown"),
                "app_name": data.get("appName", "Sonarr"),
            }
        except Exception as e:
            # Try v4 if v3 fails
            try:
                base_url = self.base_url.replace("/api/v3", "/api/v4")
                async with httpx.AsyncClient(
                    base_url=base_url,
                    headers=self.headers,
                    timeout=httpx.Timeout(30),
                ) as client:
                    response = await client.get("/system/status")
                    response.raise_for_status()
                    data = response.json()
                    return {
                        "success": True,
                        "version": data.get("version", "Unknown"),
                        "app_name": data.get("appName", "Sonarr"),
                        "api_version": "v4",
                    }
            except Exception:
                logger.error("Sonarr connection test failed: %s", str(e))
                return {"success": False, "error": str(e)}

    async def list_series(self) -> list[dict[str, Any]]:
        """List all TV shows in the Sonarr library."""
        try:
            response = await self.get("/series")
            data = response.json()
            return [
                {
                    "id": s.get("id"),
                    "tvdb_id": s.get("tvdbId"),
                    "title": s.get("title", ""),
                    "year": s.get("year"),
                    "status": s.get("status", ""),
                    "monitored": s.get("monitored", False),
                    "seasons": [
                        {
                            "season_number": season.get("seasonNumber"),
                            "monitored": season.get("monitored", False),
                            "statistics": season.get("statistics", {}),
                        }
                        for season in s.get("seasons", [])
                    ],
                    "genres": s.get("genres", []),
                    "network": s.get("network", ""),
                    "runtime": s.get("runtime"),
                    "poster_url": s.get("images", [{}])[0].get("url", "") if s.get("images") else "",
                }
                for s in data
            ]
        except Exception as e:
            logger.error("Sonarr list_series failed: %s", str(e))
            return []

    async def check_in_library(self, tvdb_id: int) -> dict[str, Any] | None:
        """Check if a TV show is already in the Sonarr library by TVDB ID."""
        try:
            response = await self.get("/series/lookup", params={"term": f"tvdb:{tvdb_id}"})
            data = response.json()
            if data:
                show = data[0]
                return {
                    "in_library": True,
                    "tvdb_id": tvdb_id,
                    "title": show.get("title", ""),
                    "monitored": show.get("monitored", False),
                }
            return None
        except Exception as e:
            logger.error("Sonarr check_in_library failed: %s", str(e))
            return None

    async def get_all_tvdb_ids(self) -> set[int]:
        """Get a set of all TVDB IDs in the Sonarr library (for fast duplicate checks)."""
        try:
            series = await self.list_series()
            return {s["tvdb_id"] for s in series if s.get("tvdb_id")}
        except Exception as e:
            logger.error("Sonarr get_all_tvdb_ids failed: %s", str(e))
            return set()
