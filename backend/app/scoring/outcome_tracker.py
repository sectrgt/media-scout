"""
Outcome tracker — tracks what happened with past recommendations and feeds back into scoring.

Tracks the lifecycle of a recommendation:
1. pending → generated but not yet reviewed
2. approved → operator approved (or auto-approved)
3. rejected → operator rejected
4. requested → pushed to Overseerr
5. downloaded → file available in Radarr/Sonarr
6. watched → detected in Plex watch history
7. ignored → no action taken after extended time

Outcome learning adjusts scoring weights based on patterns:
- If a user consistently approves genre X but rejects genre Y, boost/penalize accordingly
- If recommendations from certain sources (similar vs trending) perform better, weight them higher
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

import aiosqlite

logger = logging.getLogger(__name__)


class OutcomeTracker:
    """Tracks recommendation outcomes and feeds back into scoring."""

    def __init__(self, db_path: str):
        self.db_path = db_path

    async def update_outcome(self, recommendation_id: int, new_status: str, details: dict[str, Any] | None = None) -> None:
        """Update the status of a recommendation and log to decision log."""
        db = await aiosqlite.connect(self.db_path)
        try:
            await db.execute(
                "UPDATE recommendations SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (new_status, recommendation_id),
            )
            await db.execute(
                "INSERT INTO decision_log (event_type, details) VALUES (?, ?)",
                ("outcome", json.dumps({
                    "recommendation_id": recommendation_id,
                    "new_status": new_status,
                    "details": details or {},
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })),
            )
            await db.commit()
            logger.info("Outcome updated: rec_id=%d → %s", recommendation_id, new_status)
        finally:
            await db.close()

    async def get_outcome_stats(self, user_id: int | None = None) -> dict[str, Any]:
        """Get outcome statistics for recommendations."""
        db = await aiosqlite.connect(self.db_path)
        try:
            query = "SELECT status, COUNT(*) as count FROM recommendations"
            params: list = []
            if user_id:
                query += " WHERE user_id = ?"
                params.append(user_id)
            query += " GROUP BY status"

            cursor = await db.execute(query, params)
            status_counts = {row[0]: row[1] for row in await cursor.fetchall()}

            # Calculate approval rate
            total = sum(status_counts.values())
            approved = status_counts.get("approved", 0) + status_counts.get("requested", 0) + status_counts.get("downloaded", 0) + status_counts.get("watched", 0)
            approval_rate = (approved / total * 100) if total > 0 else 0

            # Genre performance: which genres lead to more approvals
            genre_performance: dict[str, dict[str, int]] = {}
            cursor = await db.execute(
                "SELECT score_breakdown, status FROM recommendations "
                + ("WHERE user_id = ?" if user_id else ""),
                params,
            )
            for row in await cursor.fetchall():
                breakdown = json.loads(row[0]) if row[0] else {}
                # This would need genre data from the recommendation itself
                # For now, we track status distribution
                status = row[1]
                if status not in genre_performance:
                    genre_performance[status] = {"count": 0}
                genre_performance[status]["count"] += 1

            return {
                "status_counts": status_counts,
                "total": total,
                "approval_rate": round(approval_rate, 1),
                "genre_performance": genre_performance,
            }
        finally:
            await db.close()

    async def compute_feedback_adjustments(self, user_id: int) -> dict[str, float]:
        """
        Compute scoring adjustments based on user feedback and outcomes.

        Returns a dict of adjustment factors to apply to the scoring engine.
        Positive values boost, negative values penalize.
        """
        db = await aiosqlite.connect(self.db_path)
        try:
            # Get all feedback for this user
            cursor = await db.execute(
                "SELECT rf.feedback, r.score_breakdown FROM recommendation_feedback rf "
                "JOIN recommendations r ON rf.recommendation_id = r.id "
                "WHERE rf.user_id = ?",
                (user_id,),
            )
            feedback_rows = await cursor.fetchall()

            if not feedback_rows:
                return {}

            # Count likes vs dislikes
            likes = sum(1 for row in feedback_rows if row[0] == "like")
            dislikes = sum(1 for row in feedback_rows if row[0] == "dislike")
            total = likes + dislikes

            if total == 0:
                return {}

            # Compute a general adjustment factor
            like_ratio = likes / total
            adjustments: dict[str, float] = {}

            # If user likes most recommendations, slightly boost overall scores
            # If they dislike most, penalize
            if like_ratio > 0.7:
                adjustments["overall_boost"] = 0.05
            elif like_ratio < 0.3:
                adjustments["overall_penalty"] = -0.05

            return adjustments
        finally:
            await db.close()

    async def check_overseerr_outcomes(self, overseerr_client) -> None:
        """
        Check Overseerr for status changes on tracked requests and update outcomes.

        Called by the scheduler's track_outcomes job.
        """
        db = await aiosqlite.connect(self.db_path)
        try:
            # Get all tracked Overseerr requests that aren't yet resolved
            cursor = await db.execute(
                "SELECT * FROM overseerr_requests WHERE status NOT IN ('available', 'downloaded', 'watched')"
            )
            requests = await cursor.fetchall()

            if not requests:
                return

            # Get current request statuses from Overseerr
            overseerr_requests = await overseerr_client.list_requests(take=500)
            request_status_map = {r["id"]: r["status"] for r in overseerr_requests if r.get("id")}

            for req in requests:
                overseerr_id = req["overseerr_request_id"]
                if overseerr_id is None:
                    continue

                current_status = request_status_map.get(overseerr_id)
                if current_status and current_status != req["status"]:
                    # Update our tracking
                    await db.execute(
                        "UPDATE overseerr_requests SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                        (current_status, req["id"]),
                    )

                    # Update recommendation status if available
                    if req["recommendation_id"]:
                        rec_status = self._map_overseerr_status(current_status)
                        if rec_status:
                            await db.execute(
                                "UPDATE recommendations SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                                (rec_status, req["recommendation_id"]),
                            )

                    # Log to decision log
                    await db.execute(
                        "INSERT INTO decision_log (event_type, tmdb_id, title, details) VALUES (?, ?, ?, ?)",
                        (
                            "outcome",
                            req["tmdb_id"],
                            "",
                            json.dumps({
                                "overseerr_request_id": overseerr_id,
                                "old_status": req["status"],
                                "new_status": current_status,
                            }),
                        ),
                    )

            await db.commit()
            logger.info("Outcome tracking: checked %d Overseerr requests", len(requests))
        finally:
            await db.close()

    def _map_overseerr_status(self, overseerr_status: str) -> str | None:
        """Map Overseerr status to our recommendation status."""
        status_map = {
            "pending": "requested",
            "approved": "requested",
            "declined": "rejected",
            "available": "downloaded",
            "partial": "requested",
        }
        return status_map.get(overseerr_status.lower())
