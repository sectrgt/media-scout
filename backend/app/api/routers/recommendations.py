"""
Recommendations router — generate, list, approve, reject, and provide feedback.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.security import get_current_user
from app.models.schemas import RecommendationFeedback, StatusResponse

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


@router.post("/generate", response_model=StatusResponse, summary="Generate recommendations")
async def generate_recommendations(
    user_id: int | None = None,
    dry_run: bool = True,
    user: dict = Depends(get_current_user),
):
    """Trigger recommendation generation. Defaults to dry-run (preview only)."""
    # Implementation in Stage 3 (scoring engine)
    return StatusResponse(
        status="pending",
        message=f"Recommendation generation will be implemented in Stage 3. Dry run: {dry_run}",
    )


@router.post("/{rec_id}/approve", response_model=StatusResponse, summary="Approve a recommendation")
async def approve_recommendation(rec_id: int, user: dict = Depends(get_current_user)):
    """Approve a recommendation and trigger an Overseerr request."""
    from app.core.database import get_db

    db = await get_db()
    try:
        await db.execute(
            "UPDATE recommendations SET status = 'approved', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (rec_id,),
        )
        await db.commit()
        # TODO: Trigger Overseerr request in Stage 2/3
        return StatusResponse(status="ok", message="Recommendation approved (request pending)")
    finally:
        await db.close()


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
