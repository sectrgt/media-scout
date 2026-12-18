"""
Recommendation pipeline — orchestrates the full scoring and ranking process.

This is the main entry point for generating recommendations. It:
1. Builds/rebuilds user taste profiles
2. Discovers candidates
3. Scores candidates (deterministic + optional LLM)
4. Applies diversity rules
5. Returns ranked recommendations (dry-run or live)
6. Optionally auto-requests through Overseerr

The pipeline is deterministic-first: the scoring engine is the backbone,
LLM enhances explanations and mood detection but doesn't own the ranking.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

import aiosqlite

from app.core.config import settings
from app.core.database import get_config_value
from app.scoring.profile_builder import ProfileBuilder
from app.scoring.candidate_discovery import CandidateDiscovery
from app.scoring.scoring_engine import ScoringEngine
from app.scoring.outcome_tracker import OutcomeTracker

logger = logging.getLogger(__name__)


class RecommendationPipeline:
    """Orchestrates the full recommendation generation pipeline."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.profile_builder = ProfileBuilder(db_path)
        self.outcome_tracker = OutcomeTracker(db_path)

    async def generate_for_user(
        self,
        user_id: int,
        dry_run: bool = True,
        auto_request: bool = False,
        limit: int = 20,
    ) -> dict[str, Any]:
        """
        Generate recommendations for a single user.

        Args:
            user_id: Internal user ID
            dry_run: If True, only preview (don't save or request)
            auto_request: If True and not dry_run, auto-request top candidates
            limit: Maximum number of recommendations to generate

        Returns:
            Summary dict with count, top candidates, and dry_run flag.
        """
        from app.services.factory import (
            get_plex_client, get_tmdb_client, get_overseerr_client,
            get_radarr_client, get_sonarr_client, get_llm_client,
        )

        # 1. Build/rebuild taste profile
        logger.info("Building taste profile for user %d", user_id)
        llm_client = await get_llm_client()
        taste_manifest = await self.profile_builder.build_profile(
            user_id, use_llm=bool(llm_client)
        )

        if taste_manifest["total_watched"] == 0:
            return {
                "user_id": user_id,
                "dry_run": dry_run,
                "count": 0,
                "message": "No watch history found — cannot generate recommendations without data.",
            }

        # 2. Get watched TMDb IDs for filtering
        db = await aiosqlite.connect(self.db_path)
        try:
            cursor = await db.execute(
                "SELECT DISTINCT tmdb_id FROM watch_history WHERE user_id = ? AND tmdb_id IS NOT NULL",
                (user_id,),
            )
            watched_tmdb_ids = {row[0] for row in await cursor.fetchall()}
        finally:
            await db.close()

        # 3. Discover candidates
        logger.info("Discovering candidates for user %d", user_id)
        tmdb_client = await get_tmdb_client()
        overseerr_client = await get_overseerr_client()
        radarr_client = await get_radarr_client()
        sonarr_client = await get_sonarr_client()

        discovery = CandidateDiscovery(
            tmdb_client=tmdb_client,
            overseerr_client=overseerr_client,
            radarr_client=radarr_client,
            sonarr_client=sonarr_client,
            llm_client=llm_client,
        )

        candidates = await discovery.discover_candidates(
            user_id=user_id,
            taste_manifest=taste_manifest,
            watched_tmdb_ids=watched_tmdb_ids,
            limit=100,
        )

        if not candidates:
            return {
                "user_id": user_id,
                "dry_run": dry_run,
                "count": 0,
                "message": "No new candidates found after filtering.",
            }

        # 4. Score candidates
        logger.info("Scoring %d candidates for user %d", len(candidates), user_id)

        # Load scoring weights from config
        genre_w = float(await get_config_value("score_genre_weight", str(settings.score_genre_weight)))
        cast_w = float(await get_config_value("score_cast_weight", str(settings.score_cast_weight)))
        director_w = float(await get_config_value("score_director_weight", str(settings.score_director_weight)))
        rating_w = float(await get_config_value("score_rating_weight", str(settings.score_rating_weight)))
        recency_w = float(await get_config_value("score_recency_weight", str(settings.score_recency_weight)))
        diversity_w = float(await get_config_value("score_diversity_weight", str(settings.score_diversity_weight)))
        llm_w = float(await get_config_value("score_llm_weight", str(settings.score_llm_weight)))
        max_genre = int(await get_config_value("diversity_max_same_genre", str(settings.diversity_max_same_genre)))
        max_dir = int(await get_config_value("diversity_max_same_director", str(settings.diversity_max_same_director)))
        max_cast = int(await get_config_value("diversity_max_same_cast", str(settings.diversity_max_same_cast)))

        engine = ScoringEngine(
            genre_weight=genre_w, cast_weight=cast_w, director_weight=director_w,
            rating_weight=rating_w, recency_weight=recency_w, diversity_weight=diversity_w,
            llm_weight=llm_w, max_same_genre=max_genre, max_same_director=max_dir, max_same_cast=max_cast,
        )

        # Enrich candidates with full TMDb details (for cast/crew/genres)
        enriched_candidates = []
        for candidate in candidates[:50]:  # Limit enrichment for performance
            tmdb_id = candidate.get("tmdb_id")
            media_type = candidate.get("media_type", "movie")
            try:
                if media_type == "movie":
                    details = await tmdb_client.get_movie_details(tmdb_id)
                else:
                    details = await tmdb_client.get_tv_details(tmdb_id)
                if details:
                    # Merge details into candidate
                    candidate.update(details)
            except Exception as e:
                logger.warning("Failed to enrich candidate tmdb_id=%d: %s", tmdb_id, str(e))
            enriched_candidates.append(candidate)

        # Score each candidate
        scored: list[dict[str, Any]] = []
        for candidate in enriched_candidates:
            # Get LLM explanation if available
            llm_score = None
            llm_reason = None
            if llm_client and candidate.get("title"):
                try:
                    llm_reason = await llm_client.recommend_explanation(
                        title=candidate["title"],
                        overview=candidate.get("overview", ""),
                        user_taste={
                            "top_genres": list(taste_manifest.get("genres", {}).keys())[:5],
                            "mood": taste_manifest.get("mood", ""),
                        },
                        watched_titles=list(watched_tmdb_ids)[:10],  # We'd need title lookup
                    )
                    # Use the LLM reason quality as a soft score
                    llm_score = 0.5  # Default neutral LLM score
                except Exception as e:
                    logger.warning("LLM explanation failed: %s", str(e))

            result = engine.score_candidate(candidate, taste_manifest, llm_score=llm_score)
            candidate["total_score"] = result["total_score"]
            candidate["score_breakdown"] = result["score_breakdown"]
            candidate["influenced_by"] = result["influenced_by"]
            candidate["llm_reason"] = llm_reason
            scored.append(candidate)

        # 5. Apply diversity and rank
        ranked = engine.rank_with_diversity(scored)

        # Limit to requested count
        top_candidates = ranked[:limit]

        # 6. Save to database (if not dry run) or return preview
        if not dry_run:
            db = await aiosqlite.connect(self.db_path)
            try:
                # Clear old pending recommendations for this user
                await db.execute(
                    "DELETE FROM recommendations WHERE user_id = ? AND status = 'pending'",
                    (user_id,),
                )

                for candidate in top_candidates:
                    await db.execute(
                        "INSERT OR REPLACE INTO recommendations "
                        "(user_id, tmdb_id, media_type, title, poster_path, overview, "
                        "release_date, tmdb_rating, total_score, score_breakdown, llm_reason, "
                        "influenced_by, status) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')",
                        (
                            user_id,
                            candidate.get("tmdb_id"),
                            candidate.get("media_type", "movie"),
                            candidate.get("title", ""),
                            candidate.get("poster_path"),
                            candidate.get("overview", ""),
                            candidate.get("release_date"),
                            candidate.get("tmdb_rating", 0),
                            candidate.get("total_score", 0),
                            json.dumps(candidate.get("score_breakdown", {})),
                            candidate.get("llm_reason"),
                            json.dumps(candidate.get("influenced_by", [])),
                        ),
                    )

                # Log to decision log
                await db.execute(
                    "INSERT INTO decision_log (event_type, user_id, details) VALUES (?, ?, ?)",
                    ("recommend", user_id, json.dumps({
                        "candidates_scored": len(scored),
                        "recommendations_saved": len(top_candidates),
                        "dry_run": dry_run,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    })),
                )
                await db.commit()

                # Auto-request if enabled
                if auto_request and overseerr_client:
                    for candidate in top_candidates[:5]:  # Auto-request top 5
                        await overseerr_client.submit_request(
                            tmdb_id=candidate["tmdb_id"],
                            media_type=candidate["media_type"],
                        )
            finally:
                await db.close()

        # Clean up clients
        if tmdb_client:
            await tmdb_client.close()
        if overseerr_client:
            await overseerr_client.close()
        if radarr_client:
            await radarr_client.close()
        if sonarr_client:
            await sonarr_client.close()
        if llm_client:
            await llm_client.close()

        return {
            "user_id": user_id,
            "dry_run": dry_run,
            "count": len(top_candidates),
            "candidates": top_candidates[:10],  # Return top 10 for preview
            "taste_summary": {
                "total_watched": taste_manifest.get("total_watched", 0),
                "top_genres": list(taste_manifest.get("genres", {}).keys())[:5],
                "mood": taste_manifest.get("mood", ""),
            },
        }

    async def generate_for_all_users(self, dry_run: bool = True, auto_request: bool = False) -> list[dict[str, Any]]:
        """Generate recommendations for all tracked users."""
        db = await aiosqlite.connect(self.db_path)
        try:
            cursor = await db.execute("SELECT id FROM users")
            user_rows = await cursor.fetchall()
        finally:
            await db.close()

        results = []
        for row in user_rows:
            user_id = row[0]
            try:
                result = await self.generate_for_user(user_id, dry_run=dry_run, auto_request=auto_request)
                results.append(result)
            except Exception as e:
                logger.error("Failed to generate for user %d: %s", user_id, str(e))
                results.append({"user_id": user_id, "error": str(e)})

        return results
