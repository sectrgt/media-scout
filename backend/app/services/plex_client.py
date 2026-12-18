"""
Plex API client — watch history sync, user enumeration, library metadata.

Plex uses a token-based auth system. The client supports:
- Listing all Plex users (accounts)
- Fetching watch history per user
- Resolving rating keys to TMDb/imdb/tvdb IDs via metadata agents
- OAuth flow preparation (client ID for browser-based login)

Plex API endpoints are undocumented but stable. We use the XML API
(/status/session/heartbeat, /history endpoints) and the /library endpoints.
"""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

import httpx

from app.services.base_client import BaseAPIClient

logger = logging.getLogger(__name__)


class PlexClient(BaseAPIClient):
    """Client for Plex Media Server API."""

    def __init__(self, url: str, token: str):
        headers = {
            "X-Plex-Token": token,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        super().__init__(url, api_key="", headers=headers)
        self._token = token

    async def test_connection(self) -> dict[str, Any]:
        """Test the Plex connection and return server info."""
        try:
            response = await self.get("/")
            data = response.json()
            server_info = {
                "success": True,
                "name": data.get("friendlyName", "Unknown"),
                "version": data.get("version", "Unknown"),
                "machine_identifier": data.get("machineIdentifier", ""),
            }
            return server_info
        except Exception as e:
            logger.error("Plex connection test failed: %s", str(e))
            return {"success": False, "error": str(e)}

    async def get_users(self) -> list[dict[str, Any]]:
        """
        Get all Plex users with access to this server.
        Uses /v2/recentlyAdded and account endpoints.
        """
        try:
            # The /accounts endpoint lists shared users
            response = await self.get("/accounts")
            data = response.json()
            users = []
            for account in data.get("MediaContainer", {}).get("Account", []):
                users.append({
                    "plex_user_id": account.get("id"),
                    "plex_username": account.get("name", ""),
                    "display_name": account.get("name", ""),
                })
            # Always include the server owner
            try:
                server_resp = await self.get("/")
                server_data = server_resp.json()
                owner_id = server_data.get("Demyx", {}).get("myPlexUsername", "")
                if owner_id:
                    users.append({
                        "plex_user_id": 1,  # Owner is typically ID 1
                        "plex_username": owner_id,
                        "display_name": "Server Owner",
                    })
            except Exception:
                pass
            return users
        except Exception as e:
            logger.error("Failed to get Plex users: %s", str(e))
            return []

    async def get_watch_history(self, user_id: int | None = None, limit: int = 10000) -> list[dict[str, Any]]:
        """
        Get watch history from Plex.

        Plex stores watch history in the /status/session/history endpoint.
        Each entry contains the rating key, account ID, and timestamp.

        Args:
            user_id: Filter by Plex account ID (None = all users)
            limit: Maximum number of entries to fetch
        """
        try:
            # Use the history endpoint
            params = {"limit": str(limit)}
            if user_id:
                params["accountID"] = str(user_id)

            response = await self.get("/status/sessions/heartbeat", params=params)
            data = response.json()

            history_items = []
            sessions = data.get("MediaContainer", {}).get("Video", [])

            for session in sessions:
                item = {
                    "plex_rating_key": str(session.get("key", "")),
                    "title": session.get("title", "Unknown"),
                    "media_type": self._map_media_type(session.get("type", "")),
                    "watched_at": self._parse_timestamp(session.get("viewOffset", 0)),
                    "watch_duration_ms": session.get("duration", 0),
                    "completion_pct": self._calc_completion(session),
                    "user_id": session.get("accountID"),
                    "metadata": {
                        "library_section": session.get("librarySectionTitle", ""),
                        "grandparent_title": session.get("grandparentTitle", ""),  # Show name for episodes
                        "parent_index": session.get("parentIndex"),  # Season number
                    },
                }

                # Try to extract TMDb/imdb/tvdb IDs from metadata
                guids = session.get("Guid", [])
                if isinstance(guids, list):
                    for guid in guids:
                        guid_id = guid.get("id", "")
                        if guid_id.startswith("imdb://"):
                            item["imdb_id"] = guid_id.replace("imdb://", "")
                        elif guid_id.startswith("tmdb://"):
                            item["tmdb_id"] = int(guid_id.replace("tmdb://", ""))
                        elif guid_id.startswith("tvdb://"):
                            item["tvdb_id"] = int(guid_id.replace("tvdb://", ""))
                elif isinstance(guids, str):
                    if guids.startswith("imdb://"):
                        item["imdb_id"] = guids.replace("imdb://", "")
                    elif guids.startswith("tmdb://"):
                        item["tmdb_id"] = int(guids.replace("tmdb://", ""))
                    elif guids.startswith("tvdb://"):
                        item["tvdb_id"] = int(guids.replace("tvdb://", ""))

                history_items.append(item)

            return history_items
        except Exception as e:
            logger.error("Failed to get Plex watch history: %s", str(e))
            return []

    async def get_watched_items(self, account_id: int | None = None, limit: int = 10000) -> list[dict[str, Any]]:
        """
        Get watched items from Plex library using the /library endpoint.

        This is an alternative approach that scans library items for watch status.
        More reliable than the session heartbeat for historical data.
        """
        try:
            # Get all library sections
            sections_resp = await self.get("/library/sections")
            sections_data = sections_resp.json()
            sections = sections_data.get("MediaContainer", {}).get("Directory", [])

            watched_items: list[dict[str, Any]] = []

            for section in sections:
                section_key = section.get("key")
                section_type = section.get("type", "")  # movie, show, artist

                if section_type not in ("movie", "show"):
                    continue

                # Get all items in this section
                items_resp = await self.get(f"/library/sections/{section_key}/all", params={
                    "accountID": str(account_id) if account_id else "",
                })
                items_data = items_resp.json()

                container = items_data.get("MediaContainer", {})
                items = container.get("Metadata", [])

                for item in items:
                    # Check if item has been watched (viewCount > 0)
                    view_count = item.get("viewCount", 0)
                    if view_count == 0:
                        continue

                    watched_item = {
                        "plex_rating_key": str(item.get("ratingKey", "")),
                        "title": item.get("grandparentTitle", item.get("title", "Unknown")),
                        "media_type": self._map_media_type(item.get("type", "")),
                        "view_count": view_count,
                        "last_viewed_at": self._parse_plex_date(item.get("lastViewedAt")),
                        "watch_duration_ms": item.get("duration", 0),
                        "metadata": {
                            "library_section": section.get("title", ""),
                            "year": item.get("year"),
                            "studio": item.get("studio", ""),
                        },
                    }

                    # Extract IDs from Guid field
                    guids = item.get("Guid", [])
                    if isinstance(guids, list):
                        for guid in guids:
                            guid_id = guid.get("id", "") if isinstance(guid, dict) else str(guid)
                            if "imdb://" in guid_id:
                                watched_item["imdb_id"] = guid_id.split("imdb://")[-1]
                            elif "tmdb://" in guid_id:
                                try:
                                    watched_item["tmdb_id"] = int(guid_id.split("tmdb://")[-1])
                                except ValueError:
                                    pass
                            elif "tvdb://" in guid_id:
                                try:
                                    watched_item["tvdb_id"] = int(guid_id.split("tvdb://")[-1])
                                except ValueError:
                                    pass

                    watched_items.append(watched_item)

            return watched_items[:limit]
        except Exception as e:
            logger.error("Failed to get watched items from library: %s", str(e))
            return []

    async def get_item_metadata(self, rating_key: str) -> dict[str, Any]:
        """Get detailed metadata for a specific item by rating key."""
        try:
            response = await self.get(f"/library/metadata/{rating_key}")
            data = response.json()
            container = data.get("MediaContainer", {})
            metadata = container.get("Metadata", [{}])[0] if container.get("Metadata") else {}
            return {
                "title": metadata.get("title", ""),
                "year": metadata.get("year"),
                "duration": metadata.get("duration", 0),
                "rating": metadata.get("rating"),
                "studio": metadata.get("studio", ""),
                "genres": [g.get("tag", "") for g in metadata.get("Genre", []) if isinstance(g, dict)],
                "directors": [d.get("tag", "") for d in metadata.get("Director", []) if isinstance(d, dict)],
                "actors": [a.get("tag", "") for a in metadata.get("Role", []) if isinstance(a, dict)],
            }
        except Exception as e:
            logger.error("Failed to get item metadata for %s: %s", rating_key, str(e))
            return {}

    def _map_media_type(self, plex_type: str) -> str:
        """Map Plex media types to our internal types."""
        type_map = {
            "movie": "movie",
            "show": "tv_show",
            "season": "tv_show",
            "episode": "tv_episode",
            "track": "music",
        }
        return type_map.get(plex_type, plex_type)

    def _parse_timestamp(self, timestamp: int) -> str:
        """Parse a Plex timestamp to ISO format."""
        try:
            # Plex uses milliseconds since epoch for viewOffset
            if timestamp > 0:
                dt = datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc)
                return dt.isoformat()
        except (ValueError, OSError):
            pass
        return datetime.now(timezone.utc).isoformat()

    def _parse_plex_date(self, date_val: int | str | None) -> str | None:
        """Parse a Plex date value (seconds since epoch or ISO string)."""
        if date_val is None:
            return None
        try:
            if isinstance(date_val, int):
                dt = datetime.fromtimestamp(date_val, tz=timezone.utc)
                return dt.isoformat()
            elif isinstance(date_val, str):
                return date_val
        except (ValueError, OSError):
            pass
        return None

    def _calc_completion(self, session: dict[str, Any]) -> float:
        """Calculate watch completion percentage."""
        duration = session.get("duration", 0)
        view_offset = session.get("viewOffset", 0)
        if duration > 0:
            return min(100.0, (view_offset / duration) * 100.0)
        return 0.0
