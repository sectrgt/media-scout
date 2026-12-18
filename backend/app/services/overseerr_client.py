"""
Overseerr API client — submit requests, check existing requests, list users.

Overseerr (https://github.com/sct/overseerr) provides a REST API.
Docs: https://api-docs.overseerr.tech (or your instance /docs)

Key endpoints used:
- POST /api/v1/request — submit a new request
- GET /api/v1/request — list existing requests
- GET /api/v1/request/count — request count by status
- GET /api/v1/user — list users
- GET /api/v1/status — system status
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.services.base_client import BaseAPIClient

logger = logging.getLogger(__name__)


class OverseerrClient(BaseAPIClient):
    """Client for the Overseerr REST API."""

    def __init__(self, url: str, api_key: str):
        headers = {
            "X-Api-Key": api_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        # Ensure URL ends with /api/v1
        base_url = url.rstrip("/")
        if not base_url.endswith("/api/v1"):
            base_url = f"{base_url}/api/v1"
        super().__init__(base_url, api_key=api_key, headers=headers)

    async def test_connection(self) -> dict[str, Any]:
        """Test the Overseerr connection and return system status."""
        try:
            response = await self.get("/status")
            data = response.json()
            return {
                "success": True,
                "version": data.get("version", "Unknown"),
                "api_version": data.get("apiVersion", "v1"),
                "app_name": data.get("appName", "Overseerr"),
            }
        except Exception as e:
            logger.error("Overseerr connection test failed: %s", str(e))
            return {"success": False, "error": str(e)}

    async def list_requests(self, take: int = 100, skip: int = 0) -> list[dict[str, Any]]:
        """List existing requests from Overseerr."""
        try:
            response = await self.get("/request", params={"take": str(take), "skip": str(skip)})
            data = response.json()
            results = data.get("results", [])
            return [
                {
                    "id": r.get("id"),
                    "requesting_user_id": r.get("requestedBy", {}).get("id"),
                    "tmdb_id": r.get("media", {}).get("tmdbId"),
                    "media_type": r.get("type", "").lower(),
                    "status": r.get("status", "").lower(),
                    "created_at": r.get("createdAt"),
                    "updated_at": r.get("updatedAt"),
                    "media_title": r.get("media", {}).get("name", ""),
                    "poster_path": r.get("media", {}).get("posterPath"),
                }
                for r in results
            ]
        except Exception as e:
            logger.error("Overseerr list_requests failed: %s", str(e))
            return []

    async def get_request_count(self) -> dict[str, int]:
        """Get request counts by status."""
        try:
            response = await self.get("/request/count")
            data = response.json()
            return {
                "pending": data.get("pending", 0),
                "approved": data.get("approved", 0),
                "declined": data.get("declined", 0),
                "available": data.get("available", 0),
                "total": data.get("total", 0),
            }
        except Exception as e:
            logger.error("Overseerr get_request_count failed: %s", str(e))
            return {}

    async def submit_request(
        self,
        tmdb_id: int,
        media_type: str,
        user_id: int = 1,
        tvdb_id: int | None = None,
        seasons: list[int] | None = None,
    ) -> dict[str, Any]:
        """
        Submit a new request to Overseerr.

        Args:
            tmdb_id: TMDb ID of the movie or TV show
            media_type: "movie" or "tv"
            user_id: Overseerr user ID to submit as (default 1 = admin)
            tvdb_id: TVDB ID for TV shows (optional, Overseerr can usually resolve)
            seasons: List of season numbers to request (TV only; None = all)
        """
        try:
            payload: dict[str, Any] = {
                "mediaId": tmdb_id,
                "mediaType": media_type.upper(),
                "userId": user_id,
            }

            if media_type == "tv" and seasons:
                payload["seasons"] = seasons

            response = await self.post("/request", json=payload)
            data = response.json()
            logger.info("Overseerr request submitted: tmdb_id=%d, type=%s, request_id=%s",
                        tmdb_id, media_type, data.get("id"))
            return {
                "success": True,
                "request_id": data.get("id"),
                "status": data.get("status", ""),
                "media_id": data.get("media", {}).get("id"),
            }
        except httpx.HTTPStatusError as e:
            # 409 = already requested
            if e.response.status_code == 409:
                logger.info("Overseerr request already exists for tmdb_id=%d", tmdb_id)
                return {"success": True, "request_id": None, "status": "already_requested"}
            logger.error("Overseerr submit_request HTTP error: %s", str(e))
            return {"success": False, "error": str(e), "status_code": e.response.status_code}
        except Exception as e:
            logger.error("Overseerr submit_request failed: %s", str(e))
            return {"success": False, "error": str(e)}

    async def check_existing_request(self, tmdb_id: int, media_type: str) -> dict[str, Any] | None:
        """Check if a request already exists for a given TMDb ID."""
        try:
            # Search for the media in Overseerr
            response = await self.get("/media", params={
                "tmdbId": str(tmdb_id),
                "type": media_type.upper(),
            })
            data = response.json()
            results = data.get("results", [])
            if results:
                media = results[0]
                return {
                    "exists": True,
                    "media_id": media.get("id"),
                    "tmdb_id": tmdb_id,
                    "media_type": media_type,
                    "status": media.get("status", ""),  # 1=available, 2=requested, etc.
                    "requests": media.get("requests", []),
                }
            return None
        except Exception as e:
            logger.error("Overseerr check_existing_request failed: %s", str(e))
            return None

    async def list_users(self) -> list[dict[str, Any]]:
        """List all Overseerr users."""
        try:
            response = await self.get("/user", params={"take": "100"})
            data = response.json()
            return [
                {
                    "id": u.get("id"),
                    "username": u.get("displayName", ""),
                    "email": u.get("email", ""),
                    "plex_username": u.get("plexToken", ""),  # May not be available
                    "role": u.get("permissions", 0),  # 1=admin, 2=user
                }
                for u in data.get("results", [])
            ]
        except Exception as e:
            logger.error("Overseerr list_users failed: %s", str(e))
            return []
