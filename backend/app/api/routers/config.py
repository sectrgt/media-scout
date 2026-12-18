"""
Configuration router — read and update app settings (post-setup).
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends

from app.core.security import get_current_user
from app.models.schemas import ScoringConfig, DiversityConfig, SchedulerConfig, StatusResponse

router = APIRouter()


@router.get("/scoring", response_model=ScoringConfig, summary="Get scoring weights")
async def get_scoring_config():
    """Retrieve current scoring weight configuration."""
    from app.core.database import get_config_value

    return ScoringConfig(
        genre_weight=float(await get_config_value("score_genre_weight", "0.30")),
        cast_weight=float(await get_config_value("score_cast_weight", "0.15")),
        director_weight=float(await get_config_value("score_director_weight", "0.10")),
        rating_weight=float(await get_config_value("score_rating_weight", "0.10")),
        recency_weight=float(await get_config_value("score_recency_weight", "0.10")),
        diversity_weight=float(await get_config_value("score_diversity_weight", "0.15")),
        llm_weight=float(await get_config_value("score_llm_weight", "0.10")),
    )


@router.post("/scoring", response_model=StatusResponse, summary="Update scoring weights")
async def update_scoring_config(config: ScoringConfig, user: dict = Depends(get_current_user)):
    """Update scoring weight configuration."""
    from app.core.database import set_config_value

    await set_config_value("score_genre_weight", str(config.genre_weight))
    await set_config_value("score_cast_weight", str(config.cast_weight))
    await set_config_value("score_director_weight", str(config.director_weight))
    await set_config_value("score_rating_weight", str(config.rating_weight))
    await set_config_value("score_recency_weight", str(config.recency_weight))
    await set_config_value("score_diversity_weight", str(config.diversity_weight))
    await set_config_value("score_llm_weight", str(config.llm_weight))
    return StatusResponse(status="ok", message="Scoring weights updated")


@router.get("/diversity", response_model=DiversityConfig, summary="Get diversity settings")
async def get_diversity_config():
    from app.core.database import get_config_value

    return DiversityConfig(
        max_same_genre=int(await get_config_value("diversity_max_same_genre", "3")),
        max_same_director=int(await get_config_value("diversity_max_same_director", "2")),
        max_same_cast=int(await get_config_value("diversity_max_same_cast", "2")),
    )


@router.post("/diversity", response_model=StatusResponse, summary="Update diversity settings")
async def update_diversity_config(config: DiversityConfig, user: dict = Depends(get_current_user)):
    from app.core.database import set_config_value

    await set_config_value("diversity_max_same_genre", str(config.max_same_genre))
    await set_config_value("diversity_max_same_director", str(config.max_same_director))
    await set_config_value("diversity_max_same_cast", str(config.max_same_cast))
    return StatusResponse(status="ok", message="Diversity settings updated")


@router.get("/scheduler", response_model=SchedulerConfig, summary="Get scheduler settings")
async def get_scheduler_config():
    from app.core.database import get_config_value

    return SchedulerConfig(
        enabled=(await get_config_value("scheduler_enabled", "true")) == "true",
        sync_interval_hours=int(await get_config_value("sync_interval_hours", "6")),
        recommend_interval_hours=int(await get_config_value("recommend_interval_hours", "12")),
    )


@router.post("/scheduler", response_model=StatusResponse, summary="Update scheduler settings")
async def update_scheduler_config(config: SchedulerConfig, user: dict = Depends(get_current_user)):
    from app.core.database import set_config_value

    await set_config_value("scheduler_enabled", "true" if config.enabled else "false")
    await set_config_value("sync_interval_hours", str(config.sync_interval_hours))
    await set_config_value("recommend_interval_hours", str(config.recommend_interval_hours))
    return StatusResponse(status="ok", message="Scheduler settings updated")
