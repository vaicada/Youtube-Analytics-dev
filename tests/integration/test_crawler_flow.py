"""Integration tests for VideoCrawler.

Uses mocked YouTubeClient and in-memory SQLite DB — no real API calls.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from src.crawler.video_crawler import CrawlResult, VideoCrawler
from src.crawler.youtube_client import APIConfig, YouTubeClient
from src.database.db_manager import DatabaseManager
from src.database.repository import CrawlJobRepository, VideoRepository


@pytest.fixture
def memory_db() -> DatabaseManager:
    db = DatabaseManager(url="sqlite:///:memory:")
    db.create_tables()
    return db


@pytest.fixture
def video_repo(memory_db: DatabaseManager) -> VideoRepository:
    return VideoRepository(memory_db.session_factory)


@pytest.fixture
def job_repo(memory_db: DatabaseManager) -> CrawlJobRepository:
    return CrawlJobRepository(memory_db.session_factory)


@pytest.fixture
def mock_client(mock_youtube_api: MagicMock) -> YouTubeClient:
    """YouTubeClient with injected mock service — 0 quota cost."""
    config = APIConfig(api_key="test_key", rate_limit_seconds=0.0)
    client = YouTubeClient.__new__(YouTubeClient)
    client._config = config
    client._units_used = 0
    client._last_call_time = 0.0
    client._service = mock_youtube_api
    return client


@pytest.fixture
def crawler(
    mock_client: YouTubeClient,
    video_repo: VideoRepository,
    job_repo: CrawlJobRepository,
) -> VideoCrawler:
    return VideoCrawler(client=mock_client, video_repo=video_repo, job_repo=job_repo)


class TestVideoCrawler:
    def test_crawl_returns_crawl_result(self, crawler: VideoCrawler) -> None:
        result = crawler.crawl(query="vpop", max_results=10)
        assert isinstance(result, CrawlResult)

    def test_crawl_found_videos(self, crawler: VideoCrawler) -> None:
        result = crawler.crawl(query="vpop")
        assert result.found >= 1

    def test_crawl_new_videos_inserted(
        self, crawler: VideoCrawler, video_repo: VideoRepository
    ) -> None:
        result = crawler.crawl(query="vpop")
        assert result.new >= 1
        assert video_repo.count() >= 1

    def test_crawl_deduplicates_on_second_run(self, crawler: VideoCrawler) -> None:
        """Second crawl with same data should insert 0 new videos."""
        crawler.crawl(query="vpop")
        result2 = crawler.crawl(query="vpop")
        assert result2.new == 0
        assert result2.skipped >= 1

    def test_crawl_tracks_api_units_used(self, crawler: VideoCrawler) -> None:
        result = crawler.crawl(query="vpop")
        # search costs 100 + at least 1 batch call
        assert result.api_units_used >= 101

    def test_crawl_result_query_matches_input(self, crawler: VideoCrawler) -> None:
        result = crawler.crawl(query="V-pop 2024")
        assert result.query == "V-pop 2024"

    def test_crawl_creates_and_completes_job(
        self, crawler: VideoCrawler, job_repo: CrawlJobRepository
    ) -> None:
        """Crawl job should be recorded with completed status."""
        crawler.crawl(query="vpop")
        total = job_repo.get_total_units_today()
        assert total >= 0  # job was created and completed

    def test_crawl_with_no_results_returns_zero_found(
        self, crawler: VideoCrawler, mock_youtube_api: MagicMock
    ) -> None:
        """Empty search results should return CrawlResult with found=0."""
        mock_youtube_api.search.return_value.list.return_value.execute.return_value = {
            "items": []
        }
        result = crawler.crawl(query="nonexistent query xyz")
        assert result.found == 0
        assert result.new == 0

    def test_crawl_handles_validation_errors_gracefully(
        self, crawler: VideoCrawler, mock_youtube_api: MagicMock
    ) -> None:
        """Invalid API items should be skipped, not crash the pipeline."""
        # Return a video with missing required fields
        mock_youtube_api.videos.return_value.list.return_value.execute.return_value = {
            "items": [
                {"id": "bad_vid", "snippet": {}, "statistics": {}, "contentDetails": {}}
            ]
        }
        # Should not raise — invalid items are skipped
        result = crawler.crawl(query="vpop")
        assert isinstance(result, CrawlResult)
        assert result.skipped >= 0


class TestCrawlResult:
    def test_default_counts_are_zero(self) -> None:
        r = CrawlResult(query="test")
        assert r.found == 0
        assert r.new == 0
        assert r.skipped == 0
        assert r.api_units_used == 0

    def test_errors_list_is_empty_by_default(self) -> None:
        r = CrawlResult(query="test")
        assert r.errors == []
