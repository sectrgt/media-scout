"""
Recommendations router — generate, list, approve, reject, and provide feedback.
"""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.config import settings
from app.core.security import get_current_user
from app.models.schemas import RecommendationFeedback, StatusResponse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("", summary="List recommendations")
async def list_recommendations(
    user_id: int | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
    user: dict = Depends(get_current_user),
):
    """List recommendations, optionally filtered by user or status."""
    from app.core.database import get_db

    db = await get_db()
    try:
        query = "SELECT * FROM recommendations WHERE 1=1"
        params: list = []
        if user_id:
            query += " AND user_id = ?"
            params.append(user_id)
        if status:
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY total_score DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        return {
            "items": [
                {
                    **dict(row),
                    "score_breakdown": json.loads(row["score_breakdown"]) if row["score_breakdown"] else {},
                    "influenced_by": json.loads(row["influenced_by"]) if row["influenced_by"] else None,
                }
                for row in rows
            ],
            "limit": limit,
            "offset": offset,
        }
    finally:
        await db.close()


@router.post("/generate", summary="Generate recommendations")
async def generate_recommendations(
    user_id: int | None = None,
    dry_run: bool = True,
    auto_request: bool = False,
    limit: int = 20,
    user: dict = Depends(get_current_user),
):
    """
    Trigger recommendation generation.

    Args:
        user_id: Generate for specific user (None = all users)
        dry_run: If True, only preview without saving
        auto_request: If True (and not dry_run), auto-request top candidates via Overseerr
        limit: Max recommendations per user
    """
    from app.scoring.pipeline import RecommendationPipeline

    pipeline = RecommendationPipeline(settings.database_path)

    if user_id:
        result = await pipeline.generate_for_user(
            user_id=user_id,
            dry_run=dry_run,
            auto_request=auto_request,
            limit=limit,
        )
    else:
        result = await pipeline.generate_for_all_users(
            dry_run=dry_run,
            auto_request=auto_request,
        )

    return result


@router.post("/{rec_id}/approve", response_model=StatusResponse, summary="Approve a recommendation")
async def approve_recommendation(rec_id: int, user: dict = Depends(get_current_user)):
    """Approve a recommendation and trigger an Overseerr request."""
    from app.core.database import get_db
    from app.services.factory import get_overseerr_client

    db = await get_db()
    overseerr_client = None
    try:
        # Get the recommendation
        cursor = await db.execute("SELECT * FROM recommendations WHERE id = ?", (rec_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Recommendation not found")

        # Submit to Overseerr
        overseerr_client = await get_overseerr_client()
        if overseerr_client:
            result = await overseerr_client.submit_request(
                tmdb_id=row["tmdb_id"],
                media_type=row["media_type"],
            )

            # Track in overseerr_requests table
            if result.get("success"):
                await db.execute(
                    "INSERT OR REPLACE INTO overseerr_requests "
                    "(recommendation_id, overseerr_request_id, media_type, tmdb_id, status) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        rec_id,
                        result.get("request_id"),
                        row["media_type"],
                        row["tmdb_id"],
                        result.get("status", "pending"),
                    ),
                )

            # Update recommendation status
            await db.execute(
                "UPDATE recommendations SET status = 'requested', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (rec_id,),
            )

            # Log to decision log
            await db.execute(
                "INSERT INTO decision_log (event_type, tmdb_id, title, details) VALUES (?, ?, ?, ?)",
                (
                    "request",
                    row["tmdb_id"],
                    row["title"],
                    json.dumps({
                        "recommendation_id": rec_id,
                        "overseerr_result": result,
                        "media_type": row["media_type"],
                    }),
                ),
            )
            await db.commit()

            return StatusResponse(
                status="ok",
                message=f"Request submitted to Overseerr: {result.get('status', 'pending')}",
            )
        else:
            return StatusResponse(
                status="error",
                message="Overseerr not configured — cannot submit request",
            )
    finally:
        await db.close()
        if overseerr_client:
            await overseerr_client.close()


@router.post("/{rec_id}/reject", response_model=StatusResponse, summary="Reject a recommendation")
async def reject_recommendation(rec_id: int, user: dict = Depends(get_current_user)):
    """Reject a recommendation."""
    from app.core.database import get_db

    db = await get_db()
    try:
        await db.execute(
            "UPDATE recommendations SET status = 'rejected', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (rec_id,),
        )
        await db.commit()
        return StatusResponse(status="ok", message="Recommendation rejected")
    finally:
        await db.close()


@router.post("/{rec_id}/feedback", response_model=StatusResponse, summary="Provide feedback on a recommendation")
async def give_feedback(
    rec_id: int,
    feedback: RecommendationFeedback,
    user: dict = Depends(get_current_user),
):
    """Record user feedback (like/dislike/notinterested) on a recommendation."""
    from app.core.database import get_db

    db = await get_db()
    try:
        await db.execute(
            "INSERT OR REPLACE INTO recommendation_feedback (user_id, recommendation_id, feedback) "
            "VALUES (?, ?, ?)",
            (user["user_id"] or 1, rec_id, feedback.feedback),
        )
        await db.commit()
        return StatusResponse(status="ok", message=f"Feedback recorded: {feedback.feedback}")
    finally:
        await db.close()


@router.get("/decision-log", summary="View decision log (War Room)")
async def decision_log(
    event_type: str | None = None,
    limit: int = 100,
    offset: int = 0,
    user: dict = Depends(get_current_user),
):
    """View the decision log / War Room — full operational trail."""
    from app.core.database import get_db

    db = await get_db()
    try:
        query = "SELECT * FROM decision_log"
        params: list = []
        if event_type:
            query += " WHERE event_type = ?"
            params.append(event_type)
        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        return [
            {
                **dict(row),
                "details": json.loads(row["details"]) if row["details"] else None,
            }
            for row in rows
        ]
    finally:
        await db.close()


@router.get("/outcomes", summary="View outcome statistics")
async def outcome_stats(user_id: int | None = None, user: dict = Depends(get_current_user)):
    """Get outcome statistics — approval rates, status distribution, genre performance."""
    from app.scoring.outcome_tracker import OutcomeTracker

    tracker = OutcomeTracker(settings.database_path)
    return await tracker.get_outcome_stats(user_id)
