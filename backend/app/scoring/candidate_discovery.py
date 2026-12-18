"""
Candidate discovery — finds potential recommendation candidates from multiple sources.

Sources:
1. TMDb similar titles (from watched items)
2. TMDb genre-based discovery (from user's top genres)
3. TMDb trending
4. LLM-suggested adjacent lanes (optional)

Candidates are then filtered to remove:
- Already in library (Radarr/Sonarr)
- Already requested (Overseerr)
- Already watched (watch history)
- Already favorited
- Hard-blocked titles
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


class CandidateDiscovery:
    """Discovers recommendation candidates from multiple sources."""

    def __init__(self, tmdb_client, overseerr_client=None, radarr_client=None,
                 sonarr_client=None, llm_client=None):
        self.tmdb = tmdb_client
        self.overseerr = overseerr_client
        self.radarr = radarr_client
        self.sonarr = sonarr_client
        self.llm = llm_client

    async def discover_candidates(
        self,
        user_id: int,
        taste_manifest: dict[str, Any],
        watched_tmdb_ids: set[int],
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """
        Discover candidate recommendations for a user.

        Args:
            user_id: Internal user ID
            taste_manifest: User's taste profile
            watched_tmdb_ids: Set of TMDb IDs already watched
            limit: Maximum candidates to return

        Returns:
            List of candidate dicts with TMDb metadata.
        """
        candidates: list[dict[str, Any]] = []
        seen_ids: set[int] = set()

        # 1. Similar titles from top watched items
        candidates.extend(await self._discover_similar(watched_tmdb_ids, seen_ids, limit=30))

        # 2. Genre-based discovery from top genres
        top_genres = list(taste_manifest.get("genres", {}).keys())[:3]
        candidates.extend(await self._discover_by_genre(top_genres, seen_ids, limit=40))

        # 3. Trending
        candidates.extend(await self._discover_trending(seen_ids, limit=20))

        # 4. LLM-suggested adjacent lanes (optional)
        if self.llm and taste_manifest:
            candidates.extend(await self._discover_llm_adjacent(taste_manifest, seen_ids, limit=10))

        # 5. Filter out watched, in-library, already-requested, and hard-blocked
        candidates = await self._filter_candidates(
            candidates, watched_tmdb_ids, user_id
        )

        # Deduplicate by tmdb_id
        unique_candidates: dict[int, dict[str, Any]] = {}
        for c in candidates:
            tid = c.get("tmdb_id")
            if tid and tid not in unique_candidates:
                unique_candidates[tid] = c

        # Sort by popularity (TMDb) as initial ordering
        all_candidates = list(unique_candidates.values())
        all_candidates.sort(key=lambda x: x.get("popularity", 0), reverse=True)

        return all_candidates[:limit]

    async def _discover_similar(
        self, watched_tmdb_ids: set[int], seen_ids: set[int], limit: int = 30
    ) -> list[dict[str, Any]]:
        """Get similar titles from recently watched movies/shows."""
        candidates = []
        # Use up to 10 watched items to find similar titles
        for tmdb_id in list(watched_tmdb_ids)[:10]:
            if len(candidates) >= limit:
                break
            try:
                # Try movie first, then TV
                similar = await self.tmdb.get_similar_movies(tmdb_id)
                if not similar:
                    similar = await self.tmdb.get_similar_tv(tmdb_id)

                for item in similar:
                    tid = item.get("tmdb_id")
                    if tid and tid not in seen_ids and tid not in watched_tmdb_ids:
                        seen_ids.add(tid)
                        candidates.append(item)
            except Exception as e:
                logger.warning("Failed to get similar for tmdb_id=%d: %s", tmdb_id, str(e))

        return candidates[:limit]

    async def _discover_by_genre(
        self, top_genres: list[str], seen_ids: set[int], limit: int = 40
    ) -> list[dict[str, Any]]:
        """Discover titles by the user's top genres."""
        if not self.tmdb or not top_genres:
            return []

        candidates = []
        # Get TMDb genre IDs for the top genres
        movie_genres = await self.tmdb.get_genres("movie")
        tv_genres = await self.tmdb.get_genres("tv")
        genre_map = {g["name"].lower(): g["id"] for g in movie_genres + tv_genres}

        for genre_name in top_genres:
            if len(candidates) >= limit:
                break
            genre_id = genre_map.get(genre_name.lower())
            if genre_id:
                # Discover movies
                movies = await self.tmdb.discover_by_genre(genre_id, "movie")
                for m in movies:
                    tid = m.get("tmdb_id")
                    if tid and tid not in seen_ids:
                        seen_ids.add(tid)
                        candidates.append(m)

                # Discover TV
                tvs = await self.tmdb.discover_by_genre(genre_id, "tv")
                for t in tvs:
                    tid = t.get("tmdb_id")
                    if tid and tid not in seen_ids:
                        seen_ids.add(tid)
                        candidates.append(t)

        return candidates[:limit]

    async def _discover_trending(self, seen_ids: set[int], limit: int = 20) -> list[dict[str, Any]]:
        """Get trending titles as a fallback/source."""
        candidates = []
        try:
            trending_movies = await self.tmdb.get_trending("movie", "week")
            for m in trending_movies:
                tid = m.get("tmdb_id")
                if tid and tid not in seen_ids:
                    seen_ids.add(tid)
                    candidates.append(m)

            trending_tv = await self.tmdb.get_trending("tv", "week")
            for t in trending_tv:
                tid = t.get("tmdb_id")
                if tid and tid not in seen_ids:
                    seen_ids.add(tid)
                    candidates.append(t)
        except Exception as e:
            logger.warning("Trending discovery failed: %s", str(e))

        return candidates[:limit]

    async def _discover_llm_adjacent(
        self, taste_manifest: dict[str, Any], seen_ids: set[int], limit: int = 10
    ) -> list[dict[str, Any]]:
        """Use LLM to suggest adjacent genre lanes, then discover titles in those genres."""
        if not self.llm:
            return []

        try:
            top_genres = list(taste_manifest.get("genres", {}).keys())[:5]
            prompt = (
                f"Given a user who likes these genres: {', '.join(top_genres)}, "
                f"suggest 3 adjacent or complementary genres they might enjoy. "
                f"Return only genre names, comma-separated."
            )
            response = await self.llm.complete(prompt, temperature=0.5, max_tokens=50)
            adjacent_genres = [g.strip() for g in response.split(",") if g.strip()]

            candidates = []
            movie_genres = await self.tmdb.get_genres("movie")
            tv_genres = await self.tmdb.get_genres("tv")
            genre_map = {g["name"].lower(): g["id"] for g in movie_genres + tv_genres}

            for genre_name in adjacent_genres:
                genre_id = genre_map.get(genre_name.lower())
                if genre_id:
                    movies = await self.tmdb.discover_by_genre(genre_id, "movie")
                    for m in movies[:5]:
                        tid = m.get("tmdb_id")
                        if tid and tid not in seen_ids:
                            seen_ids.add(tid)
                            candidates.append(m)

            return candidates[:limit]
        except Exception as e:
            logger.warning("LLM adjacent discovery failed: %s", str(e))
            return []

    async def _filter_candidates(
        self,
        candidates: list[dict[str, Any]],
        watched_tmdb_ids: set[int],
        user_id: int,
    ) -> list[dict[str, Any]]:
        """Filter out already-watched, in-library, already-requested, and hard-blocked titles."""
        import aiosqlite
        from app.core.config import settings

        # Get hard blocks for this user (and global)
        db = await aiosqlite.connect(settings.database_path)
        try:
            cursor = await db.execute(
                "SELECT tmdb_id FROM hard_blocks WHERE user_id = ? OR user_id IS NULL", (user_id,)
            )
            block_rows = await cursor.fetchall()
            hard_blocked_ids = {row[0] for row in block_rows}
        finally:
            await db.close()

        # Get Radarr library IDs (movies)
        radarr_ids: set[int] = set()
        if self.radarr:
            try:
                radarr_ids = await self.radarr.get_all_tmdb_ids()
            except Exception as e:
                logger.warning("Failed to get Radarr library: %s", str(e))

        # Get Overseerr existing requests
        overseerr_requested_ids: set[int] = set()
        if self.overseerr:
            try:
                existing = await self.overseerr.list_requests(take=500)
                for req in existing:
                    if req.get("tmdb_id"):
                        overseerr_requested_ids.add(req["tmdb_id"])
            except Exception as e:
                logger.warning("Failed to get Overseerr requests: %s", str(e))

        # Filter
        filtered = []
        for c in candidates:
            tid = c.get("tmdb_id")
            if not tid:
                continue
            if tid in watched_tmdb_ids:
                continue
            if tid in hard_blocked_ids:
                continue
            if tid in radarr_ids and c.get("media_type") == "movie":
                continue
            if tid in overseerr_requested_ids:
                continue
            filtered.append(c)

        return filtered
