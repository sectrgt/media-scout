"""
Application configuration.

All settings can be overridden by environment variables (prefix MEDIASCOUT_*)
or loaded from the SQLite-backed config table via the setup wizard.
Env vars are the initial bootstrap; the setup wizard persists final values to DB.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-based configuration for MediaScout bootstrap."""

    model_config = SettingsConfigDict(
        env_prefix="MEDIASCOUT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Application ──
    app_name: str = "MediaScout"
    version: str = "0.1.0"
    debug: bool = False
    host: str = "0.0.0.0"
    port: int = 3000
    cors_origins: list[str] = ["*"]

    # ── Security ──
    # API key for internal container-to-container calls and initial API access.
    # If empty, API key auth is optional (setup wizard will generate one).
    api_key: str = ""
    jwt_secret: str = ""  # Generated on first run if empty
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 168  # 7 days

    # ── Database ──
    database_path: str = "/data/media_scout.db"

    # ── Media Server (Plex) ──
    media_server: str = "plex"
    plex_url: str = ""
    plex_token: str = ""
    plex_oauth_client_id: str = ""  # For OAuth flow, set via setup wizard

    # ── Overseerr ──
    overseerr_url: str = ""
    overseerr_api_key: str = ""

    # ── Radarr ──
    radarr_url: str = ""
    radarr_api_key: str = ""

    # ── Sonarr ──
    sonarr_url: str = ""
    sonarr_api_key: str = ""

    # ── TMDb ──
    tmdb_api_key: str = ""

    # ── LLM ──
    llm_provider: str = "openai_compatible"  # openai_compatible | anthropic | gemini | none
    llm_endpoint: str = ""  # e.g. http://localhost:11434/v1 for Ollama
    llm_api_key: str = ""  # Required for OpenAI/Anthropic/Gemini; optional for local
    llm_model: str = ""  # e.g. qwen3.5-122b, gpt-4o, claude-sonnet-4-20251022
    llm_enabled: bool = False

    # ── Scheduler ──
    scheduler_enabled: bool = True
    sync_interval_hours: int = 6  # How often to sync Plex watch history
    recommend_interval_hours: int = 12  # How often to generate recommendations

    # ── Scoring Defaults ──
    score_genre_weight: float = 0.30
    score_cast_weight: float = 0.15
    score_director_weight: float = 0.10
    score_rating_weight: float = 0.10
    score_recency_weight: float = 0.10
    score_diversity_weight: float = 0.15
    score_llm_weight: float = 0.10

    # ── Diversity ──
    diversity_max_same_genre: int = 3
    diversity_max_same_director: int = 2
    diversity_max_same_cast: int = 2

    # ── PUID/PGID (for Docker file permissions) ──
    puid: int = 1000
    pgid: int = 1000


# Singleton — imported throughout the app
settings = Settings()
