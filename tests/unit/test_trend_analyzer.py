"""Unit tests for trend_analyzer module.

Tests are fully isolated — no DB access, all pure-function logic.
"""

from __future__ import annotations

import pytest

from src.analysis.trend_analyzer import (
    TrendAnalyzer,
    best_posting_hours,
    compute_view_velocity,
    detect_emerging_artists,
    top_trending,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def sample_snapshots() -> list[dict]:
    """Two snapshots for the same video (before / after)."""
    return [
        {
            "video_id": "vid_001",
            "view_count": 10_000,
            "snapshot_at": "2024-01-01T00:00:00+00:00",
        },
        {
            "video_id": "vid_001",
            "view_count": 80_000,
            "snapshot_at": "2024-01-08T00:00:00+00:00",
        },
    ]


@pytest.fixture()
def sample_videos() -> list[dict]:
    return [
        {
            "video_id": "vid_001",
            "title": "Bài hát A",
            "channel_id": "ch_001",
            "view_count": 1_000_000,
            "like_count": 50_000,
            "comment_count": 5_000,
            "published_at": "2024-01-01T00:00:00+00:00",
            "virality_score": 72.5,
        },
        {
            "video_id": "vid_002",
            "title": "Bài hát B",
            "channel_id": "ch_002",
            "view_count": 500_000,
            "like_count": 20_000,
            "comment_count": 2_000,
            "published_at": "2024-01-03T00:00:00+00:00",
            "virality_score": 55.0,
        },
        {
            "video_id": "vid_003",
            "title": "Bài hát C",
            "channel_id": "ch_001",
            "view_count": 200_000,
            "like_count": 15_000,
            "comment_count": 1_500,
            "published_at": "2024-01-05T00:00:00+00:00",
            "virality_score": 45.0,
        },
    ]


@pytest.fixture()
def channel_snapshots() -> list[dict]:
    """Subscriber snapshots for two channels."""
    return [
        # ch_001 grew a lot (emerging)
        {
            "channel_id": "ch_001",
            "subscriber_count": 100_000,
            "snapshot_at": "2024-01-01T00:00:00+00:00",
        },
        {
            "channel_id": "ch_001",
            "subscriber_count": 200_000,
            "snapshot_at": "2024-01-08T00:00:00+00:00",
        },
        # ch_002 barely grew
        {
            "channel_id": "ch_002",
            "subscriber_count": 500_000,
            "snapshot_at": "2024-01-01T00:00:00+00:00",
        },
        {
            "channel_id": "ch_002",
            "subscriber_count": 505_000,
            "snapshot_at": "2024-01-08T00:00:00+00:00",
        },
    ]


# ---------------------------------------------------------------------------
# compute_view_velocity
# ---------------------------------------------------------------------------


class TestComputeViewVelocity:
    def test_returns_correct_velocity(self, sample_snapshots: list[dict]) -> None:
        velocity = compute_view_velocity(sample_snapshots, video_id="vid_001")
        # (80_000 - 10_000) / 7 days ≈ 10_000 views/day
        assert abs(velocity - 10_000.0) < 1.0

    def test_returns_zero_for_empty_list(self) -> None:
        assert compute_view_velocity([], video_id="vid_001") == 0.0

    def test_returns_zero_for_single_snapshot(self) -> None:
        snaps = [
            {
                "video_id": "vid_001",
                "view_count": 5000,
                "snapshot_at": "2024-01-01T00:00:00+00:00",
            }
        ]
        assert compute_view_velocity(snaps, video_id="vid_001") == 0.0

    def test_returns_zero_for_unknown_video_id(
        self, sample_snapshots: list[dict]
    ) -> None:
        assert compute_view_velocity(sample_snapshots, video_id="UNKNOWN") == 0.0

    def test_handles_decreasing_views(self) -> None:
        snaps = [
            {
                "video_id": "v1",
                "view_count": 10_000,
                "snapshot_at": "2024-01-01T00:00:00+00:00",
            },
            {
                "video_id": "v1",
                "view_count": 9_000,
                "snapshot_at": "2024-01-02T00:00:00+00:00",
            },
        ]
        # Decreasing shouldn't happen in reality but velocity can be negative
        velocity = compute_view_velocity(snaps, video_id="v1")
        assert velocity < 0


# ---------------------------------------------------------------------------
# top_trending
# ---------------------------------------------------------------------------


class TestTopTrending:
    def test_returns_top_n_by_virality(self, sample_videos: list[dict]) -> None:
        result = top_trending(sample_videos, top_n=2)
        assert len(result) == 2
        assert result[0]["video_id"] == "vid_001"  # highest virality

    def test_returns_all_when_fewer_than_top_n(self, sample_videos: list[dict]) -> None:
        result = top_trending(sample_videos, top_n=10)
        assert len(result) == 3

    def test_empty_input_returns_empty(self) -> None:
        assert top_trending([], top_n=5) == []

    def test_result_is_sorted_descending_by_virality(
        self, sample_videos: list[dict]
    ) -> None:
        result = top_trending(sample_videos, top_n=3)
        scores = [v["virality_score"] for v in result]
        assert scores == sorted(scores, reverse=True)

    def test_default_top_n_is_ten(self) -> None:
        videos = [{"video_id": f"v{i}", "virality_score": float(i)} for i in range(20)]
        result = top_trending(videos)
        assert len(result) == 10


# ---------------------------------------------------------------------------
# detect_emerging_artists
# ---------------------------------------------------------------------------


class TestDetectEmergingArtists:
    def test_returns_artists_sorted_by_growth(
        self, channel_snapshots: list[dict]
    ) -> None:
        result = detect_emerging_artists(channel_snapshots, top_n=2)
        assert len(result) == 2
        # ch_001 grew 100% while ch_002 grew ~1%
        assert result[0]["channel_id"] == "ch_001"

    def test_empty_snapshots_returns_empty(self) -> None:
        assert detect_emerging_artists([], top_n=5) == []

    def test_growth_rate_is_present_in_result(
        self, channel_snapshots: list[dict]
    ) -> None:
        result = detect_emerging_artists(channel_snapshots)
        for item in result:
            assert "growth_rate_pct" in item

    def test_channel_with_one_snapshot_excluded(self) -> None:
        snaps = [
            {
                "channel_id": "ch_x",
                "subscriber_count": 1000,
                "snapshot_at": "2024-01-01T00:00:00+00:00",
            }
        ]
        result = detect_emerging_artists(snaps)
        assert result == []


# ---------------------------------------------------------------------------
# best_posting_hours
# ---------------------------------------------------------------------------


class TestBestPostingHours:
    def test_returns_sorted_hours(self) -> None:
        videos = [
            {"published_at": "2024-01-01T20:00:00+00:00", "view_count": 500_000},
            {"published_at": "2024-01-02T20:00:00+00:00", "view_count": 600_000},
            {"published_at": "2024-01-03T08:00:00+00:00", "view_count": 100_000},
        ]
        result = best_posting_hours(videos, top_n=2)
        assert len(result) == 2
        # Hour 20 (8 PM) has highest avg views
        assert result[0]["hour"] == 20

    def test_empty_input_returns_empty(self) -> None:
        assert best_posting_hours([], top_n=5) == []

    def test_result_contains_avg_views(self) -> None:
        videos = [{"published_at": "2024-01-01T14:00:00+00:00", "view_count": 1000}]
        result = best_posting_hours(videos)
        assert "avg_view_count" in result[0]
        assert result[0]["hour"] == 14

    def test_top_n_respected(self) -> None:
        videos = [
            {"published_at": f"2024-01-01T{h:02d}:00:00+00:00", "view_count": h * 1000}
            for h in range(24)
        ]
        result = best_posting_hours(videos, top_n=3)
        assert len(result) == 3


# ---------------------------------------------------------------------------
# TrendAnalyzer class
# ---------------------------------------------------------------------------


class TestTrendAnalyzer:
    def test_summary_returns_dict(self, sample_videos: list[dict]) -> None:
        analyzer = TrendAnalyzer()
        summary = analyzer.summary(sample_videos)
        assert isinstance(summary, dict)

    def test_summary_contains_expected_keys(self, sample_videos: list[dict]) -> None:
        analyzer = TrendAnalyzer()
        summary = analyzer.summary(sample_videos)
        assert "top_trending" in summary
        assert "total_videos" in summary
        assert "avg_virality_score" in summary

    def test_total_videos_count_correct(self, sample_videos: list[dict]) -> None:
        analyzer = TrendAnalyzer()
        summary = analyzer.summary(sample_videos)
        assert summary["total_videos"] == 3

    def test_empty_videos_returns_zero_count(self) -> None:
        analyzer = TrendAnalyzer()
        summary = analyzer.summary([])
        assert summary["total_videos"] == 0
        assert summary["avg_virality_score"] == 0.0

    def test_avg_virality_computed_correctly(self, sample_videos: list[dict]) -> None:
        analyzer = TrendAnalyzer()
        summary = analyzer.summary(sample_videos)
        expected_avg = (72.5 + 55.0 + 45.0) / 3
        assert abs(summary["avg_virality_score"] - expected_avg) < 0.01
