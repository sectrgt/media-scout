"""
Radarr API client — check library status for duplicate prevention.

Radarr v3+/v4+ API uses an API key in the X-Api-Key header.
API v3: https://api-radarr.azurewebsites.net/
Key endpoints:
- GET /api/v3/movie — list all movies in library
- GET /api/v3/movie/lookup — search for movies
- POST /api/v3/movie — add a movie (not used by MediaScout — Overseerr handles this)
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.services.base_client import BaseAPIClient

logger = logging.getLogger(__name__)


class RadarrClient(BaseAPIClient):
    """Client for the Radarr v3+ API."""

    def __init__(self, url: str, api_key: str):
        headers = {
            "X-Api-Key": api_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        base_url = url.rstrip("/")
        if not base_url.endswith("/api/v3"):
            base_url = f"{base_url}/api/v3"
        super().__init__(base_url, api_key=api_key, headers=headers)

    async def test_connection(self) -> dict[str, Any]:
        """Test the Radarr connection."""
        try:
            response = await self.get("/system/status")
            data = response.json()
            return {
                "success": True,
                "version": data.get("version", "Unknown"),
                "app_name": data.get("appName", "Radarr"),
            }
        except Exception as e:
            logger.error("Radarr connection test failed: %s", str(e))
            return {"success": False, "error": str(e)}

    async def list_movies(self) -> list[dict[str, Any]]:
        """List all movies in the Radarr library."""
        try:
            response = await self.get("/movie")
            data = response.json()
            return [
                {
                    "id": m.get("id"),
                    "tmdb_id": m.get("tmdbId"),
                    "title": m.get("title", ""),
                    "year": m.get("year"),
                    "status": m.get("status", ""),  # continuum, available, etc.
                    "has_file": m.get("hasFile", False),
                    "file_size": m.get("fileSize", 0),
                    "monitored": m.get("monitored", False),
                    "genres": m.get("genres", []),
                    "studio": m.get("studio", ""),
                    "runtime": m.get("runtime"),
                    "poster_url": m.get("images", [{}])[0].get("url", "") if m.get("images") else "",
                }
                for m in data
            ]
        except Exception as e:
            logger.error("Radarr list_movies failed: %s", str(e))
            return []

    async def check_in_library(self, tmdb_id: int) -> dict[str, Any] | None:
        """Check if a movie is already in the Radarr library by TMDb ID."""
        try:
            response = await self.get("/movie/lookup", params={"term": f"tmdb:{tmdb_id}"})
            data = response.json()
            if data:
                movie = data[0]
                return {
                    "in_library": True,
                    "tmdb_id": tmdb_id,
                    "title": movie.get("title", ""),
                    "monitored": movie.get("monitored", False),
                    "has_file": movie.get("hasFile", False),
                }
            return None
        except Exception as e:
            logger.error("Radarr check_in_library failed: %s", str(e))
            return None

    async def get_all_tmdb_ids(self) -> set[int]:
        """Get a set of all TMDb IDs in the Radarr library (for fast duplicate checks)."""
        try:
            movies = await self.list_movies()
            return {m["tmdb_id"] for m in movies if m.get("tmdb_id")}
        except Exception as e:
            logger.error("Radarr get_all_tmdb_ids failed: %s", str(e))
            return set()
