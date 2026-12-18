"""
Scoring engine package — deterministic-first recommendation pipeline.

Contains:
- ProfileBuilder: Builds user taste manifests from watch history
- CandidateDiscovery: Discovers candidates from TMDb (similar, genre, trending, LLM)
- ScoringEngine: Deterministic scoring with configurable weights
- OutcomeTracker: Tracks recommendation outcomes and feeds back into scoring
- RecommendationPipeline: Orchestrates the full pipeline
"""

from app.scoring.profile_builder import ProfileBuilder
from app.scoring.candidate_discovery import CandidateDiscovery
from app.scoring.scoring_engine import ScoringEngine
from app.scoring.outcome_tracker import OutcomeTracker
from app.scoring.pipeline import RecommendationPipeline

__all__ = [
    "ProfileBuilder",
    "CandidateDiscovery",
    "ScoringEngine",
    "OutcomeTracker",
    "RecommendationPipeline",
]
