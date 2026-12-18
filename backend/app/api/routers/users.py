"""
Users router — list users, view/edit taste profiles, manage hard blocks.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException

from app.core.security import get_current_user
from app.models.schemas import TasteManifest, HardBlockCreate, StatusResponse, UserResponse

router = APIRouter()


@router.get("", summary="List all tracked Plex users")
async def list_users(user: dict = Depends(get_current_user)):
    """List all Plex users tracked by MediaScout."""
    from app.core.database import get_db

    db = await get_db()
    try:
        cursor = await db.execute("SELECT * FROM users ORDER BY plex_username")
        rows = await cursor.fetchall()
        return [
            {
                "id": row["id"],
                "plex_user_id": row["plex_user_id"],
                "plex_username": row["plex_username"],
                "display_name": row["display_name"],
                "avatar_url": row["avatar_url"],
                "is_admin": bool(row["is_admin"]),
                "has_taste_profile": bool(row["taste_manifest"]),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]
    finally:
        await db.close()


@router.get("/{user_id}/profile", summary="Get user taste profile")
async def get_taste_profile(user_id: int, user: dict = Depends(get_current_user)):
    """Get a user's taste manifest (profile)."""
    from app.core.database import get_db

    db = await get_db()
    try:
        cursor = await db.execute("SELECT taste_manifest FROM users WHERE id = ?", (user_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")
        manifest = json.loads(row["taste_manifest"]) if row["taste_manifest"] else None
        return {"user_id": user_id, "taste_manifest": manifest}
    finally:
        await db.close()


@router.put("/{user_id}/profile", summary="Update user taste profile")
async def update_taste_profile(user_id: int, manifest: TasteManifest, user: dict = Depends(get_current_user)):
    """Update a user's taste manifest (operator can edit)."""
    from app.core.database import get_db

    db = await get_db()
    try:
        await db.execute(
            "UPDATE users SET taste_manifest = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (manifest.model_dump_json(), user_id),
        )
        await db.commit()
        return StatusResponse(status="ok", message="Taste profile updated")
    finally:
        await db.close()


@router.get("/{user_id}/blocks", summary="List hard blocks for a user")
async def list_hard_blocks(user_id: int, user: dict = Depends(get_current_user)):
    """List hard-blocked titles for a user."""
    from app.core.database import get_db

    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM hard_blocks WHERE user_id = ? OR user_id IS NULL", (user_id,)
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        await db.close()


@router.post("/blocks", summary="Add a hard block")
async def add_hard_block(block: HardBlockCreate, user: dict = Depends(get_current_user)):
    """Add a title to the hard-block list (prevents it from being recommended)."""
    from app.core.database import get_db

    db = await get_db()
    try:
        await db.execute(
            "INSERT OR IGNORE INTO hard_blocks (user_id, tmdb_id, media_type, title, reason) "
            "VALUES (?, ?, ?, ?, ?)",
            (block.user_id, block.tmdb_id, block.media_type, block.title, block.reason),
        )
        await db.commit()
        return StatusResponse(status="ok", message="Hard block added")
    finally:
        await db.close()


@router.delete("/blocks/{block_id}", summary="Remove a hard block")
async def remove_hard_block(block_id: int, user: dict = Depends(get_current_user)):
    """Remove a title from the hard-block list."""
    from app.core.database import get_db

    db = await get_db()
    try:
        await db.execute("DELETE FROM hard_blocks WHERE id = ?", (block_id,))
        await db.commit()
        return StatusResponse(status="ok", message="Hard block removed")
    finally:
        await db.close()
