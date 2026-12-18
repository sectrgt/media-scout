"""
Watch history router — sync and view Plex watch history.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.security import get_current_user
from app.models.schemas import StatusResponse

router = APIRouter()


@router.get("", summary="List watch history")
async def list_history(
    user_id: int | None = None,
    limit: int = 100,
    offset: int = 0,
    user: dict = Depends(get_current_user),
):
    """List watch history items, optionally filtered by user."""
    from app.core.database import get_db

    db = await get_db()
    try:
        if user_id:
            cursor = await db.execute(
                "SELECT * FROM watch_history WHERE user_id = ? ORDER BY watched_at DESC LIMIT ? OFFSET ?",
                (user_id, limit, offset),
            )
            count_cursor = await db.execute(
                "SELECT COUNT(*) as total FROM watch_history WHERE user_id = ?", (user_id,)
            )
        else:
            cursor = await db.execute(
                "SELECT * FROM watch_history ORDER BY watched_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            )
            count_cursor = await db.execute("SELECT COUNT(*) as total FROM watch_history")
        rows = await cursor.fetchall()
        count_row = await count_cursor.fetchone()
        return {
            "items": [dict(row) for row in rows],
            "total": count_row["total"],
            "limit": limit,
            "offset": offset,
        }
    finally:
        await db.close()


@router.post("/sync", response_model=StatusResponse, summary="Sync watch history from Plex")
async def sync_history(user: dict = Depends(get_current_user)):
    """Trigger a manual sync of Plex watch history."""
    # Implementation in Stage 2 (Plex integration)
    return StatusResponse(
        status="pending",
        message="Watch history sync will be implemented in Stage 2 (Plex integration).",
    )


@router.get("/stats", summary="Watch history statistics")
async def history_stats(user: dict = Depends(get_current_user)):
    """Get aggregate watch history statistics."""
    from app.core.database import get_db

    db = await get_db()
    try:
        # Total watches
        cursor = await db.execute("SELECT COUNT(*) as total FROM watch_history")
        total = (await cursor.fetchone())["total"]

        # Per-user counts
        cursor = await db.execute(
            "SELECT u.plex_username, COUNT(*) as count FROM watch_history wh "
            "JOIN users u ON wh.user_id = u.id GROUP BY wh.user_id ORDER BY count DESC"
        )
        per_user = [dict(row) for row in await cursor.fetchall()]

        # Recent activity (last 7 days)
        cursor = await db.execute(
            "SELECT COUNT(*) as recent FROM watch_history WHERE watched_at > datetime('now', '-7 days')"
        )
        recent = (await cursor.fetchone())["recent"]

        return {"total_watches": total, "recent_7d": recent, "per_user": per_user}
    finally:
        await db.close()
