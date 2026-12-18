"""
Database layer — SQLite with async support and sqlite-vec for vector similarity.

Uses aiosqlite for async access. The database file lives at the configured path
(default /data/media_scout.db inside the container).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import aiosqlite

from app.core.config import settings

logger = logging.getLogger(__name__)

# Global connection reference — we use a single connection for sqlite-vec extension loading
_db_path: str = settings.database_path

# Schema version — increment when schema changes
SCHEMA_VERSION = 1

SCHEMA_SQL = """
-- Config table: key-value store for setup wizard settings
CREATE TABLE IF NOT EXISTS config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Users table: Plex users tracked by MediaScout
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plex_user_id INTEGER UNIQUE,
    plex_username TEXT NOT NULL,
    display_name TEXT,
    avatar_url TEXT,
    is_admin INTEGER DEFAULT 0,
    taste_manifest TEXT,  -- JSON: genre preferences, cast/director affinities, etc.
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Watch history table: items watched by users
CREATE TABLE IF NOT EXISTS watch_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    plex_rating_key TEXT NOT NULL,
    title TEXT NOT NULL,
    media_type TEXT NOT NULL,  -- movie | tv_show | tv_episode
    tmdb_id INTEGER,
    imdb_id TEXT,
    tvdb_id INTEGER,
    watched_at TIMESTAMP NOT NULL,
    watch_duration_ms INTEGER,
    completion_pct REAL,  -- 0-100, how much was watched
    metadata_json TEXT,  -- Additional TMDb metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id),
    UNIQUE(user_id, plex_rating_key, watched_at)
);

-- Recommendations table: generated recommendations
CREATE TABLE IF NOT EXISTS recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    tmdb_id INTEGER NOT NULL,
    media_type TEXT NOT NULL,  -- movie | tv
    title TEXT NOT NULL,
    poster_path TEXT,
    overview TEXT,
    release_date TEXT,
    tmdb_rating REAL,
    total_score REAL NOT NULL,
    score_breakdown TEXT NOT NULL,  -- JSON: detailed score components
    llm_reason TEXT,  -- Human-readable explanation from LLM
    influenced_by TEXT,  -- JSON: list of watched titles that influenced this rec
    status TEXT DEFAULT 'pending',  -- pending | approved | rejected | requested | downloaded | watched | ignored
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id),
    UNIQUE(user_id, tmdb_id, media_type)
);

-- User feedback on recommendations
CREATE TABLE IF NOT EXISTS recommendation_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    recommendation_id INTEGER NOT NULL,
    feedback TEXT NOT NULL,  -- like | dislike | notinterested
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (recommendation_id) REFERENCES recommendations(id),
    UNIQUE(user_id, recommendation_id)
);

-- Watch queue: user's saved recommendations for later
CREATE TABLE IF NOT EXISTS watch_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    tmdb_id INTEGER NOT NULL,
    media_type TEXT NOT NULL,
    title TEXT NOT NULL,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id),
    UNIQUE(user_id, tmdb_id, media_type)
);

-- Overseerr requests tracking
CREATE TABLE IF NOT EXISTS overseerr_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recommendation_id INTEGER,
    overseerr_request_id INTEGER,
    media_type TEXT NOT NULL,
    tmdb_id INTEGER NOT NULL,
    tvdb_id INTEGER,
    status TEXT NOT NULL,  -- pending | approved | declined | available | partial
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (recommendation_id) REFERENCES recommendations(id)
);

-- Decision log / War Room
CREATE TABLE IF NOT EXISTS decision_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,  -- sync | recommend | request | skip | outcome | rebuild | profile_update
    user_id INTEGER,
    tmdb_id INTEGER,
    title TEXT,
    details TEXT,  -- JSON with full context
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Hard blocks: titles the user/operator never wants recommended
CREATE TABLE IF NOT EXISTS hard_blocks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,  -- NULL = global block
    tmdb_id INTEGER NOT NULL,
    media_type TEXT NOT NULL,
    title TEXT NOT NULL,
    reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(tmdb_id, COALESCE(user_id, -1))
);

-- Notifications (in-app for v0.1, extensible for Telegram/Discord/etc.)
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    type TEXT NOT NULL,  -- recommendation_ready | request_fulfilled | sync_complete | system | error
    title TEXT NOT NULL,
    body TEXT,
    read INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Notification channel config (extensible framework)
CREATE TABLE IF NOT EXISTS notification_channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_type TEXT NOT NULL,  -- in_app | telegram | discord | signal | webhook
    name TEXT NOT NULL,
    config TEXT NOT NULL,  -- JSON: channel-specific config (bot token, webhook URL, etc.)
    enabled INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Scheduled job state
CREATE TABLE IF NOT EXISTS job_state (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_name TEXT UNIQUE NOT NULL,
    last_run TIMESTAMP,
    next_run TIMESTAMP,
    last_status TEXT,  -- success | error | running
    last_error TEXT,
    run_count INTEGER DEFAULT 0
);

-- Schema version tracking
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_watch_history_user ON watch_history(user_id);
CREATE INDEX IF NOT EXISTS idx_watch_history_watched ON watch_history(watched_at);
CREATE INDEX IF NOT EXISTS idx_recommendations_user ON recommendations(user_id);
CREATE INDEX IF NOT EXISTS idx_recommendations_status ON recommendations(status);
CREATE INDEX IF NOT EXISTS idx_decision_log_type ON decision_log(event_type);
CREATE INDEX IF NOT EXISTS idx_decision_log_created ON decision_log(created_at);
CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON notifications(user_id, read);
"""


async def init_db() -> None:
    """Initialize the database — create tables, load sqlite-vec, set schema version."""
    # Ensure parent directory exists
    Path(_db_path).parent.mkdir(parents=True, exist_ok=True)

    db = await aiosqlite.connect(_db_path)
    try:
        # Load sqlite-vec extension (for vector similarity)
        try:
            import sqlite_vec  # noqa: F401

            await db.load_extension("sqlite_vec")
            logger.info("sqlite-vec extension loaded")
        except Exception:
            logger.warning("sqlite-vec extension not available — vector features disabled")

        await db.executescript(SCHEMA_SQL)

        # Record schema version
        await db.execute(
            "INSERT OR IGNORE INTO schema_version (version) VALUES (?)",
            (SCHEMA_VERSION,),
        )
        await db.commit()
        logger.info(f"Database initialized at {_db_path} (schema v{SCHEMA_VERSION})")
    finally:
        await db.close()


async def get_db() -> aiosqlite.Connection:
    """Get a fresh database connection for request handling."""
    db = await aiosqlite.connect(_db_path)
    db.row_factory = aiosqlite.Row
    try:
        import sqlite_vec  # noqa: F401

        await db.load_extension("sqlite_vec")
    except Exception:
        pass  # Already logged during init
    return db


async def get_config_value(key: str, default: str | None = None) -> str | None:
    """Read a config value from the database config table."""
    db = await aiosqlite.connect(_db_path)
    try:
        cursor = await db.execute("SELECT value FROM config WHERE key = ?", (key,))
        row = await cursor.fetchone()
        return row[0] if row else default
    finally:
        await db.close()


async def set_config_value(key: str, value: str) -> None:
    """Write a config value to the database config table."""
    db = await aiosqlite.connect(_db_path)
    try:
        await db.execute(
            "INSERT INTO config (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP) "
            "ON CONFLICT(key) DO UPDATE SET value = ?, updated_at = CURRENT_TIMESTAMP",
            (key, value, value),
        )
        await db.commit()
    finally:
        await db.close()
