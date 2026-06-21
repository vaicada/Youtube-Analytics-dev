"""Unit tests for src/analysis/ranking.py."""

from __future__ import annotations

import pytest

from src.analysis.ranking import (
    rank_by_engagement,
    rank_by_views,
    rank_by_virality,
    top_n,
)


@pytest.fixture
def sample_videos() -> list[dict]:
    return [
        {
            "video_id": "v1",
            "title": "A",
            "view_count": 500_000,
            "like_count": 10_000,
            "virality_score": 55.0,
        },
        {
            "video_id": "v2",
            "title": "B",
            "view_count": 2_000_000,
            "like_count": 30_000,
            "virality_score": 72.0,
        },
        {
            "video_id": "v3",
            "title": "C",
            "view_count": 100_000,
            "like_count": 8_000,
            "virality_score": 40.0,
        },
        {
            "video_id": "v4",
            "title": "D",
            "view_count": 10_000_000,
            "like_count": 200_000,
            "virality_score": 90.0,
        },
        {
            "video_id": "v5",
            "title": "E",
            "view_count": 50_000,
            "like_count": 5_000,
            "virality_score": 22.0,
        },
    ]


class TestRankByViews:
    def test_returns_sorted_by_views_descending(self, sample_videos: list) -> None:
        result = rank_by_views(sample_videos)
        views = [v["view_count"] for v in result]
        assert views == sorted(views, reverse=True)

    def test_respects_top_n(self, sample_videos: list) -> None:
        result = rank_by_views(sample_videos, top_n=3)
        assert len(result) == 3

    def test_first_result_is_highest_views(self, sample_videos: list) -> None:
        result = rank_by_views(sample_videos)
        assert result[0]["video_id"] == "v4"  # 10M views

    def test_empty_list_returns_empty(self) -> None:
        assert rank_by_views([]) == []

    def test_single_item_returns_that_item(self) -> None:
        video = [{"video_id": "v1", "view_count": 100}]
        assert rank_by_views(video) == video


class TestRankByVirality:
    def test_returns_sorted_by_virality_descending(self, sample_videos: list) -> None:
        result = rank_by_virality(sample_videos)
        scores = [v["virality_score"] for v in result]
        assert scores == sorted(scores, reverse=True)

    def test_first_result_is_highest_virality(self, sample_videos: list) -> None:
        result = rank_by_virality(sample_videos)
        assert result[0]["video_id"] == "v4"  # score 90.0

    def test_empty_list_returns_empty(self) -> None:
        assert rank_by_virality([]) == []

    def test_handles_none_virality_score(self) -> None:
        videos = [
            {"video_id": "v1", "virality_score": None},
            {"video_id": "v2", "virality_score": 50.0},
        ]
        result = rank_by_virality(videos)
        assert result[0]["video_id"] == "v2"


class TestRankByEngagement:
    def test_adds_engagement_rate_field(self, sample_videos: list) -> None:
        result = rank_by_engagement(sample_videos)
        assert all("engagement_rate" in v for v in result)

    def test_highest_engagement_rate_is_first(self, sample_videos: list) -> None:
        """v3: 8000/100000=8%, v5: 5000/50000=10%, v1: 10000/500000=2%"""
        result = rank_by_engagement(sample_videos)
        assert result[0]["video_id"] == "v5"  # 10% engagement

    def test_zero_views_has_zero_rate(self) -> None:
        videos = [{"video_id": "v0", "view_count": 0, "like_count": 100}]
        result = rank_by_engagement(videos)
        assert result[0]["engagement_rate"] == 0.0

    def test_empty_list_returns_empty(self) -> None:
        assert rank_by_engagement([]) == []


class TestTopN:
    def test_returns_top_n_by_field(self, sample_videos: list) -> None:
        result = top_n(sample_videos, field="view_count", n=2)
        assert len(result) == 2
        assert result[0]["video_id"] == "v4"

    def test_ascending_returns_bottom_n(self, sample_videos: list) -> None:
        result = top_n(sample_videos, field="view_count", n=2, ascending=True)
        assert result[0]["view_count"] == 50_000  # lowest views

    def test_raises_for_zero_n(self, sample_videos: list) -> None:
        with pytest.raises(ValueError):
            top_n(sample_videos, field="view_count", n=0)

    def test_raises_for_negative_n(self, sample_videos: list) -> None:
        with pytest.raises(ValueError):
            top_n(sample_videos, field="view_count", n=-1)

    def test_empty_list_returns_empty(self) -> None:
        assert top_n([], field="view_count", n=5) == []

    def test_handles_missing_field_as_zero(self, sample_videos: list) -> None:
        """Videos without the field key should sort as 0."""
        videos = [{"video_id": "vx"}]
        result = top_n(videos, field="nonexistent_field", n=1)
        assert len(result) == 1
