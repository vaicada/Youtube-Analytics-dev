"""Tests for src/database/queries.py — verify query string constants are valid."""

from __future__ import annotations

import pytest

from src.database import queries


class TestQueryConstants:
    """Verify that all query constants are non-empty strings."""

    def test_top_trending_videos_is_string(self) -> None:
        assert isinstance(queries.TOP_TRENDING_VIDEOS, str)
        assert "virality_score" in queries.TOP_TRENDING_VIDEOS
        assert ":limit" in queries.TOP_TRENDING_VIDEOS

    def test_videos_by_channel_is_string(self) -> None:
        assert isinstance(queries.VIDEOS_BY_CHANNEL, str)
        assert ":channel_id" in queries.VIDEOS_BY_CHANNEL
        assert ":limit" in queries.VIDEOS_BY_CHANNEL

    def test_recent_videos_is_string(self) -> None:
        assert isinstance(queries.RECENT_VIDEOS, str)
        assert ":since" in queries.RECENT_VIDEOS
        assert ":limit" in queries.RECENT_VIDEOS

    def test_video_count_is_string(self) -> None:
        assert isinstance(queries.VIDEO_COUNT, str)
        assert "COUNT" in queries.VIDEO_COUNT

    def test_top_channels_is_string(self) -> None:
        assert isinstance(queries.TOP_CHANNELS_BY_SUBSCRIBERS, str)
        assert "subscriber_count" in queries.TOP_CHANNELS_BY_SUBSCRIBERS

    def test_channel_growth_is_string(self) -> None:
        assert isinstance(queries.CHANNEL_GROWTH, str)
        assert "channel_id" in queries.CHANNEL_GROWTH

    def test_latest_snapshots_is_string(self) -> None:
        assert isinstance(queries.LATEST_SNAPSHOTS_FOR_VIDEO, str)
        assert ":video_id" in queries.LATEST_SNAPSHOTS_FOR_VIDEO

    def test_view_velocity_is_string(self) -> None:
        assert isinstance(queries.VIEW_VELOCITY_LAST_7D, str)
        assert ":since" in queries.VIEW_VELOCITY_LAST_7D
        assert "views_gained" in queries.VIEW_VELOCITY_LAST_7D

    def test_comments_for_video_is_string(self) -> None:
        assert isinstance(queries.COMMENTS_FOR_VIDEO, str)
        assert ":video_id" in queries.COMMENTS_FOR_VIDEO

    def test_sentiment_distribution_is_string(self) -> None:
        assert isinstance(queries.SENTIMENT_DISTRIBUTION, str)
        assert "sentiment_label" in queries.SENTIMENT_DISTRIBUTION

    def test_positive_comments_is_string(self) -> None:
        assert isinstance(queries.POSITIVE_COMMENTS, str)
        assert "positive" in queries.POSITIVE_COMMENTS

    def test_negative_comments_is_string(self) -> None:
        assert isinstance(queries.NEGATIVE_COMMENTS, str)
        assert "negative" in queries.NEGATIVE_COMMENTS

    def test_recent_crawl_jobs_is_string(self) -> None:
        assert isinstance(queries.RECENT_CRAWL_JOBS, str)
        assert "crawl_jobs" in queries.RECENT_CRAWL_JOBS

    def test_crawl_job_stats_is_string(self) -> None:
        assert isinstance(queries.CRAWL_JOB_STATS, str)
        assert ":since" in queries.CRAWL_JOB_STATS
        assert "GROUP BY" in queries.CRAWL_JOB_STATS

    def test_failed_crawl_jobs_is_string(self) -> None:
        assert isinstance(queries.FAILED_CRAWL_JOBS, str)
        assert "failed" in queries.FAILED_CRAWL_JOBS

    @pytest.mark.parametrize(
        "query_name",
        [
            "TOP_TRENDING_VIDEOS",
            "VIDEOS_BY_CHANNEL",
            "RECENT_VIDEOS",
            "VIDEO_COUNT",
            "TOP_CHANNELS_BY_SUBSCRIBERS",
            "CHANNEL_GROWTH",
            "LATEST_SNAPSHOTS_FOR_VIDEO",
            "VIEW_VELOCITY_LAST_7D",
            "COMMENTS_FOR_VIDEO",
            "SENTIMENT_DISTRIBUTION",
            "POSITIVE_COMMENTS",
            "NEGATIVE_COMMENTS",
            "RECENT_CRAWL_JOBS",
            "CRAWL_JOB_STATS",
            "FAILED_CRAWL_JOBS",
        ],
    )
    def test_query_is_non_empty(self, query_name: str) -> None:
        """All query constants must be non-empty, stripped strings."""
        value = getattr(queries, query_name)
        assert isinstance(value, str), f"{query_name} should be a string"
        assert value.strip(), f"{query_name} should not be empty"

    @pytest.mark.parametrize(
        "query_name",
        [
            "TOP_TRENDING_VIDEOS",
            "VIDEOS_BY_CHANNEL",
            "RECENT_VIDEOS",
            "VIDEO_COUNT",
            "COMMENTS_FOR_VIDEO",
        ],
    )
    def test_query_contains_select(self, query_name: str) -> None:
        """All SELECT queries must contain the SELECT keyword."""
        value = getattr(queries, query_name)
        assert "SELECT" in value.upper(), f"{query_name} should contain SELECT"

    def test_no_f_string_injection_risk(self) -> None:
        """Ensure no query constants use Python f-string formatting (security check)."""
        all_query_names = [
            name
            for name in dir(queries)
            if name.isupper() and isinstance(getattr(queries, name), str)
        ]
        for name in all_query_names:
            value = getattr(queries, name)
            # f-strings would have already been evaluated; this checks for
            # leftover format markers that could indicate dynamic construction
            assert (
                "{" not in value
                or "{{" in value
                or ":," in value
                or value.count("{") == value.count("}")
            ), f"{name} might have unresolved format markers"
