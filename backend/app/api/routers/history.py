"""
Watch history router — sync and view Plex watch history.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query

from app.core.security import get_current_user
from app.models.schemas import StatusResponse
from app.services.factory import get_plex_client, get_tmdb_client

logger = logging.getLogger(__name__)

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
    """Trigger a sync of Plex watch history for all users."""
    from app.core.database import get_db
    from app.services.factory import get_plex_client, get_tmdb_client

    plex_client = await get_plex_client()
    if not plex_client:
        return StatusResponse(status="error", message="Plex not configured. Run setup first.")

    tmdb_client = await get_tmdb_client()

    try:
        db = await get_db()

        # 1. Get all Plex users
        plex_users = await plex_client.get_users()
        if not plex_users:
            return StatusResponse(status="error", message="No Plex users found or Plex connection failed")

        # Insert/update users in database
        for plex_user in plex_users:
            await db.execute(
                "INSERT OR IGNORE INTO users (plex_user_id, plex_username, display_name) "
                "VALUES (?, ?, ?)",
                (
                    plex_user.get("plex_user_id"),
                    plex_user.get("plex_username"),
                    plex_user.get("display_name"),
                ),
            )
        await db.commit()

        # 2. Get watch history for each user
        total_synced = 0
        for plex_user in plex_users:
            plex_user_id = plex_user.get("plex_user_id")
            if not plex_user_id:
                continue

            # Get our internal user ID
            cursor = await db.execute(
                "SELECT id FROM users WHERE plex_user_id = ?", (plex_user_id,)
            )
            user_row = await cursor.fetchone()
            if not user_row:
                continue
            internal_user_id = user_row["id"]

            # Fetch watch history from Plex
            watch_items = await plex_client.get_watch_history(user_id=plex_user_id, limit=10000)

            for item in watch_items:
                # Resolve TMDb ID if not present from Plex
                tmdb_id = item.get("tmdb_id")
                if not tmdb_id and tmdb_client and item.get("imdb_id"):
                    # Try to find TMDb ID via imdb ID
                    tmdb_result = await tmdb_client.get_by_external_id(imdb_id=item.get("imdb_id"))
                    if tmdb_result:
                        tmdb_id = tmdb_result.get("tmdb_id")

                await db.execute(
                    "INSERT OR REPLACE INTO watch_history "
                    "(user_id, plex_rating_key, title, media_type, tmdb_id, imdb_id, tvdb_id, "
                    "watched_at, watch_duration_ms, completion_pct, metadata_json) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        internal_user_id,
                        item.get("plex_rating_key", ""),
                        item.get("title", "Unknown"),
                        item.get("media_type", "movie"),
                        tmdb_id,
                        item.get("imdb_id"),
                        item.get("tvdb_id"),
                        item.get("watched_at", datetime.now(timezone.utc).isoformat()),
                        item.get("watch_duration_ms", 0),
                        item.get("completion_pct", 0.0),
                        json.dumps(item.get("metadata", {})),
                    ),
                )
                total_synced += 1

        await db.commit()

        # Log to decision log
        await db.execute(
            "INSERT INTO decision_log (event_type, details) VALUES (?, ?)",
            ("sync", json.dumps({"total_synced": total_synced, "users_synced": len(plex_users)})),
        )
        await db.commit()

        return StatusResponse(
            status="ok",
            message=f"Synced {total_synced} watch history items across {len(plex_users)} users",
        )
    except Exception as e:
        logger.error("Watch history sync failed: %s", str(e))
        return StatusResponse(status="error", message=f"Sync failed: {str(e)}")
    finally:
        await plex_client.close()
        await db.close() if 'db' in locals() else None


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

        # Genre distribution (from metadata_json if available)
        cursor = await db.execute("SELECT metadata_json FROM watch_history LIMIT 1000")
        genre_counts: dict[str, int] = {}
        for row in await cursor.fetchall():
            if row["metadata_json"]:
                try:
                    meta = json.loads(row["metadata_json"])
                    # Genres would need to be populated from TMDb enrichment
                    # This is a placeholder for Stage 3 enrichment
                except Exception:
                    pass

        return {
            "total_watches": total,
            "recent_7d": recent,
            "per_user": per_user,
            "genre_distribution": genre_counts,
        }
    finally:
        await db.close()
