"""
Deterministic scoring engine — scores and ranks recommendation candidates.

Scoring components (all configurable via web UI):
- Genre match: How well the candidate's genres match the user's taste profile
- Cast overlap: How many of the user's favorite actors appear in the candidate
- Director overlap: How many of the user's favorite directors appear
- TMDb rating: Normalized TMDb vote average
- Recency: More recent releases get a bonus
- Diversity bonus: Penalty for over-represented genres/directors/cast
- LLM score: Optional AI-assisted score (blended, not dominant)

The deterministic score is the backbone. LLM enhances but doesn't own the pipeline.
"""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


class ScoringEngine:
    """Deterministic-first scoring engine for recommendations."""

    def __init__(
        self,
        genre_weight: float = 0.30,
        cast_weight: float = 0.15,
        director_weight: float = 0.10,
        rating_weight: float = 0.10,
        recency_weight: float = 0.10,
        diversity_weight: float = 0.15,
        llm_weight: float = 0.10,
        max_same_genre: int = 3,
        max_same_director: int = 2,
        max_same_cast: int = 2,
    ):
        self.genre_weight = genre_weight
        self.cast_weight = cast_weight
        self.director_weight = director_weight
        self.rating_weight = rating_weight
        self.recency_weight = recency_weight
        self.diversity_weight = diversity_weight
        self.llm_weight = llm_weight
        self.max_same_genre = max_same_genre
        self.max_same_director = max_same_director
        self.max_same_cast = max_same_cast

    def score_candidate(
        self,
        candidate: dict[str, Any],
        taste_manifest: dict[str, Any],
        influenced_by: list[dict[str, Any]] | None = None,
        llm_score: float | None = None,
    ) -> dict[str, Any]:
        """
        Score a single candidate against the user's taste manifest.

        Returns a dict with:
        - total_score: float (0-1)
        - score_breakdown: dict with each component score
        - influenced_by: list of watched titles that influenced this score
        """
        # Genre match score
        genre_score = self._score_genre_match(candidate, taste_manifest)

        # Cast overlap score
        cast_score = self._score_cast_overlap(candidate, taste_manifest)

        # Director overlap score
        director_score = self._score_director_overlap(candidate, taste_manifest)

        # TMDb rating score (normalized 0-1)
        rating_score = self._score_rating(candidate)

        # Recency score
        recency_score = self._score_recency(candidate)

        # Diversity bonus (initially 0, applied during ranking)
        diversity_score = 0.0

        # LLM score (optional)
        llm_component = llm_score if llm_score is not None else 0.0

        # Calculate weighted total
        total = (
            genre_score * self.genre_weight
            + cast_score * self.cast_weight
            + director_score * self.director_weight
            + rating_score * self.rating_weight
            + recency_score * self.recency_weight
            + diversity_score * self.diversity_weight
            + llm_component * self.llm_weight
        )

        # Determine which watched titles influenced this recommendation
        if influenced_by is None:
            influenced_by = self._find_influences(candidate, taste_manifest)

        return {
            "total_score": round(total, 4),
            "score_breakdown": {
                "genre_match": round(genre_score, 4),
                "cast_overlap": round(cast_score, 4),
                "director_overlap": round(director_score, 4),
                "tmdb_rating": round(rating_score, 4),
                "recency": round(recency_score, 4),
                "diversity_bonus": round(diversity_score, 4),
                "llm_score": round(llm_component, 4),
                "total": round(total, 4),
            },
            "influenced_by": influenced_by,
        }

    def _score_genre_match(self, candidate: dict[str, Any], taste_manifest: dict[str, Any]) -> float:
        """
        Score how well the candidate's genres match the user's taste profile.

        Uses a weighted overlap: for each genre in the candidate, look up the
        user's affinity score for that genre. Sum and normalize.
        """
        candidate_genres = candidate.get("genres", [])
        if not candidate_genres:
            # Fall back to genre_ids if genres not populated
            # We can't map IDs without the genre list, so use a default
            return 0.3  # Neutral score when we don't know the genre

        user_genres = taste_manifest.get("genres", {})
        if not user_genres:
            return 0.3  # Neutral

        scores = []
        for genre in candidate_genres:
            genre_name = genre.lower() if isinstance(genre, str) else str(genre).lower()
            # Try exact match first, then case-insensitive
            affinity = user_genres.get(genre)
            if affinity is None:
                # Try case-insensitive
                for ug, score in user_genres.items():
                    if ug.lower() == genre_name:
                        affinity = score
                        break
            if affinity is None:
                affinity = 0.0
            scores.append(affinity)

        if not scores:
            return 0.0

        # Average of genre affinities, weighted by user's top genres
        return min(1.0, sum(scores) / len(scores))

    def _score_cast_overlap(self, candidate: dict[str, Any], taste_manifest: dict[str, Any]) -> float:
        """
        Score cast overlap: how many of the user's favorite actors appear in the candidate.
        """
        candidate_cast = candidate.get("cast", [])
        if not candidate_cast:
            return 0.2  # Neutral when cast data unavailable

        user_actors = taste_manifest.get("actors", {})
        if not user_actors:
            return 0.2

        overlap_score = 0.0
        for actor in candidate_cast:
            actor_name = actor.lower() if isinstance(actor, str) else str(actor).lower()
            for ua, score in user_actors.items():
                if ua.lower() == actor_name:
                    overlap_score += score
                    break

        # Normalize to 0-1 (cap at 1.0)
        return min(1.0, overlap_score)

    def _score_director_overlap(self, candidate: dict[str, Any], taste_manifest: dict[str, Any]) -> float:
        """
        Score director overlap: how many of the user's favorite directors appear.
        """
        # Extract directors from candidate crew
        candidate_directors: list[str] = []
        crew = candidate.get("crew", [])
        if isinstance(crew, list):
            for member in crew:
                if isinstance(member, dict) and member.get("job") == "Director":
                    candidate_directors.append(member.get("name", ""))

        if not candidate_directors:
            return 0.2  # Neutral

        user_directors = taste_manifest.get("directors", {})
        if not user_directors:
            return 0.2

        overlap_score = 0.0
        for director in candidate_directors:
            director_name = director.lower() if isinstance(director, str) else ""
            for ud, score in user_directors.items():
                if ud.lower() == director_name:
                    overlap_score += score
                    break

        return min(1.0, overlap_score)

    def _score_rating(self, candidate: dict[str, Any]) -> float:
        """Normalize TMDb rating (0-10) to 0-1 score."""
        rating = candidate.get("tmdb_rating", 0)
        if not rating or rating <= 0:
            return 0.3  # Neutral for unrated
        # TMDb ratings are 0-10, divide by 10
        # Apply a sigmoid-like curve to favor highly-rated content
        normalized = rating / 10.0
        # Boost scores above 7, penalize below 5
        if rating >= 7:
            normalized = min(1.0, normalized * 1.2)
        elif rating < 5:
            normalized = max(0.0, normalized * 0.5)
        return round(normalized, 4)

    def _score_recency(self, candidate: dict[str, Any]) -> float:
        """Score based on release date recency. Newer = higher score."""
        release_date = candidate.get("release_date", "")
        if not release_date or len(release_date) < 4:
            return 0.3  # Neutral for unknown dates

        try:
            year = int(release_date[:4])
        except ValueError:
            return 0.3

        current_year = datetime.now(timezone.utc).year
        years_ago = current_year - year

        # Exponential decay: recent releases score high, old ones decay
        # Half-life of ~15 years
        score = math.exp(-years_ago / 15.0)
        return round(min(1.0, score), 4)

    def _find_influences(
        self, candidate: dict[str, Any], taste_manifest: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """
        Find which watched titles influenced this recommendation.

        Returns a list of titles that share genres, cast, or directors with the candidate.
        """
        influences: list[dict[str, Any]] = []

        # This would normally query the watch_history table to find titles
        # that share genres/cast/directors with the candidate.
        # For now, we return genre-based influences.
        candidate_genres = set()
        for g in candidate.get("genres", []):
            if isinstance(g, str):
                candidate_genres.add(g.lower())

        user_genres = taste_manifest.get("genres", {})
        for genre, affinity in user_genres.items():
            if genre.lower() in candidate_genres:
                influences.append({
                    "type": "genre_match",
                    "genre": genre,
                    "affinity": affinity,
                })

        # Cast-based influences
        candidate_cast = set()
        for a in candidate.get("cast", []):
            if isinstance(a, str):
                candidate_cast.add(a.lower())

        user_actors = taste_manifest.get("actors", {})
        for actor, affinity in user_actors.items():
            if actor.lower() in candidate_cast:
                influences.append({
                    "type": "cast_match",
                    "actor": actor,
                    "affinity": affinity,
                })

        return influences[:10]  # Limit to top 10 influences

    def rank_with_diversity(
        self,
        scored_candidates: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        Apply diversity rules and rank candidates.

        Ensures the final list isn't dominated by one genre/director/cast.
        Applies penalties to over-represented categories.
        """
        if not scored_candidates:
            return []

        # Sort by total score descending
        ranked = sorted(scored_candidates, key=lambda x: x.get("total_score", 0), reverse=True)

        # Track counts per genre, director, cast
        genre_counts: dict[str, int] = {}
        director_counts: dict[str, int] = {}
        cast_counts: dict[str, int] = {}
        result: list[dict[str, Any]] = []

        for candidate in ranked:
            genres = candidate.get("genres", [])
            cast = candidate.get("cast", [])
            crew = candidate.get("crew", [])

            # Check diversity limits
            genre_over = any(
                genre_counts.get(g.lower() if isinstance(g, str) else str(g).lower(), 0) >= self.max_same_genre
                for g in genres
            )
            cast_over = any(
                cast_counts.get(c.lower() if isinstance(c, str) else str(c).lower(), 0) >= self.max_same_cast
                for c in cast[:5]
            )

            directors = [
                m.get("name", "").lower()
                for m in crew
                if isinstance(m, dict) and m.get("job") == "Director"
            ]
            director_over = any(
                director_counts.get(d, 0) >= self.max_same_director for d in directors
            )

            if genre_over or cast_over or director_over:
                # Apply diversity penalty instead of hard exclusion
                penalty = 0.15
                candidate["total_score"] = max(0, candidate["total_score"] - penalty)
                candidate["score_breakdown"]["diversity_bonus"] = round(-penalty, 4)

            # Add to result and update counts
            result.append(candidate)
            for g in genres:
                gname = g.lower() if isinstance(g, str) else str(g).lower()
                genre_counts[gname] = genre_counts.get(gname, 0) + 1
            for c in cast[:5]:
                cname = c.lower() if isinstance(c, str) else str(c).lower()
                cast_counts[cname] = cast_counts.get(cname, 0) + 1
            for d in directors:
                director_counts[d] = director_counts.get(d, 0) + 1

        # Re-sort after diversity penalties
        result.sort(key=lambda x: x.get("total_score", 0), reverse=True)
        return result
