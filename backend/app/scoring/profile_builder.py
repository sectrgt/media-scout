"""
Taste profile builder — creates user taste manifests from watch history.

Reads a user's watch history and builds a JSON manifest containing:
- Genre affinities (normalized 0-1 scores)
- Director affinities
- Actor/cast affinities
- Decade preferences
- Average rating patterns
- Completion rate
- Total watched count
- Detected mood (with optional LLM)

The manifest is stored in the users.taste_manifest column as JSON.
It's inspectable and editable from the web UI.
"""

from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import datetime, timezone
from typing import Any

import aiosqlite

logger = logging.getLogger(__name__)


class ProfileBuilder:
    """Builds and rebuilds user taste profiles from watch history."""

    def __init__(self, db_path: str):
        self.db_path = db_path

    async def build_profile(self, user_id: int, use_llm: bool = False) -> dict[str, Any]:
        """
        Build a taste manifest for a user from their watch history.

        Args:
            user_id: Internal user ID
            use_llm: Whether to use LLM for mood detection

        Returns:
            The taste manifest as a dict.
        """
        db = await aiosqlite.connect(self.db_path)
        try:
            # Fetch all watch history for this user, with TMDb metadata
            cursor = await db.execute(
                "SELECT wh.*, u.taste_manifest FROM watch_history wh "
                "JOIN users u ON wh.user_id = u.id WHERE wh.user_id = ? "
                "ORDER BY wh.watched_at DESC",
                (user_id,),
            )
            rows = await cursor.fetchall()

            if not rows:
                logger.info("No watch history for user %d, building empty profile", user_id)
                manifest = self._empty_manifest()
            else:
                manifest = self._build_from_history([dict(row) for row in rows])

            # Detect mood using LLM if available
            if use_llm:
                mood = await self._detect_mood([dict(row) for row in rows])
                manifest["mood"] = mood

            manifest["last_rebuild"] = datetime.now(timezone.utc).isoformat()
            manifest["total_watched"] = len(rows)

            # Preserve operator notes from existing manifest
            existing = json.loads(rows[0]["taste_manifest"]) if rows and rows[0]["taste_manifest"] else {}
            manifest["operator_notes"] = existing.get("operator_notes", "")

            # Save to database
            await db.execute(
                "UPDATE users SET taste_manifest = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (json.dumps(manifest), user_id),
            )
            await db.commit()

            # Log to decision log
            await db.execute(
                "INSERT INTO decision_log (event_type, user_id, details) VALUES (?, ?, ?)",
                ("profile_update", user_id, json.dumps({
                    "total_watched": manifest["total_watched"],
                    "genres": len(manifest["genres"]),
                    "directors": len(manifest["directors"]),
                    "actors": len(manifest["actors"]),
                })),
            )
            await db.commit()

            logger.info("Profile built for user %d: %d genres, %d directors, %d actors",
                        user_id, len(manifest["genres"]), len(manifest["directors"]), len(manifest["actors"]))
            return manifest
        finally:
            await db.close()

    def _build_from_history(self, history: list[dict[str, Any]]) -> dict[str, Any]:
        """Build a taste manifest from a list of watch history items."""
        genre_counter: Counter[str] = Counter()
        director_counter: Counter[str] = Counter()
        actor_counter: Counter[str] = Counter()
        decade_counter: Counter[str] = Counter()

        total_duration = 0
        total_completion = 0.0
        items_with_data = 0

        for item in history:
            # Extract metadata
            metadata = {}
            if item.get("metadata_json"):
                try:
                    metadata = json.loads(item["metadata_json"])
                except (json.JSONDecodeError, TypeError):
                    pass

            # Genres
            genres = metadata.get("genres", [])
            for genre in genres:
                genre_counter[genre] += 1

            # Directors
            directors = metadata.get("directors", [])
            for director in directors:
                director_counter[director] += 1

            # Actors
            actors = metadata.get("actors", [])
            for actor in actors:
                actor_counter[actor] += 1

            # Decade from release date or year
            year = metadata.get("year")
            if not year:
                # Try to extract from watched_at or other fields
                release_date = metadata.get("release_date", "")
                if release_date and len(release_date) >= 4:
                    try:
                        year = int(release_date[:4])
                    except ValueError:
                        pass

            if year:
                decade = (year // 10) * 10
                decade_counter[f"{decade}s"] += 1

            # Duration and completion
            duration = item.get("watch_duration_ms", 0)
            completion = item.get("completion_pct", 0.0)
            if duration:
                total_duration += duration
                total_completion += completion
                items_with_data += 1

        # Normalize to 0-1 scores
        genre_scores = self._normalize_scores(genre_counter)
        director_scores = self._normalize_scores(director_counter, top_n=20)
        actor_scores = self._normalize_scores(actor_counter, top_n=30)
        decade_scores = self._normalize_scores(decade_counter)

        avg_completion = (total_completion / items_with_data) if items_with_data > 0 else 0.0

        return {
            "genres": genre_scores,
            "directors": director_scores,
            "actors": actor_scores,
            "decades": decade_scores,
            "avg_rating": 0.0,  # Will be enriched from TMDb in Stage 3 enhancement
            "avg_completion_pct": round(avg_completion, 2),
            "total_watched": len(history),
            "mood": "",
            "last_rebuild": None,
            "operator_notes": "",
        }

    def _normalize_scores(self, counter: Counter[str], top_n: int = 0) -> dict[str, float]:
        """Normalize counter values to 0-1 scores. Optionally limit to top N items."""
        if not counter:
            return {}

        items = counter.most_common(top_n) if top_n > 0 else counter.most_common()
        max_count = items[0][1] if items else 1

        return {key: round(count / max_count, 4) for key, count in items}

    def _empty_manifest(self) -> dict[str, Any]:
        """Return an empty taste manifest."""
        return {
            "genres": {},
            "directors": {},
            "actors": {},
            "decades": {},
            "avg_rating": 0.0,
            "avg_completion_pct": 0.0,
            "total_watched": 0,
            "mood": "",
            "last_rebuild": None,
            "operator_notes": "",
        }

    async def _detect_mood(self, history: list[dict[str, Any]]) -> str:
        """Detect mood using LLM if available, otherwise use simple heuristic."""
        from app.services.factory import get_llm_client

        llm = await get_llm_client()
        if llm:
            recent_titles = [h.get("title", "") for h in history[:15]]
            # Gather genres from metadata
            recent_genres: list[str] = []
            for h in history[:10]:
                meta = {}
                if h.get("metadata_json"):
                    try:
                        meta = json.loads(h["metadata_json"])
                    except Exception:
                        pass
                recent_genres.extend(meta.get("genres", []))
            try:
                mood = await llm.detect_mood(recent_titles, recent_genres)
                await llm.close()
                return mood.strip()
            except Exception as e:
                logger.warning("LLM mood detection failed: %s", str(e))
                await llm.close()

        # Fallback heuristic: use top genre
        return self._heuristic_mood(history)

    def _heuristic_mood(self, history: list[dict[str, Any]]) -> str:
        """Simple heuristic mood detection from recent watch history."""
        genre_counter: Counter[str] = Counter()
        for h in history[:10]:
            meta = {}
            if h.get("metadata_json"):
                try:
                    meta = json.loads(h["metadata_json"])
                except Exception:
                    pass
            for g in meta.get("genres", []):
                genre_counter[g] += 1

        if not genre_counter:
            return ""

        top_genre = genre_counter.most_common(1)[0][0]
        return top_genre.lower()
