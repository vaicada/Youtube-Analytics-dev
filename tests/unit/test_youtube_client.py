"""Unit tests for src/crawler/youtube_client.py.

All tests use mocked API responses — no real API calls, no quota used.
Tests verify: batch requests, retry logic, rate limiting, quota tracking.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from googleapiclient.errors import HttpError

from src.crawler.youtube_client import APIConfig, YouTubeClient
from src.exceptions import APIQuotaExceededError, APIRateLimitError


@pytest.fixture
def api_config() -> APIConfig:
    return APIConfig(
        api_key="test_api_key_123",
        max_retries=3,
        rate_limit_seconds=0.0,  # no delay in tests
        batch_size=50,
        daily_quota_limit=10_000,
    )


@pytest.fixture
def youtube_client(api_config: APIConfig, mock_youtube_api: MagicMock) -> YouTubeClient:
    """Return a YouTubeClient with mocked underlying service."""
    client = YouTubeClient(config=api_config)
    client._service = mock_youtube_api  # inject mock
    return client


# ─── APIConfig Tests ──────────────────────────────────────────────────────────


class TestAPIConfig:
    def test_default_batch_size_is_50(self) -> None:
        cfg = APIConfig(api_key="key")
        assert cfg.batch_size == 50

    def test_default_max_retries_is_3(self) -> None:
        cfg = APIConfig(api_key="key")
        assert cfg.max_retries == 3

    def test_default_daily_quota_limit(self) -> None:
        cfg = APIConfig(api_key="key")
        assert cfg.daily_quota_limit == 10_000

    def test_config_is_immutable(self) -> None:
        """APIConfig is frozen dataclass — cannot mutate."""
        cfg = APIConfig(api_key="key")
        with pytest.raises((AttributeError, TypeError)):
            cfg.api_key = "new_key"  # type: ignore[misc]


# ─── Batch Request Tests ──────────────────────────────────────────────────────


class TestGetVideosBatch:
    def test_returns_list_of_video_items(self, youtube_client: YouTubeClient) -> None:
        results = youtube_client.get_videos_batch(["test_video_001"])
        assert isinstance(results, list)
        assert len(results) == 1
        assert results[0]["id"] == "test_video_001"

    def test_batches_ids_into_groups_of_50(
        self, youtube_client: YouTubeClient, mock_youtube_api: MagicMock
    ) -> None:
        """51 IDs should result in 2 API calls (50 + 1)."""
        video_ids = [f"vid_{i:03d}" for i in range(51)]
        # Make execute() return empty items to avoid fixture data collision
        mock_youtube_api.videos.return_value.list.return_value.execute.return_value = {
            "items": []
        }
        youtube_client.get_videos_batch(video_ids)
        assert mock_youtube_api.videos.return_value.list.call_count == 2

    def test_ids_joined_as_comma_string_in_batch(
        self, youtube_client: YouTubeClient, mock_youtube_api: MagicMock
    ) -> None:
        """IDs should be batch-joined with commas, not called individually."""
        ids = ["vid_a", "vid_b", "vid_c"]
        mock_youtube_api.videos.return_value.list.return_value.execute.return_value = {
            "items": []
        }
        youtube_client.get_videos_batch(ids)
        call_kwargs = mock_youtube_api.videos.return_value.list.call_args
        assert call_kwargs.kwargs["id"] == "vid_a,vid_b,vid_c"

    def test_returns_empty_list_for_empty_input(
        self, youtube_client: YouTubeClient
    ) -> None:
        results = youtube_client.get_videos_batch([])
        assert results == []

    def test_quota_tracked_per_batch_call(self, youtube_client: YouTubeClient) -> None:
        """Each batch call costs 1 unit — 51 IDs = 2 units."""
        mock_svc = youtube_client._service
        mock_svc.videos.return_value.list.return_value.execute.return_value = {
            "items": []
        }
        ids = [f"v{i}" for i in range(51)]
        youtube_client.get_videos_batch(ids)
        assert youtube_client.units_used == 2


# ─── Search Tests ─────────────────────────────────────────────────────────────


class TestSearch:
    def test_search_returns_video_ids(self, youtube_client: YouTubeClient) -> None:
        ids = youtube_client.search_video_ids(query="vpop", max_results=10)
        assert isinstance(ids, list)
        assert "test_video_001" in ids

    def test_search_costs_100_units(
        self, youtube_client: YouTubeClient, mock_youtube_api: MagicMock
    ) -> None:
        """search.list costs 100 units per call."""
        youtube_client.search_video_ids(query="vpop", max_results=10)
        assert youtube_client.units_used == 100

    def test_quota_exceeded_raises_error(self, youtube_client: YouTubeClient) -> None:
        """Should raise APIQuotaExceededError when daily limit reached."""
        # Simulate quota already at limit
        youtube_client._units_used = 9_950
        youtube_client._config = APIConfig(
            api_key="key",
            daily_quota_limit=9_950,
            rate_limit_seconds=0.0,
        )
        with pytest.raises(APIQuotaExceededError):
            youtube_client.search_video_ids(query="vpop", max_results=10)


# ─── Retry Tests ──────────────────────────────────────────────────────────────


class TestRetryLogic:
    def test_retries_on_429_then_succeeds(
        self, youtube_client: YouTubeClient, mock_youtube_api: MagicMock
    ) -> None:
        """Should retry on 429 and return results on second attempt."""
        # Build a mock HttpError response for 429
        mock_resp = MagicMock()
        mock_resp.status = 429
        http_error = HttpError(resp=mock_resp, content=b"Rate limited")

        # First call raises 429, second succeeds
        mock_youtube_api.videos.return_value.list.return_value.execute.side_effect = [
            http_error,
            {"items": [{"id": "recovered_vid"}]},
        ]
        results = youtube_client.get_videos_batch(["vid_001"])
        assert len(results) == 1
        assert results[0]["id"] == "recovered_vid"

    def test_raises_after_max_retries_exceeded(
        self, youtube_client: YouTubeClient, mock_youtube_api: MagicMock
    ) -> None:
        """Should raise APIRateLimitError after exhausting all retries."""
        mock_resp = MagicMock()
        mock_resp.status = 429
        http_error = HttpError(resp=mock_resp, content=b"Rate limited")

        # All calls fail
        mock_youtube_api.videos.return_value.list.return_value.execute.side_effect = (
            http_error
        )
        with pytest.raises(APIRateLimitError):
            youtube_client.get_videos_batch(["vid_001"])


# ─── Properties Tests ─────────────────────────────────────────────────────────


class TestProperties:
    def test_units_used_starts_at_zero(self, youtube_client: YouTubeClient) -> None:
        assert youtube_client.units_used == 0

    def test_remaining_quota(self, youtube_client: YouTubeClient) -> None:
        assert youtube_client.remaining_quota == 10_000

    def test_remaining_quota_decreases_after_calls(
        self, youtube_client: YouTubeClient, mock_youtube_api: MagicMock
    ) -> None:
        mock_youtube_api.videos.return_value.list.return_value.execute.return_value = {
            "items": []
        }
        youtube_client.get_videos_batch(["vid_001"])  # 1 unit
        assert youtube_client.remaining_quota == 9_999
