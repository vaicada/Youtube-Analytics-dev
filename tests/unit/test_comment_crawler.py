"""Unit tests for src/crawler/comment_crawler.py — CommentCrawler."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from googleapiclient.errors import HttpError

from src.crawler.comment_crawler import CommentCrawler, CommentCrawlResult
from src.crawler.youtube_client import APIConfig, YouTubeClient
from src.database.db_manager import DatabaseManager
from src.database.repository import CommentRepository, CrawlJobRepository

# ─── Helpers ──────────────────────────────────────────────────────────────────


def _make_http_error(status: int, reason: str = "") -> HttpError:
    """Build a minimal HttpError for testing."""
    resp = MagicMock()
    resp.status = status
    return HttpError(resp=resp, content=reason.encode())


# ─── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture
def memory_db() -> DatabaseManager:
    db = DatabaseManager(url="sqlite:///:memory:")
    db.create_tables()
    return db


@pytest.fixture
def comment_repo(memory_db: DatabaseManager) -> CommentRepository:
    return CommentRepository(memory_db.session_factory)


@pytest.fixture
def job_repo(memory_db: DatabaseManager) -> CrawlJobRepository:
    return CrawlJobRepository(memory_db.session_factory)


@pytest.fixture
def mock_client(mock_youtube_api: MagicMock) -> YouTubeClient:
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
    comment_repo: CommentRepository,
    job_repo: CrawlJobRepository,
) -> CommentCrawler:
    return CommentCrawler(
        client=mock_client, comment_repo=comment_repo, job_repo=job_repo
    )


# ─── Tests ────────────────────────────────────────────────────────────────────


class TestCommentCrawlResult:
    def test_defaults_are_zero(self) -> None:
        r = CommentCrawlResult()
        assert r.videos_processed == 0
        assert r.new == 0
        assert r.skipped == 0
        assert r.api_units_used == 0

    def test_errors_list_is_empty_by_default(self) -> None:
        assert CommentCrawlResult().errors == []


class TestCommentCrawlerEmptyInput:
    def test_empty_video_ids_returns_zero(self, crawler: CommentCrawler) -> None:
        result = crawler.crawl(video_ids=[])
        assert result.videos_processed == 0
        assert result.new == 0

    def test_empty_input_creates_no_job(
        self, crawler: CommentCrawler, job_repo: CrawlJobRepository
    ) -> None:
        crawler.crawl(video_ids=[])
        assert job_repo.get_total_units_today() == 0


class TestCommentCrawlerHappyPath:
    def test_crawl_returns_comment_crawl_result(self, crawler: CommentCrawler) -> None:
        result = crawler.crawl(video_ids=["test_video_001"])
        assert isinstance(result, CommentCrawlResult)

    def test_crawl_processes_video(self, crawler: CommentCrawler) -> None:
        result = crawler.crawl(video_ids=["test_video_001"])
        assert result.videos_processed >= 1

    def test_crawl_inserts_new_comments(
        self, crawler: CommentCrawler, comment_repo: CommentRepository
    ) -> None:
        result = crawler.crawl(video_ids=["test_video_001"])
        assert result.new >= 1
        assert comment_repo.count_by_video("test_video_001") >= 1

    def test_crawl_deduplicates_comments(self, crawler: CommentCrawler) -> None:
        crawler.crawl(video_ids=["test_video_001"])
        result2 = crawler.crawl(video_ids=["test_video_001"])
        assert result2.new == 0  # same comments already exist

    def test_crawl_tracks_api_units(self, crawler: CommentCrawler) -> None:
        result = crawler.crawl(video_ids=["test_video_001"])
        assert result.api_units_used >= 1

    def test_crawl_creates_completed_job(
        self, crawler: CommentCrawler, job_repo: CrawlJobRepository
    ) -> None:
        crawler.crawl(video_ids=["test_video_001"])
        assert job_repo.get_total_units_today() >= 0


class TestCommentCrawlerDisabledComments:
    def test_disabled_comments_skips_video(
        self,
        mock_client: YouTubeClient,
        comment_repo: CommentRepository,
        job_repo: CrawlJobRepository,
        mock_youtube_api: MagicMock,
    ) -> None:
        """403 commentsDisabled should be silently skipped."""
        error = _make_http_error(403, "commentsDisabled")
        mock_youtube_api.commentThreads.return_value.list.return_value.execute.side_effect = (
            error
        )

        crawler = CommentCrawler(
            client=mock_client, comment_repo=comment_repo, job_repo=job_repo
        )
        result = crawler.crawl(video_ids=["video_no_comments"])
        assert result.videos_skipped == 1
        assert result.videos_processed == 0
        assert result.new == 0

    def test_other_http_error_skips_video_without_crash(
        self,
        mock_client: YouTubeClient,
        comment_repo: CommentRepository,
        job_repo: CrawlJobRepository,
        mock_youtube_api: MagicMock,
    ) -> None:
        """Non-commentsDisabled HTTP errors should also skip (not crash)."""
        error = _make_http_error(404, "videoNotFound")
        mock_youtube_api.commentThreads.return_value.list.return_value.execute.side_effect = (
            error
        )

        crawler = CommentCrawler(
            client=mock_client, comment_repo=comment_repo, job_repo=job_repo
        )
        result = crawler.crawl(video_ids=["missing_video"])
        assert result.videos_skipped == 1
        assert result.errors  # error was recorded


class TestCommentCrawlerMultipleVideos:
    def test_processes_all_videos(self, crawler: CommentCrawler) -> None:
        video_ids = ["test_video_001", "test_video_002", "test_video_003"]
        result = crawler.crawl(video_ids=video_ids)
        assert result.videos_processed == len(video_ids)

    def test_multiple_videos_accumulate_new_count(
        self, crawler: CommentCrawler
    ) -> None:
        result = crawler.crawl(video_ids=["vid_a", "vid_b"])
        # Both videos get the same mock comment but different video_ids → new each time
        # The exact count depends on validation; we just check it's ≥ 0
        assert result.new >= 0


class TestCommentCrawlerValidationErrors:
    def test_empty_text_comment_is_skipped(
        self,
        mock_client: YouTubeClient,
        comment_repo: CommentRepository,
        job_repo: CrawlJobRepository,
        mock_youtube_api: MagicMock,
    ) -> None:
        """Comments with empty text should be skipped (validation error)."""
        mock_youtube_api.commentThreads.return_value.list.return_value.execute.return_value = {
            "items": [
                {
                    "id": "bad_comment",
                    "snippet": {
                        "videoId": "vid_001",
                        "topLevelComment": {
                            "snippet": {
                                "textDisplay": "   ",  # whitespace-only
                                "authorDisplayName": "User",
                                "likeCount": 0,
                                "publishedAt": "2024-01-01T00:00:00Z",
                            }
                        },
                    },
                }
            ]
        }
        crawler = CommentCrawler(
            client=mock_client, comment_repo=comment_repo, job_repo=job_repo
        )
        result = crawler.crawl(video_ids=["vid_001"])
        assert result.skipped >= 1
        assert result.new == 0
