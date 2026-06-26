"""YouTube Data API v3 wrapper with retry, rate limiting, and batch support.

Key design principles (from data-scraper-agent + api-connector-builder skills):
- ALWAYS batch video IDs (max 50/request) — 1 unit per batch, not per video
- search.list costs 100 units — use sparingly, cache results where possible
- Exponential backoff on 429/503
- Track daily quota consumption to prevent exceeding 10,000 unit limit

Usage:
    from src.crawler.youtube_client import APIConfig, YouTubeClient

    config = APIConfig(api_key=os.environ["YOUTUBE_API_KEY"])
    client = YouTubeClient(config)

    # Batch fetch — 1 unit for up to 50 videos
    videos = client.get_videos_batch(video_ids=["id1", "id2", ..., "id50"])

    # Search — 100 units per call, use sparingly
    ids = client.search_video_ids(query="V-pop 2024", max_results=50)
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Generator
from dataclasses import dataclass
from typing import Any

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from src.exceptions import APIQuotaExceededError, APIRateLimitError

logger = logging.getLogger(__name__)

# YouTube API quota costs
_SEARCH_UNIT_COST = 100
_VIDEOS_LIST_UNIT_COST = 1
_CHANNELS_LIST_UNIT_COST = 1
_COMMENT_THREADS_UNIT_COST = 1


def _chunks(lst: list[Any], size: int) -> Generator[list[Any], None, None]:
    """Yield successive chunks of `size` from `lst`."""
    for i in range(0, len(lst), size):
        yield lst[i : i + size]


@dataclass(frozen=True)
class APIConfig:
    """Immutable configuration for the YouTube API client.

    Args:
        api_key: YouTube Data API v3 key (from .env, never hardcoded).
        max_retries: Number of retry attempts on 429/503 errors.
        rate_limit_seconds: Minimum delay between consecutive API calls.
        batch_size: Max IDs per videos.list request (YouTube max = 50).
        daily_quota_limit: Maximum API units per day (free tier = 10,000).
    """

    api_key: str
    max_retries: int = 3
    rate_limit_seconds: float = 1.0
    batch_size: int = 50
    daily_quota_limit: int = 10_000


class YouTubeClient:
    """YouTube Data API v3 wrapper with retry, rate limiting, and batch support.

    This class is the ONLY entry point for all YouTube API calls in the project.
    It tracks daily quota consumption and raises APIQuotaExceededError before
    the daily limit is hit.

    Args:
        config: Immutable APIConfig instance.
    """

    def __init__(self, config: APIConfig) -> None:
        self._config = config
        self._units_used: int = 0
        self._last_call_time: float = 0.0
        # Service is set here; can be replaced in tests via _service attribute
        self._service = build(
            "youtube", "v3", developerKey=config.api_key, cache_discovery=False
        )
        logger.info(
            "YouTubeClient initialized (quota_limit=%d)", config.daily_quota_limit
        )

    # ─── Properties ────────────────────────────────────────────────────────────

    @property
    def units_used(self) -> int:
        """Total API units consumed since this client was created."""
        return self._units_used

    @property
    def remaining_quota(self) -> int:
        """Estimated remaining daily quota units."""
        return self._config.daily_quota_limit - self._units_used

    # ─── Core API Methods ──────────────────────────────────────────────────────

    def get_videos_batch(self, video_ids: list[str]) -> list[dict[str, Any]]:
        """Fetch metadata for multiple videos in batches of 50.

        Cost: 1 unit per batch (NOT per video — always batch!)

        Args:
            video_ids: List of YouTube video IDs.

        Returns:
            List of raw video item dicts from the API.

        Raises:
            APIQuotaExceededError: When daily quota is exhausted.
            APIRateLimitError: When retries are exhausted after 429 errors.
        """
        if not video_ids:
            return []

        results: list[dict[str, Any]] = []
        for batch in _chunks(video_ids, self._config.batch_size):
            self._check_quota(cost=_VIDEOS_LIST_UNIT_COST)
            batch_str = ",".join(batch)

            def _fetch_videos(b: str = batch_str) -> dict[str, Any]:
                return (  # type: ignore[no-any-return]
                    self._service.videos()
                    .list(
                        part="snippet,statistics,contentDetails", id=b
                    )
                    .execute()
                )

            response = self._execute_with_retry(_fetch_videos)
            results.extend(response.get("items", []))
            self._units_used += _VIDEOS_LIST_UNIT_COST
            logger.debug(
                "get_videos_batch: fetched %d items (units_used=%d)",
                len(response.get("items", [])),
                self._units_used,
            )
        return results

    def search_video_ids(
        self,
        query: str,
        max_results: int = 50,
        page_token: str | None = None,
    ) -> list[str]:
        """Search for video IDs matching a query.

        Cost: 100 units per call — use sparingly!
        Strategy: Call once → get IDs → use get_videos_batch for metadata.

        Args:
            query: Search query string.
            max_results: Max results to return (YouTube API max = 50).
            page_token: Optional pageToken for pagination.

        Returns:
            List of video IDs from search results.

        Raises:
            APIQuotaExceededError: When daily quota is exhausted.
            APIRateLimitError: When retries are exhausted.
        """
        self._check_quota(cost=_SEARCH_UNIT_COST)
        kwargs: dict[str, Any] = {
            "part": "id",
            "q": query,
            "type": "video",
            "videoCategoryId": "10",  # Music category
            "maxResults": min(max_results, 50),
        }
        if page_token:
            kwargs["pageToken"] = page_token

        response = self._execute_with_retry(
            lambda: self._service.search().list(**kwargs).execute()  # type: ignore[no-any-return]
        )
        self._units_used += _SEARCH_UNIT_COST
        video_ids = [
            item["id"]["videoId"]
            for item in response.get("items", [])
            if item.get("id", {}).get("kind") == "youtube#video"
        ]
        logger.info(
            "search_video_ids: query=%r found %d IDs (units_used=%d)",
            query,
            len(video_ids),
            self._units_used,
        )
        return video_ids

    def get_channels_batch(self, channel_ids: list[str]) -> list[dict[str, Any]]:
        """Fetch channel metadata for multiple channels.

        Cost: 1 unit per batch.

        Args:
            channel_ids: List of YouTube channel IDs.

        Returns:
            List of raw channel item dicts from the API.
        """
        if not channel_ids:
            return []

        results: list[dict[str, Any]] = []
        for batch in _chunks(channel_ids, self._config.batch_size):
            self._check_quota(cost=_CHANNELS_LIST_UNIT_COST)
            batch_str = ",".join(batch)

            def _fetch_channels(b: str = batch_str) -> dict[str, Any]:
                return (  # type: ignore[no-any-return]
                    self._service.channels()
                    .list(
                        part="snippet,statistics", id=b
                    )
                    .execute()
                )

            response = self._execute_with_retry(_fetch_channels)
            results.extend(response.get("items", []))
            self._units_used += _CHANNELS_LIST_UNIT_COST
        return results

    def get_comments(
        self,
        video_id: str,
        max_results: int = 100,
    ) -> list[dict[str, Any]]:
        """Fetch top-level comments for a video.

        Cost: 1 unit per page.

        Args:
            video_id: YouTube video ID.
            max_results: Max comments to retrieve.

        Returns:
            List of raw commentThread item dicts.
        """
        self._check_quota(cost=_COMMENT_THREADS_UNIT_COST)
        response = self._execute_with_retry(
            lambda: self._service.commentThreads()
            .list(  # type: ignore[no-any-return]
                part="snippet",
                videoId=video_id,
                maxResults=min(max_results, 100),
                order="relevance",
            )
            .execute()
        )
        self._units_used += _COMMENT_THREADS_UNIT_COST
        return list(response.get("items", []))

    # ─── Internal Helpers ──────────────────────────────────────────────────────

    def _check_quota(self, cost: int) -> None:
        """Raise APIQuotaExceededError if the next call would exceed daily limit."""
        if self._units_used + cost > self._config.daily_quota_limit:
            raise APIQuotaExceededError(
                f"Daily quota exceeded: {self._units_used}/"
                f"{self._config.daily_quota_limit} units used. "
                f"Next call would cost {cost} units."
            )

    def _rate_limit(self) -> None:
        """Enforce minimum gap between API calls."""
        if self._config.rate_limit_seconds <= 0:
            return
        elapsed = time.monotonic() - self._last_call_time
        if elapsed < self._config.rate_limit_seconds:
            time.sleep(self._config.rate_limit_seconds - elapsed)
        self._last_call_time = time.monotonic()

    def _execute_with_retry(self, fn: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        """Execute an API call with exponential backoff retry on 429/503.

        Args:
            fn: Zero-argument callable that returns an API response dict.

        Returns:
            API response dict.

        Raises:
            APIRateLimitError: After max_retries attempts all fail.
            HttpError: For non-retryable HTTP errors (403, 404, etc.).
        """
        last_error: Exception | None = None
        for attempt in range(self._config.max_retries):
            try:
                self._rate_limit()
                return fn()
            except HttpError as exc:
                if exc.resp.status in (429, 503):
                    last_error = exc
                    backoff = (2**attempt) * 1.0
                    logger.warning(
                        "HTTP %d — retrying in %.1fs (attempt %d/%d)",
                        exc.resp.status,
                        backoff,
                        attempt + 1,
                        self._config.max_retries,
                    )
                    time.sleep(backoff)
                else:
                    raise  # non-retryable, propagate immediately

        raise APIRateLimitError(
            f"Failed after {self._config.max_retries} retries. Last error: {last_error}"
        ) from last_error
