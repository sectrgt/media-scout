"""
Notifications router — in-app notifications for v0.1, extensible framework for
Telegram/Discord/Signal/webhooks in future versions.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException

from app.core.security import get_current_user
from app.models.schemas import NotificationChannelCreate, StatusResponse

router = APIRouter()


@router.get("", summary="List notifications")
async def list_notifications(
    user_id: int | None = None,
    unread_only: bool = False,
    limit: int = 50,
    user: dict = Depends(get_current_user),
):
    """List in-app notifications."""
    from app.core.database import get_db

    db = await get_db()
    try:
        query = "SELECT * FROM notifications WHERE 1=1"
        params: list = []
        if user_id:
            query += " AND (user_id = ? OR user_id IS NULL)"
            params.append(user_id)
        if unread_only:
            query += " AND read = 0"
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        await db.close()


@router.post("/{notification_id}/read", response_model=StatusResponse, summary="Mark as read")
async def mark_read(notification_id: int, user: dict = Depends(get_current_user)):
    """Mark a notification as read."""
    from app.core.database import get_db

    db = await get_db()
    try:
        await db.execute("UPDATE notifications SET read = 1 WHERE id = ?", (notification_id,))
        await db.commit()
        return StatusResponse(status="ok", message="Notification marked as read")
    finally:
        await db.close()


@router.post("/read-all", response_model=StatusResponse, summary="Mark all as read")
async def mark_all_read(user_id: int | None = None, user: dict = Depends(get_current_user)):
    """Mark all notifications as read."""
    from app.core.database import get_db

    db = await get_db()
    try:
        if user_id:
            await db.execute(
                "UPDATE notifications SET read = 1 WHERE user_id = ? OR user_id IS NULL", (user_id,)
            )
        else:
            await db.execute("UPDATE notifications SET read = 1")
        await db.commit()
        return StatusResponse(status="ok", message="All notifications marked as read")
    finally:
        await db.close()


# ── Notification channels (extensible framework) ──

@router.get("/channels", summary="List notification channels")
async def list_channels(user: dict = Depends(get_current_user)):
    """List configured notification channels (in-app, Telegram, Discord, etc.)."""
    from app.core.database import get_db

    db = await get_db()
    try:
        cursor = await db.execute("SELECT * FROM notification_channels ORDER BY created_at")
        rows = await cursor.fetchall()
        return [
            {
                **dict(row),
                "config": json.loads(row["config"]) if row["config"] else {},
                "enabled": bool(row["enabled"]),
            }
            for row in rows
        ]
    finally:
        await db.close()


@router.post("/channels", response_model=StatusResponse, summary="Add notification channel")
async def add_channel(channel: NotificationChannelCreate, user: dict = Depends(get_current_user)):
    """Add a notification channel (extensible: in-app, telegram, discord, signal, webhook)."""
    from app.core.database import get_db

    db = await get_db()
    try:
        await db.execute(
            "INSERT INTO notification_channels (channel_type, name, config, enabled) "
            "VALUES (?, ?, ?, ?)",
            (channel.channel_type, channel.name, channel.model_dump_json(), int(channel.enabled)),
        )
        await db.commit()
        return StatusResponse(status="ok", message=f"Notification channel '{channel.name}' added")
    finally:
        await db.close()


@router.delete("/channels/{channel_id}", response_model=StatusResponse, summary="Remove notification channel")
async def remove_channel(channel_id: int, user: dict = Depends(get_current_user)):
    """Remove a notification channel."""
    from app.core.database import get_db

    db = await get_db()
    try:
        await db.execute("DELETE FROM notification_channels WHERE id = ?", (channel_id,))
        await db.commit()
        return StatusResponse(status="ok", message="Notification channel removed")
    finally:
        await db.close()
