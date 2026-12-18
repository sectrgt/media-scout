"""
Pydantic schemas for API requests and responses.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ── Config / Setup Wizard ──

class SetupStepResult(BaseModel):
    """Result of testing a connection during setup wizard."""
    step: str
    success: bool
    message: str
    details: dict[str, Any] | None = None


class PlexConfig(BaseModel):
    url: str = ""
    token: str = ""
    media_server: str = "plex"


class OverseerrConfig(BaseModel):
    url: str = ""
    api_key: str = ""


class RadarrConfig(BaseModel):
    url: str = ""
    api_key: str = ""


class SonarrConfig(BaseModel):
    url: str = ""
    api_key: str = ""


class TMDbConfig(BaseModel):
    api_key: str = ""


class LLMConfig(BaseModel):
    provider: str = "openai_compatible"  # openai_compatible | anthropic | gemini | none
    endpoint: str = ""
    api_key: str = ""
    model: str = ""
    enabled: bool = False


class ScoringConfig(BaseModel):
    genre_weight: float = 0.30
    cast_weight: float = 0.15
    director_weight: float = 0.10
    rating_weight: float = 0.10
    recency_weight: float = 0.10
    diversity_weight: float = 0.15
    llm_weight: float = 0.10


class DiversityConfig(BaseModel):
    max_same_genre: int = 3
    max_same_director: int = 2
    max_same_cast: int = 2


class SchedulerConfig(BaseModel):
    enabled: bool = True
    sync_interval_hours: int = 6
    recommend_interval_hours: int = 12


class FullConfig(BaseModel):
    """Full application configuration — used by setup wizard and settings page."""
    plex: PlexConfig
    overseerr: OverseerrConfig
    radarr: RadarrConfig
    sonarr: SonarrConfig
    tmdb: TMDbConfig
    llm: LLMConfig
    scoring: ScoringConfig
    diversity: DiversityConfig
    scheduler: SchedulerConfig


# ── User ──

class UserBase(BaseModel):
    plex_username: str
    display_name: str | None = None
    avatar_url: str | None = None
    is_admin: bool = False


class UserResponse(UserBase):
    id: int
    plex_user_id: int | None = None
    has_taste_profile: bool = False
    created_at: datetime
    updated_at: datetime


class TasteManifest(BaseModel):
    """User taste profile — inspectable and editable."""
    genres: dict[str, float] = Field(default_factory=dict, description="Genre → affinity score (0-1)")
    directors: dict[str, float] = Field(default_factory=dict, description="Director → affinity score")
    actors: dict[str, float] = Field(default_factory=dict, description="Actor → affinity score")
    decades: dict[str, float] = Field(default_factory=dict, description="Decade → affinity score")
    avg_rating: float = 0.0
    avg_completion_pct: float = 0.0
    total_watched: int = 0
    mood: str = ""  # Detected mood based on recent watching
    last_rebuild: str | None = None
    operator_notes: str = ""


# ── Recommendation ──

class ScoreBreakdown(BaseModel):
    """Detailed score components for a recommendation."""
    genre_match: float = 0.0
    cast_overlap: float = 0.0
    director_overlap: float = 0.0
    tmdb_rating: float = 0.0
    recency: float = 0.0
    diversity_bonus: float = 0.0
    llm_score: float = 0.0
    total: float = 0.0


class RecommendationResponse(BaseModel):
    id: int
    user_id: int
    tmdb_id: int
    media_type: str
    title: str
    poster_path: str | None = None
    overview: str | None = None
    release_date: str | None = None
    tmdb_rating: float | None = None
    total_score: float
    score_breakdown: dict[str, Any]
    llm_reason: str | None = None
    influenced_by: list[dict[str, Any]] | None = None
    status: str
    created_at: datetime
    updated_at: datetime


class RecommendationFeedback(BaseModel):
    """User feedback on a recommendation."""
    feedback: str  # like | dislike | notinterested


# ── Watch History ──

class WatchHistoryItem(BaseModel):
    user_id: int
    plex_rating_key: str
    title: str
    media_type: str
    tmdb_id: int | None = None
    watched_at: datetime
    watch_duration_ms: int | None = None
    completion_pct: float | None = None


# ── Decision Log ──

class DecisionLogEntry(BaseModel):
    id: int
    event_type: str
    user_id: int | None = None
    tmdb_id: int | None = None
    title: str | None = None
    details: dict[str, Any] | None = None
    created_at: datetime


# ── Notifications ──

class NotificationResponse(BaseModel):
    id: int
    user_id: int | None = None
    type: str
    title: str
    body: str | None = None
    read: bool = False
    created_at: datetime


class NotificationChannelCreate(BaseModel):
    """Create a notification channel (extensible framework)."""
    channel_type: str  # in_app | telegram | discord | signal | webhook
    name: str
    config: dict[str, Any]
    enabled: bool = False


# ── Watch Queue ──

class WatchQueueItem(BaseModel):
    tmdb_id: int
    media_type: str
    title: str


# ── Hard Blocks ──

class HardBlockCreate(BaseModel):
    tmdb_id: int
    media_type: str
    title: str
    reason: str | None = None
    user_id: int | None = None  # None = global


# ── Generic ──

class StatusResponse(BaseModel):
    status: str
    message: str | None = None


class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    limit: int
    offset: int
