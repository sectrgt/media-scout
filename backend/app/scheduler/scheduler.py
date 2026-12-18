"""
Scheduler — manages periodic jobs using APScheduler.

Jobs:
- Watch history sync (from Plex)
- Recommendation generation
- Outcome tracking (check request/watch status)

Jobs are configurable from the web UI and stored in the database.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import settings
from app.core.database import get_config_value, get_db

logger = logging.getLogger(__name__)


async def start_scheduler() -> AsyncIOScheduler | None:
    """Start the APScheduler with configured jobs."""
    if not settings.scheduler_enabled:
        logger.info("Scheduler disabled by config")
        return None

    # Check if setup is complete before starting jobs
    plex_url = await get_config_value("plex_url")
    if not plex_url:
        logger.info("Setup not complete — scheduler will start after setup")
        return None

    scheduler = AsyncIOScheduler()

    # Watch history sync job
    sync_hours = int(await get_config_value("sync_interval_hours", str(settings.sync_interval_hours)))
    scheduler.add_job(
        sync_watch_history,
        "interval",
        hours=sync_hours,
        id="sync_history",
        name="Sync Plex Watch History",
        replace_existing=True,
    )

    # Recommendation generation job
    rec_hours = int(
        await get_config_value("recommend_interval_hours", str(settings.recommend_interval_hours))
    )
    scheduler.add_job(
        generate_recommendations_job,
        "interval",
        hours=rec_hours,
        id="generate_recs",
        name="Generate Recommendations",
        replace_existing=True,
    )

    # Outcome tracking job (check Overseerr request statuses every hour)
    scheduler.add_job(
        track_outcomes,
        "interval",
        hours=1,
        id="track_outcomes",
        name="Track Outcomes",
        replace_existing=True,
    )

    scheduler.start()
    logger.info("Scheduler started with %d jobs", len(scheduler.get_jobs()))
    return scheduler


async def sync_watch_history() -> None:
    """Sync watch history from Plex — called by scheduler."""
    logger.info("Watch history sync job started")

    from app.services.factory import get_plex_client, get_tmdb_client

    plex_client = await get_plex_client()
    if not plex_client:
        logger.warning("Plex not configured, skipping sync")
        return

    tmdb_client = await get_tmdb_client()

    try:
        db = await get_db()

        # Get all Plex users
        plex_users = await plex_client.get_users()
        for plex_user in plex_users:
            plex_user_id = plex_user.get("plex_user_id")
            if not plex_user_id:
                continue

            # Ensure user exists in our DB
            await db.execute(
                "INSERT OR IGNORE INTO users (plex_user_id, plex_username, display_name) "
                "VALUES (?, ?, ?)",
                (
                    plex_user_id,
                    plex_user.get("plex_username"),
                    plex_user.get("display_name"),
                ),
            )
            await db.commit()

            cursor = await db.execute(
                "SELECT id FROM users WHERE plex_user_id = ?", (plex_user_id,)
            )
            user_row = await cursor.fetchone()
            if not user_row:
                continue
            internal_user_id = user_row["id"]

            # Fetch watch history
            watch_items = await plex_client.get_watch_history(user_id=plex_user_id, limit=10000)

            for item in watch_items:
                # Resolve TMDb ID if missing
                tmdb_id = item.get("tmdb_id")
                if not tmdb_id and tmdb_client and item.get("imdb_id"):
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

        await db.commit()

        # Log to decision log
        await db.execute(
            "INSERT INTO decision_log (event_type, details) VALUES (?, ?)",
            ("sync", json.dumps({
                "total_synced": len(watch_items) if 'watch_items' in dir() else 0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })),
        )
        await db.commit()
        logger.info("Watch history sync completed")

    except Exception as e:
        logger.error("Watch history sync failed: %s", str(e))
    finally:
        await plex_client.close()
        if tmdb_client:
            await tmdb_client.close()
        if 'db' in locals():
            await db.close()


async def generate_recommendations_job() -> None:
    """Generate recommendations for all users. Implementation in Stage 3."""
    logger.info("Recommendation generation job triggered (full implementation in Stage 3)")

    # The scoring engine will be implemented in Stage 3
    # For now, we just log that the job ran
    try:
        db = await get_db()
        await db.execute(
            "INSERT INTO decision_log (event_type, details) VALUES (?, ?)",
            ("recommend", json.dumps({"status": "stub", "message": "Full implementation in Stage 3"})),
        )
        await db.commit()
        await db.close()
    except Exception as e:
        logger.error("Recommendation job logging failed: %s", str(e))


async def track_outcomes() -> None:
    """Track outcomes of previous recommendations by checking Overseerr request statuses."""
    logger.info("Outcome tracking job started")

    from app.services.factory import get_overseerr_client

    overseerr_client = await get_overseerr_client()
    if not overseerr_client:
        logger.debug("Overseerr not configured, skipping outcome tracking")
        return

    try:
        db = await get_db()

        # Get all tracked Overseerr requests
        cursor = await db.execute("SELECT * FROM overseerr_requests")
        requests = await cursor.fetchall()

        for req in requests:
            # Check current status in Overseerr
            # For now, we just log that we checked
            pass

        await db.close()
    except Exception as e:
        logger.error("Outcome tracking failed: %s", str(e))
    finally:
        await overseerr_client.close()
