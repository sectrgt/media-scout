"""
TMDb API client — metadata, similar titles, trending, genre-based discovery.

Uses the TMDb v3 API. All responses are JSON.
Docs: https://developer.themoviedb.org/docs
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.services.base_client import BaseAPIClient

logger = logging.getLogger(__name__)

# TMDb base URL (always the public API)
TMDB_BASE_URL = "https://api.themoviedb.org/3"

# Image base URL for posters, backdrops, etc.
TMDB_IMAGE_BASE_URL = "https://image.tmdb.org/t/p"


class TMDbClient:
    """Client for the TMDb v3 API."""

    def __init__(self, api_key: str):
        self._api_key = api_key
        self._client = httpx.AsyncClient(
            base_url=TMDB_BASE_URL,
            params={"api_key": api_key, "language": "en-US"},
            timeout=httpx.Timeout(30),
        )

    async def test_connection(self) -> dict[str, Any]:
        """Test the TMDb API key by pinging a simple endpoint."""
        try:
            response = await self._client.get("/configuration")
            response.raise_for_status()
            data = response.json()
            return {
                "success": True,
                "images": data.get("images", {}).get("base_url", ""),
                "server_time": data.get("server_time", ""),
            }
        except Exception as e:
            logger.error("TMDb connection test failed: %s", str(e))
            return {"success": False, "error": str(e)}

    async def get_movie_details(self, movie_id: int) -> dict[str, Any]:
        """Get full movie details including credits and similar titles."""
        try:
            response = await self._client.get(f"/movie/{movie_id}", params={
                "append_to_response": "credits,similar,release_dates,keywords",
            })
            response.raise_for_status()
            data = response.json()
            return self._normalize_movie(data)
        except Exception as e:
            logger.error("TMDb get_movie_details failed for %d: %s", movie_id, str(e))
            return {}

    async def get_tv_details(self, tv_id: int) -> dict[str, Any]:
        """Get full TV show details including credits and similar titles."""
        try:
            response = await self._client.get(f"/tv/{tv_id}", params={
                "append_to_response": "credits,similar,keywords",
            })
            response.raise_for_status()
            data = response.json()
            return self._normalize_tv(data)
        except Exception as e:
            logger.error("TMDb get_tv_details failed for %d: %s", tv_id, str(e))
            return {}

    async def get_similar_movies(self, movie_id: int, page: int = 1) -> list[dict[str, Any]]:
        """Get movies similar to a given movie."""
        try:
            response = await self._client.get(f"/movie/{movie_id}/similar", params={"page": str(page)})
            response.raise_for_status()
            data = response.json()
            return [self._normalize_movie(m) for m in data.get("results", [])]
        except Exception as e:
            logger.error("TMDb get_similar_movies failed: %s", str(e))
            return []

    async def get_similar_tv(self, tv_id: int, page: int = 1) -> list[dict[str, Any]]:
        """Get TV shows similar to a given show."""
        try:
            response = await self._client.get(f"/tv/{tv_id}/similar", params={"page": str(page)})
            response.raise_for_status()
            data = response.json()
            return [self._normalize_tv(m) for m in data.get("results", [])]
        except Exception as e:
            logger.error("TMDb get_similar_tv failed: %s", str(e))
            return []

    async def get_trending(self, media_type: str = "movie", window: str = "week") -> list[dict[str, Any]]:
        """Get trending movies or TV shows."""
        try:
            response = await self._client.get(f"/trending/{media_type}/{window}")
            response.raise_for_status()
            data = response.json()
            if media_type == "movie":
                return [self._normalize_movie(m) for m in data.get("results", [])]
            return [self._normalize_tv(m) for m in data.get("results", [])]
        except Exception as e:
            logger.error("TMDb get_trending failed: %s", str(e))
            return []

    async def discover_by_genre(
        self,
        genre_id: int,
        media_type: str = "movie",
        page: int = 1,
        sort_by: str = "popularity.desc",
    ) -> list[dict[str, Any]]:
        """Discover movies or TV shows by genre."""
        try:
            endpoint = "/discover/movie" if media_type == "movie" else "/discover/tv"
            response = await self._client.get(endpoint, params={
                "with_genres": str(genre_id),
                "sort_by": sort_by,
                "page": str(page),
                "vote_count.gte": "50",  # Filter out obscure titles with few ratings
            })
            response.raise_for_status()
            data = response.json()
            if media_type == "movie":
                return [self._normalize_movie(m) for m in data.get("results", [])]
            return [self._normalize_tv(m) for m in data.get("results", [])]
        except Exception as e:
            logger.error("TMDb discover_by_genre failed: %s", str(e))
            return []

    async def get_genres(self, media_type: str = "movie") -> list[dict[str, Any]]:
        """Get the list of TMDb genre IDs for movies or TV."""
        try:
            endpoint = f"/genre/{media_type}/list"
            response = await self._client.get(endpoint)
            response.raise_for_status()
            data = response.json()
            return data.get("genres", [])
        except Exception as e:
            logger.error("TMDb get_genres failed: %s", str(e))
            return []

    async def search(self, query: str, media_type: str = "movie") -> list[dict[str, Any]]:
        """Search for movies or TV shows by title."""
        try:
            endpoint = "/search/movie" if media_type == "movie" else "/search/tv"
            response = await self._client.get(endpoint, params={"query": query})
            response.raise_for_status()
            data = response.json()
            if media_type == "movie":
                return [self._normalize_movie(m) for m in data.get("results", [])]
            return [self._normalize_tv(m) for m in data.get("results", [])]
        except Exception as e:
            logger.error("TMDb search failed: %s", str(e))
            return []

    async def get_movie_credits(self, movie_id: int) -> dict[str, list[dict[str, Any]]]:
        """Get cast and crew for a movie."""
        try:
            response = await self._client.get(f"/movie/{movie_id}/credits")
            response.raise_for_status()
            data = response.json()
            return {
                "cast": [
                    {"id": c.get("id"), "name": c.get("name"), "character": c.get("character")}
                    for c in data.get("cast", [])[:20]
                ],
                "crew": [
                    {"id": c.get("id"), "name": c.get("name"), "job": c.get("job"), "department": c.get("department")}
                    for c in data.get("crew", []) if c.get("job") in ("Director", "Producer", "Writer")
                ],
            }
        except Exception as e:
            logger.error("TMDb get_movie_credits failed: %s", str(e))
            return {"cast": [], "crew": []}

    async def get_tv_credits(self, tv_id: int) -> dict[str, list[dict[str, Any]]]:
        """Get cast and crew for a TV show."""
        try:
            response = await self._client.get(f"/tv/{tv_id}/credits")
            response.raise_for_status()
            data = response.json()
            return {
                "cast": [
                    {"id": c.get("id"), "name": c.get("name"), "character": c.get("character")}
                    for c in data.get("cast", [])[:20]
                ],
                "crew": [
                    {"id": c.get("id"), "name": c.get("name"), "job": c.get("job"), "department": c.get("department")}
                    for c in data.get("crew", []) if c.get("job") in ("Director", "Producer", "Writer")
                ],
            }
        except Exception as e:
            logger.error("TMDb get_tv_credits failed: %s", str(e))
            return {"cast": [], "crew": []}

    async def get_by_external_id(self, imdb_id: str | None = None, tvdb_id: int | None = None) -> dict[str, Any] | None:
        """Find a TMDb entry by external ID (imdb or tvdb)."""
        try:
            if imdb_id:
                response = await self._client.get("/find", params={"external_source": "imdb_id", "external_id": imdb_id})
            elif tvdb_id:
                response = await self._client.get("/find", params={"external_source": "tvdb_id", "external_id": str(tvdb_id)})
            else:
                return None
            response.raise_for_status()
            data = response.json()
            # Return the first match
            if data.get("movie_results"):
                return self._normalize_movie(data["movie_results"][0])
            if data.get("tv_results"):
                return self._normalize_tv(data["tv_results"][0])
            return None
        except Exception as e:
            logger.error("TMDb get_by_external_id failed: %s", str(e))
            return None

    def _normalize_movie(self, data: dict[str, Any]) -> dict[str, Any]:
        """Normalize a TMDb movie response to our standard format."""
        return {
            "tmdb_id": data.get("id"),
            "media_type": "movie",
            "title": data.get("title", ""),
            "overview": data.get("overview", ""),
            "poster_path": data.get("poster_path"),
            "backdrop_path": data.get("backdrop_path"),
            "release_date": data.get("release_date"),
            "tmdb_rating": data.get("vote_average", 0),
            "vote_count": data.get("vote_count", 0),
            "popularity": data.get("popularity", 0),
            "genre_ids": data.get("genre_ids", []),
            "genres": [g.get("name", "") for g in data.get("genres", []) if isinstance(g, dict)],
            "imdb_id": data.get("imdb_id"),
            "runtime": data.get("runtime"),
            "cast": [c.get("name") for c in data.get("credits", {}).get("cast", [])[:10] if isinstance(c, dict)],
            "crew": data.get("credits", {}).get("crew", []),
            "similar": [self._normalize_movie(s) for s in data.get("similar", {}).get("results", [])[:5]],
        }

    def _normalize_tv(self, data: dict[str, Any]) -> dict[str, Any]:
        """Normalize a TMDb TV response to our standard format."""
        return {
            "tmdb_id": data.get("id"),
            "media_type": "tv",
            "title": data.get("name", ""),
            "overview": data.get("overview", ""),
            "poster_path": data.get("poster_path"),
            "backdrop_path": data.get("backdrop_path"),
            "release_date": data.get("first_air_date"),
            "tmdb_rating": data.get("vote_average", 0),
            "vote_count": data.get("vote_count", 0),
            "popularity": data.get("popularity", 0),
            "genre_ids": data.get("genre_ids", []),
            "genres": [g.get("name", "") for g in data.get("genres", []) if isinstance(g, dict)],
            "tvdb_id": data.get("external_ids", {}).get("tvdb_id"),
            "seasons": data.get("number_of_seasons", 0),
            "episodes": data.get("number_of_episodes", 0),
            "cast": [c.get("name") for c in data.get("credits", {}).get("cast", [])[:10] if isinstance(c, dict)],
            "crew": data.get("credits", {}).get("crew", []),
            "similar": [self._normalize_tv(s) for s in data.get("similar", {}).get("results", [])[:5]],
        }

    @staticmethod
    def poster_url(path: str | None, size: str = "w300") -> str | None:
        """Build a full poster URL from a TMDb poster path."""
        if not path:
            return None
        return f"{TMDB_IMAGE_BASE_URL}/{size}{path}"

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
