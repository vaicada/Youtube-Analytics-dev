"""Unit tests for src/analysis/virality.py.

Virality score: log-normalized 0–100 based on views, likes, comments, age.
All tests are parametrized for edge cases — must be deterministic.
"""

from __future__ import annotations

import pytest

from src.analysis.virality import ViralityScorer, compute_virality_score


class TestComputeViralityScore:
    def test_returns_float_between_0_and_100(self) -> None:
        score = compute_virality_score(
            view_count=1_000_000, like_count=50_000, comment_count=5_000, days_old=30
        )
        assert 0.0 <= score <= 100.0

    def test_higher_views_gives_higher_score(self) -> None:
        low = compute_virality_score(1_000, 50, 5, days_old=30)
        high = compute_virality_score(10_000_000, 500_000, 50_000, days_old=30)
        assert high > low

    def test_older_video_scores_lower_than_newer(self) -> None:
        """Same metrics but older video should have lower virality."""
        new = compute_virality_score(1_000_000, 50_000, 5_000, days_old=1)
        old = compute_virality_score(1_000_000, 50_000, 5_000, days_old=365)
        assert new > old

    def test_zero_views_returns_zero(self) -> None:
        score = compute_virality_score(0, 0, 0, days_old=30)
        assert score == 0.0

    def test_negative_days_old_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="days_old"):
            compute_virality_score(1_000, 50, 5, days_old=-1)

    def test_score_is_capped_at_100(self) -> None:
        """Astronomically viral video should not exceed 100."""
        score = compute_virality_score(
            view_count=10_000_000_000,
            like_count=999_999_999,
            comment_count=99_999_999,
            days_old=1,
        )
        assert score <= 100.0

    @pytest.mark.parametrize(
        "views,likes,comments,days,expected_range",
        [
            (0, 0, 0, 30, (0.0, 0.0)),
            (100, 5, 1, 7, (0.0, 30.0)),  # very small, recent
            (1_000_000, 50_000, 5_000, 30, (40.0, 90.0)),  # typical popular
            (50_000_000, 2_000_000, 200_000, 3, (75.0, 100.0)),  # viral
        ],
    )
    def test_score_ranges_for_typical_cases(
        self,
        views: int,
        likes: int,
        comments: int,
        days: int,
        expected_range: tuple[float, float],
    ) -> None:
        score = compute_virality_score(views, likes, comments, days_old=days)
        lo, hi = expected_range
        assert (
            lo <= score <= hi
        ), f"Score {score:.2f} not in [{lo}, {hi}] for views={views}"

    def test_score_is_deterministic(self) -> None:
        """Same input always returns exact same score."""
        s1 = compute_virality_score(500_000, 25_000, 2_500, days_old=14)
        s2 = compute_virality_score(500_000, 25_000, 2_500, days_old=14)
        assert s1 == s2


class TestViralityScorer:
    def test_scorer_creates_with_default_weights(self) -> None:
        scorer = ViralityScorer()
        assert scorer.view_weight > 0
        assert scorer.engagement_weight > 0

    def test_scorer_score_matches_standalone_function(self) -> None:
        scorer = ViralityScorer()
        standalone = compute_virality_score(1_000_000, 50_000, 5_000, days_old=30)
        via_scorer = scorer.score(1_000_000, 50_000, 5_000, days_old=30)
        assert abs(standalone - via_scorer) < 0.001

    def test_scorer_batch_scores_list_of_videos(self) -> None:
        scorer = ViralityScorer()
        videos = [
            {
                "view_count": 1_000_000,
                "like_count": 50_000,
                "comment_count": 5_000,
                "days_old": 30,
            },
            {
                "view_count": 500_000,
                "like_count": 20_000,
                "comment_count": 2_000,
                "days_old": 60,
            },
        ]
        scores = scorer.score_batch(videos)
        assert len(scores) == 2
        assert all(0.0 <= s <= 100.0 for s in scores)
        assert scores[0] > scores[1]  # more views + fresher = higher

    def test_scorer_score_batch_empty_returns_empty(self) -> None:
        scorer = ViralityScorer()
        assert scorer.score_batch([]) == []
