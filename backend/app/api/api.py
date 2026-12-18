"""
Main API router — aggregates all sub-routers under /api.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routers import config, health, history, notifications, recommendations, setup, users, watch_queue

api_router = APIRouter()

api_router.include_router(health.router, prefix="/health", tags=["health"])
api_router.include_router(setup.router, prefix="/setup", tags=["setup"])
api_router.include_router(config.router, prefix="/config", tags=["config"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(history.router, prefix="/history", tags=["history"])
api_router.include_router(recommendations.router, prefix="/recommendations", tags=["recommendations"])
api_router.include_router(watch_queue.router, prefix="/queue", tags=["watch-queue"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["notifications"])
