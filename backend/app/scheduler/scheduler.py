"""
Scheduler — manages periodic jobs using APScheduler.

Jobs:
- Watch history sync (from Plex)
- Recommendation generation
- Outcome tracking (check request/watch status)

Jobs are configurable from the web UI and stored in the database.
"""

from __future__ import annotations

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import settings
from app.core.database import get_config_value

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

    scheduler.start()
    logger.info("Scheduler started with %d jobs", len(scheduler.get_jobs()))
    return scheduler


async def sync_watch_history() -> None:
    """Sync watch history from Plex. Implementation in Stage 2."""
    logger.info("Watch history sync job triggered (implementation in Stage 2)")


async def generate_recommendations_job() -> None:
    """Generate recommendations for all users. Implementation in Stage 3."""
    logger.info("Recommendation generation job triggered (implementation in Stage 3)")
