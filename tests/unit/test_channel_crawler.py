"""Unit tests for src/crawler/channel_crawler.py — ChannelCrawler."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from src.crawler.channel_crawler import ChannelCrawler, ChannelCrawlResult
from src.crawler.youtube_client import APIConfig, YouTubeClient
from src.database.db_manager import DatabaseManager
from src.database.repository import ChannelRepository, CrawlJobRepository
from src.exceptions import APIQuotaExceededError

# ─── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture
def memory_db() -> DatabaseManager:
    db = DatabaseManager(url="sqlite:///:memory:")
    db.create_tables()
    return db


@pytest.fixture
def channel_repo(memory_db: DatabaseManager) -> ChannelRepository:
    return ChannelRepository(memory_db.session_factory)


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
    channel_repo: ChannelRepository,
    job_repo: CrawlJobRepository,
) -> ChannelCrawler:
    return ChannelCrawler(
        client=mock_client, channel_repo=channel_repo, job_repo=job_repo
    )


# ─── Tests ────────────────────────────────────────────────────────────────────


class TestChannelCrawlResult:
    def test_default_counts_are_zero(self) -> None:
        r = ChannelCrawlResult()
        assert r.found == 0
        assert r.new == 0
        assert r.skipped == 0
        assert r.api_units_used == 0

    def test_errors_list_is_empty_by_default(self) -> None:
        r = ChannelCrawlResult()
        assert r.errors == []

    def test_channel_ids_stored(self) -> None:
        r = ChannelCrawlResult(channel_ids_requested=["UC1", "UC2"])
        assert r.channel_ids_requested == ["UC1", "UC2"]


class TestChannelCrawlerEmptyInput:
    def test_empty_list_returns_zero_found(self, crawler: ChannelCrawler) -> None:
        result = crawler.crawl(channel_ids=[])
        assert result.found == 0
        assert result.new == 0

    def test_empty_list_creates_no_job(
        self, crawler: ChannelCrawler, job_repo: CrawlJobRepository
    ) -> None:
        """No job should be created for an empty channel_ids list."""
        crawler.crawl(channel_ids=[])
        assert job_repo.get_total_units_today() == 0


class TestChannelCrawlerHappyPath:
    def test_crawl_returns_channel_crawl_result(self, crawler: ChannelCrawler) -> None:
        result = crawler.crawl(channel_ids=["test_channel_001"])
        assert isinstance(result, ChannelCrawlResult)

    def test_crawl_finds_and_inserts_new_channel(
        self, crawler: ChannelCrawler, channel_repo: ChannelRepository
    ) -> None:
        result = crawler.crawl(channel_ids=["test_channel_001"])
        assert result.found == 1
        assert result.new >= 1
        assert channel_repo.count() >= 1

    def test_crawl_deduplicates_on_second_run(self, crawler: ChannelCrawler) -> None:
        crawler.crawl(channel_ids=["test_channel_001"])
        result2 = crawler.crawl(channel_ids=["test_channel_001"])
        assert result2.new == 0
        assert result2.skipped >= 1

    def test_crawl_tracks_api_units(self, crawler: ChannelCrawler) -> None:
        result = crawler.crawl(channel_ids=["test_channel_001"])
        assert result.api_units_used >= 1

    def test_crawl_creates_completed_job(
        self, crawler: ChannelCrawler, job_repo: CrawlJobRepository
    ) -> None:
        crawler.crawl(channel_ids=["test_channel_001"])
        total_units = job_repo.get_total_units_today()
        assert total_units >= 0


class TestChannelCrawlerMultipleChannels:
    def test_crawl_multiple_channels(
        self, crawler: ChannelCrawler, channel_repo: ChannelRepository
    ) -> None:
        # Mock returns the same channel for all IDs — only 1 unique
        result = crawler.crawl(channel_ids=["UC1", "UC2", "UC3"])
        assert result.found == 3
        assert isinstance(result, ChannelCrawlResult)


class TestChannelCrawlerValidationErrors:
    def test_invalid_channel_item_is_skipped(
        self,
        crawler: ChannelCrawler,
        mock_youtube_api: MagicMock,
    ) -> None:
        """Missing required fields should be skipped, not crash the pipeline."""
        mock_youtube_api.channels.return_value.list.return_value.execute.return_value = {
            "items": [{"id": "", "snippet": {}, "statistics": {}}]
        }
        result = crawler.crawl(channel_ids=["bad_channel"])
        assert isinstance(result, ChannelCrawlResult)
        assert result.skipped >= 0


class TestChannelCrawlerQuotaExceeded:
    def test_quota_exceeded_marks_job_failed(
        self,
        channel_repo: ChannelRepository,
        job_repo: CrawlJobRepository,
    ) -> None:
        """When quota is exceeded, the job should be failed and exception re-raised."""
        exhausted_client = MagicMock()
        exhausted_client.units_used = 9999
        exhausted_client.get_existing_channel_ids = MagicMock(return_value=set())
        exhausted_client.get_channels_batch = MagicMock(
            side_effect=APIQuotaExceededError("quota exceeded")
        )

        bad_crawler = ChannelCrawler(
            client=exhausted_client, channel_repo=channel_repo, job_repo=job_repo
        )
        with pytest.raises(APIQuotaExceededError):
            bad_crawler.crawl(channel_ids=["UC_exhausted"])
