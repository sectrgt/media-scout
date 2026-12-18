"""
Tests for the scoring engine — deterministic scoring logic.
"""

import pytest
from app.scoring.scoring_engine import ScoringEngine


@pytest.fixture
def engine():
    return ScoringEngine(
        genre_weight=0.30,
        cast_weight=0.15,
        director_weight=0.10,
        rating_weight=0.10,
        recency_weight=0.10,
        diversity_weight=0.15,
        llm_weight=0.10,
    )


@pytest.fixture
def taste_manifest():
    """Sample taste manifest for testing."""
    return {
        "genres": {"Action": 1.0, "Sci-Fi": 0.8, "Drama": 0.5, "Comedy": 0.3},
        "directors": {"Christopher Nolan": 1.0, "Denis Villeneuve": 0.8},
        "actors": {"Leonardo DiCaprio": 1.0, "Ryan Gosling": 0.7, "Tom Hardy": 0.6},
        "decades": {"2010s": 1.0, "2020s": 0.9, "2000s": 0.5},
        "avg_rating": 7.5,
        "avg_completion_pct": 85.0,
        "total_watched": 100,
        "mood": "dark thriller streak",
        "operator_notes": "",
    }


@pytest.fixture
def candidate():
    """Sample candidate for testing."""
    return {
        "tmdb_id": 12345,
        "media_type": "movie",
        "title": "Test Movie",
        "overview": "A test movie for unit testing.",
        "poster_path": "/test.jpg",
        "release_date": "2023-06-15",
        "tmdb_rating": 8.2,
        "popularity": 100.0,
        "genres": ["Action", "Sci-Fi"],
        "cast": ["Leonardo DiCaprio", "Tom Hardy"],
        "crew": [{"name": "Christopher Nolan", "job": "Director"}],
    }


class TestGenreMatch:
    def test_perfect_genre_match(self, engine, taste_manifest, candidate):
        """Candidate with all top genres should score high on genre match."""
        result = engine.score_candidate(candidate, taste_manifest)
        assert result["score_breakdown"]["genre_match"] > 0.7

    def test_no_genre_overlap(self, engine, taste_manifest):
        """Candidate with no matching genres should score low on genre match."""
        candidate_no_match = {
            "tmdb_id": 1,
            "title": "Romance Movie",
            "genres": ["Romance", "Musical"],
            "cast": [],
            "crew": [],
            "release_date": "2020-01-01",
            "tmdb_rating": 7.0,
        }
        result = engine.score_candidate(candidate_no_match, taste_manifest)
        assert result["score_breakdown"]["genre_match"] < 0.2

    def test_partial_genre_match(self, engine, taste_manifest):
        """Candidate with one matching genre should score moderately."""
        candidate_partial = {
            "tmdb_id": 2,
            "title": "Action Romance",
            "genres": ["Action", "Romance"],
            "cast": [],
            "crew": [],
            "release_date": "2021-01-01",
            "tmdb_rating": 7.0,
        }
        result = engine.score_candidate(candidate_partial, taste_manifest)
        genre_score = result["score_breakdown"]["genre_match"]
        assert 0.3 < genre_score < 0.8


class TestCastOverlap:
    def test_cast_overlap_high(self, engine, taste_manifest, candidate):
        """Candidate with favorite actors should score high on cast overlap."""
        result = engine.score_candidate(candidate, taste_manifest)
        assert result["score_breakdown"]["cast_overlap"] > 0.5

    def test_no_cast_overlap(self, engine, taste_manifest):
        """Candidate with no favorite actors should score low on cast overlap."""
        candidate_no_cast = {
            "tmdb_id": 3,
            "title": "Unknown Cast Movie",
            "genres": ["Action"],
            "cast": ["Unknown Actor 1", "Unknown Actor 2"],
            "crew": [],
            "release_date": "2020-01-01",
            "tmdb_rating": 7.0,
        }
        result = engine.score_candidate(candidate_no_cast, taste_manifest)
        assert result["score_breakdown"]["cast_overlap"] == 0.0


class TestRatingScore:
    def test_high_rating(self, engine, candidate, taste_manifest):
        """High TMDb rating should boost score."""
        result = engine.score_candidate(candidate, taste_manifest)
        assert result["score_breakdown"]["tmdb_rating"] > 0.8

    def test_low_rating(self, engine, taste_manifest):
        """Low TMDb rating should penalize score."""
        candidate_low = {
            "tmdb_id": 4,
            "title": "Bad Movie",
            "genres": ["Action"],
            "cast": [],
            "crew": [],
            "release_date": "2020-01-01",
            "tmdb_rating": 3.0,
        }
        result = engine.score_candidate(candidate_low, taste_manifest)
        assert result["score_breakdown"]["tmdb_rating"] < 0.3


class TestRecencyScore:
    def test_recent_release(self, engine, candidate, taste_manifest):
        """Recent release should score high on recency."""
        result = engine.score_candidate(candidate, taste_manifest)
        assert result["score_breakdown"]["recency"] > 0.5

    def test_old_release(self, engine, taste_manifest):
        """Old release should score lower on recency."""
        candidate_old = {
            "tmdb_id": 5,
            "title": "Old Movie",
            "genres": ["Action"],
            "cast": [],
            "crew": [],
            "release_date": "1985-01-01",
            "tmdb_rating": 8.0,
        }
        result = engine.score_candidate(candidate_old, taste_manifest)
        assert result["score_breakdown"]["recency"] < 0.2


class TestTotalScore:
    def test_total_score_in_range(self, engine, taste_manifest, candidate):
        """Total score should be between 0 and 1."""
        result = engine.score_candidate(candidate, taste_manifest)
        assert 0.0 <= result["total_score"] <= 1.0

    def test_good_candidate_scores_higher(self, engine, taste_manifest):
        """A well-matched candidate should score higher than a poorly-matched one."""
        good_candidate = {
            "tmdb_id": 100,
            "title": "Perfect Match",
            "genres": ["Action", "Sci-Fi"],
            "cast": ["Leonardo DiCaprio", "Ryan Gosling"],
            "crew": [{"name": "Christopher Nolan", "job": "Director"}],
            "release_date": "2023-06-15",
            "tmdb_rating": 8.5,
        }
        bad_candidate = {
            "tmdb_id": 101,
            "title": "Bad Match",
            "genres": ["Romance", "Musical"],
            "cast": ["Unknown Actor"],
            "crew": [{"name": "Unknown Director", "job": "Director"}],
            "release_date": "1990-01-01",
            "tmdb_rating": 4.0,
        }

        good_result = engine.score_candidate(good_candidate, taste_manifest)
        bad_result = engine.score_candidate(bad_candidate, taste_manifest)

        assert good_result["total_score"] > bad_result["total_score"]


class TestDiversityRanking:
    def test_diversity_penalty_applied(self, engine):
        """Candidates from over-represented genres should get diversity penalty."""
        candidates = [
            {"tmdb_id": 1, "title": "Action 1", "genres": ["Action"], "cast": [], "crew": [],
             "release_date": "2023-01-01", "tmdb_rating": 8.0, "total_score": 0.9,
             "score_breakdown": {"total": 0.9}},
            {"tmdb_id": 2, "title": "Action 2", "genres": ["Action"], "cast": [], "crew": [],
             "release_date": "2023-02-01", "tmdb_rating": 8.0, "total_score": 0.85,
             "score_breakdown": {"total": 0.85}},
            {"tmdb_id": 3, "title": "Action 3", "genres": ["Action"], "cast": [], "crew": [],
             "release_date": "2023-03-01", "tmdb_rating": 8.0, "total_score": 0.8,
             "score_breakdown": {"total": 0.8}},
            {"tmdb_id": 4, "title": "Action 4", "genres": ["Action"], "cast": [], "crew": [],
             "release_date": "2023-04-01", "tmdb_rating": 8.0, "total_score": 0.75,
             "score_breakdown": {"total": 0.75}},
        ]

        ranked = engine.rank_with_diversity(candidates)
        # The 4th action movie should have a diversity penalty
        assert ranked[3]["score_breakdown"]["diversity_bonus"] < 0


class TestInfluences:
    def test_influences_returned(self, engine, taste_manifest, candidate):
        """Scored candidates should include influence information."""
        result = engine.score_candidate(candidate, taste_manifest)
        assert "influenced_by" in result
        assert len(result["influenced_by"]) > 0

    def test_influence_contains_genre_matches(self, engine, taste_manifest, candidate):
        """Influences should include genre matches."""
        result = engine.score_candidate(candidate, taste_manifest)
        genre_influences = [i for i in result["influenced_by"] if i["type"] == "genre_match"]
        assert len(genre_influences) > 0
