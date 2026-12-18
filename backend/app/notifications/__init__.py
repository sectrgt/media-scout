"""
Notifications package — extensible notification framework.

v0.1: In-app notifications only (stored in SQLite, displayed in web UI).
Future: Telegram, Discord, Signal, webhook channels.

Architecture:
- NotificationService: dispatches notifications to enabled channels
- Channels: pluggable notification destinations (in-app, telegram, discord, etc.)
- Each channel type is a class implementing the NotificationChannel interface
"""

from __future__ import annotations

import logging
from typing import Any, Protocol

logger = logging.getLogger(__name__)


class NotificationChannel(Protocol):
    """Interface for notification channels."""

    async def send(self, title: str, body: str, user_id: int | None = None, **kwargs: Any) -> bool:
        """Send a notification. Returns True on success."""
        ...


class InAppChannel:
    """In-app notification channel — stores notifications in SQLite for web UI display."""

    async def send(self, title: str, body: str, user_id: int | None = None, **kwargs: Any) -> bool:
        """Store notification in the notifications table."""
        from app.core.database import get_db

        db = await get_db()
        try:
            await db.execute(
                "INSERT INTO notifications (user_id, type, title, body) VALUES (?, ?, ?, ?)",
                (user_id, kwargs.get("type", "system"), title, body),
            )
            await db.commit()
            return True
        except Exception as e:
            logger.error("Failed to store in-app notification: %s", str(e))
            return False
        finally:
            await db.close()


# Future channel implementations:
# class TelegramChannel:
#     """Telegram bot notification channel."""
#     async def send(self, title: str, body: str, user_id: int | None = None, **kwargs: Any) -> bool:
#         ...
#
# class DiscordChannel:
#     """Discord webhook notification channel."""
#     async def send(self, title: str, body: str, user_id: int | None = None, **kwargs: Any) -> bool:
#         ...
#
# class SignalChannel:
#     """Signal notification channel."""
#     async def send(self, title: str, body: str, user_id: int | None = None, **kwargs: Any) -> bool:
#         ...
#
# class WebhookChannel:
#     """Generic webhook notification channel."""
#     async def send(self, title: str, body: str, user_id: int | None = None, **kwargs: Any) -> bool:
#         ...


class NotificationService:
    """Service that dispatches notifications to all enabled channels."""

    def __init__(self):
        self._channels: list[NotificationChannel] = [InAppChannel()]

    async def notify(
        self,
        title: str,
        body: str = "",
        user_id: int | None = None,
        notification_type: str = "system",
    ) -> None:
        """Send a notification through all enabled channels."""
        for channel in self._channels:
            try:
                await channel.send(title, body, user_id, type=notification_type)
            except Exception as e:
                logger.error("Notification channel failed: %s", str(e))


# Singleton
notification_service = NotificationService()
