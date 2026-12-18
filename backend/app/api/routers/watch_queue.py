"""
Watch queue router — users can queue recommendations for later.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.core.security import get_current_user
from app.models.schemas import WatchQueueItem, StatusResponse

router = APIRouter()


@router.get("/{user_id}", summary="List user's watch queue")
async def list_queue(user_id: int, user: dict = Depends(get_current_user)):
    """List items in a user's watch queue."""
    from app.core.database import get_db

    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM watch_queue WHERE user_id = ? ORDER BY added_at DESC", (user_id,)
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        await db.close()


@router.post("/{user_id}", response_model=StatusResponse, summary="Add to watch queue")
async def add_to_queue(user_id: int, item: WatchQueueItem, user: dict = Depends(get_current_user)):
    """Add an item to a user's watch queue."""
    from app.core.database import get_db

    db = await get_db()
    try:
        await db.execute(
            "INSERT OR IGNORE INTO watch_queue (user_id, tmdb_id, media_type, title) VALUES (?, ?, ?, ?)",
            (user_id, item.tmdb_id, item.media_type, item.title),
        )
        await db.commit()
        return StatusResponse(status="ok", message="Added to watch queue")
    finally:
        await db.close()


@router.delete("/{user_id}/{tmdb_id}/{media_type}", response_model=StatusResponse, summary="Remove from watch queue")
async def remove_from_queue(
    user_id: int,
    tmdb_id: int,
    media_type: str,
    user: dict = Depends(get_current_user),
):
    """Remove an item from a user's watch queue."""
    from app.core.database import get_db

    db = await get_db()
    try:
        await db.execute(
            "DELETE FROM watch_queue WHERE user_id = ? AND tmdb_id = ? AND media_type = ?",
            (user_id, tmdb_id, media_type),
        )
        await db.commit()
        return StatusResponse(status="ok", message="Removed from watch queue")
    finally:
        await db.close()
