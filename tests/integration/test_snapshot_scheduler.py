"""Integration tests for VideoSnapshotRepository and CrawlScheduler.

These tests use in-memory SQLite (real DB, no mocks for the DB layer).
The scheduler tests use mocked crawlers to avoid real API calls.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from src.crawler.channel_crawler import ChannelCrawlResult
from src.database.db_manager import DatabaseManager
from src.database.repository import (
    CrawlJobRepository,
    VideoRepository,
    VideoSnapshotRepository,
)
from src.reporting.scheduler import CrawlScheduler, SchedulerConfig

# ─── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture
def memory_db() -> DatabaseManager:
    db = DatabaseManager(url="sqlite:///:memory:")
    db.create_tables()
    return db


@pytest.fixture
def video_repo(memory_db: DatabaseManager) -> VideoRepository:
    return VideoRepository(memory_db.session_factory)


@pytest.fixture
def snapshot_repo(memory_db: DatabaseManager) -> VideoSnapshotRepository:
    return VideoSnapshotRepository(memory_db.session_factory)


@pytest.fixture
def job_repo(memory_db: DatabaseManager) -> CrawlJobRepository:
    return CrawlJobRepository(memory_db.session_factory)


@pytest.fixture
def seeded_video(video_repo: VideoRepository, sample_video_data: dict) -> dict:
    """Insert one video into the DB and return its data dict."""
    video_repo.save_videos([sample_video_data])
    return sample_video_data


# ─── VideoSnapshotRepository Tests ────────────────────────────────────────────


class TestVideoSnapshotRepository:
    def test_save_snapshot_returns_id(
        self,
        snapshot_repo: VideoSnapshotRepository,
        seeded_video: dict,
        memory_db: DatabaseManager,
    ) -> None:
        snapshot_id = snapshot_repo.save_snapshot(
            video_id=seeded_video["video_id"],
            view_count=1_000_000,
            like_count=50_000,
            comment_count=5_000,
        )
        assert isinstance(snapshot_id, int)
        assert snapshot_id > 0

    def test_save_snapshot_with_virality_score(
        self, snapshot_repo: VideoSnapshotRepository, seeded_video: dict
    ) -> None:
        snapshot_id = snapshot_repo.save_snapshot(
            video_id=seeded_video["video_id"],
            view_count=1_000_000,
            like_count=50_000,
            comment_count=5_000,
            virality_score=75.5,
        )
        assert snapshot_id > 0

    def test_count_increases_after_insert(
        self, snapshot_repo: VideoSnapshotRepository, seeded_video: dict
    ) -> None:
        assert snapshot_repo.count() == 0
        snapshot_repo.save_snapshot(
            video_id=seeded_video["video_id"],
            view_count=100,
            like_count=10,
            comment_count=5,
        )
        assert snapshot_repo.count() == 1

    def test_get_snapshots_for_video_returns_ordered(
        self, snapshot_repo: VideoSnapshotRepository, seeded_video: dict
    ) -> None:
        for i in range(3):
            snapshot_repo.save_snapshot(
                video_id=seeded_video["video_id"],
                view_count=(i + 1) * 1000,
                like_count=(i + 1) * 100,
                comment_count=(i + 1) * 10,
            )
        snapshots = snapshot_repo.get_snapshots_for_video(seeded_video["video_id"])
        assert len(snapshots) == 3
        # Should be ordered by snapshot_at ascending
        times = [s.snapshot_at for s in snapshots]
        assert times == sorted(times)

    def test_get_snapshots_for_nonexistent_video_returns_empty(
        self, snapshot_repo: VideoSnapshotRepository
    ) -> None:
        result = snapshot_repo.get_snapshots_for_video("nonexistent_video")
        assert result == []

    def test_save_snapshots_bulk_inserts_all(
        self, snapshot_repo: VideoSnapshotRepository, seeded_video: dict
    ) -> None:
        snapshots = [
            {
                "video_id": seeded_video["video_id"],
                "view_count": i * 1000,
                "like_count": i * 100,
                "comment_count": i * 10,
            }
            for i in range(1, 4)
        ]
        count = snapshot_repo.save_snapshots_bulk(snapshots)
        assert count == 3
        assert snapshot_repo.count() == 3

    def test_save_snapshots_bulk_empty_returns_zero(
        self, snapshot_repo: VideoSnapshotRepository
    ) -> None:
        assert snapshot_repo.save_snapshots_bulk([]) == 0

    def test_multiple_snapshots_same_video(
        self, snapshot_repo: VideoSnapshotRepository, seeded_video: dict
    ) -> None:
        """Snapshots are always inserted (no deduplication) — history preserved."""
        vid_id = seeded_video["video_id"]
        for _ in range(5):
            snapshot_repo.save_snapshot(
                video_id=vid_id,
                view_count=1000,
                like_count=100,
                comment_count=50,
            )
        assert snapshot_repo.count() == 5


# ─── CrawlScheduler Tests ─────────────────────────────────────────────────────


@pytest.fixture
def mock_video_crawler() -> MagicMock:
    from src.crawler.video_crawler import CrawlResult

    crawler = MagicMock()
    crawler.crawl.return_value = CrawlResult(
        query="test", found=5, new=3, api_units_used=101
    )
    return crawler


@pytest.fixture
def mock_channel_crawler() -> MagicMock:
    crawler = MagicMock()
    crawler.crawl.return_value = ChannelCrawlResult(found=2, new=2, api_units_used=1)
    return crawler


@pytest.fixture
def scheduler(
    mock_video_crawler: MagicMock,
    mock_channel_crawler: MagicMock,
    snapshot_repo: VideoSnapshotRepository,
    video_repo: VideoRepository,
) -> CrawlScheduler:
    config = SchedulerConfig(enabled=False)  # disabled — run manually
    return CrawlScheduler(
        config=config,
        video_crawler=mock_video_crawler,
        channel_crawler=mock_channel_crawler,
        snapshot_repo=snapshot_repo,
        video_repo=video_repo,
    )


class TestSchedulerConfig:
    def test_default_config_is_enabled(self) -> None:
        config = SchedulerConfig()
        assert config.enabled is True

    def test_default_crawl_interval(self) -> None:
        assert SchedulerConfig().crawl_interval_hours == 6

    def test_default_queries_non_empty(self) -> None:
        assert len(SchedulerConfig().crawl_queries) > 0

    def test_config_immutable(self) -> None:
        config = SchedulerConfig()
        with pytest.raises((AttributeError, TypeError)):
            config.crawl_interval_hours = 99  # type: ignore[misc]


class TestCrawlSchedulerNotStarted:
    def test_is_running_false_initially(self, scheduler: CrawlScheduler) -> None:
        assert scheduler.is_running is False

    def test_disabled_config_start_does_not_raise(
        self, scheduler: CrawlScheduler
    ) -> None:
        scheduler.start()  # enabled=False — should not error
        assert scheduler.is_running is False

    def test_stop_when_not_running_does_not_raise(
        self, scheduler: CrawlScheduler
    ) -> None:
        scheduler.stop()  # No-op — should not raise


class TestCrawlSchedulerManualRun:
    def test_run_crawl_now_calls_crawler_for_each_query(
        self,
        mock_video_crawler: MagicMock,
        mock_channel_crawler: MagicMock,
        snapshot_repo: VideoSnapshotRepository,
        video_repo: VideoRepository,
    ) -> None:
        config = SchedulerConfig(
            enabled=False,
            crawl_queries=("vpop", "nhạc việt"),
        )
        sched = CrawlScheduler(
            config=config,
            video_crawler=mock_video_crawler,
            channel_crawler=mock_channel_crawler,
            snapshot_repo=snapshot_repo,
            video_repo=video_repo,
        )
        results = sched.run_crawl_now()
        assert mock_video_crawler.crawl.call_count == 2
        assert len(results) == 2
        assert all("query" in r for r in results)

    def test_run_crawl_now_returns_result_dicts(
        self, scheduler: CrawlScheduler
    ) -> None:
        config = SchedulerConfig(enabled=False, crawl_queries=("test_query",))
        mock_vc = MagicMock()
        from src.crawler.video_crawler import CrawlResult

        mock_vc.crawl.return_value = CrawlResult(
            query="test_query", found=3, new=2, api_units_used=101
        )
        sched = CrawlScheduler(
            config=config,
            video_crawler=mock_vc,
            channel_crawler=MagicMock(),
            snapshot_repo=scheduler._snapshot_repo,
            video_repo=scheduler._video_repo,
        )
        results = sched.run_crawl_now()
        assert results[0]["query"] == "test_query"
        assert results[0]["found"] == 3
        assert results[0]["new"] == 2

    def test_run_snapshot_now_with_no_videos(self, scheduler: CrawlScheduler) -> None:
        count = scheduler.run_snapshot_now()
        assert count == 0

    def test_run_snapshot_now_with_seeded_videos(
        self,
        scheduler: CrawlScheduler,
        video_repo: VideoRepository,
        snapshot_repo: VideoSnapshotRepository,
        sample_video_data: dict,
    ) -> None:
        video_repo.save_videos([sample_video_data])
        count = scheduler.run_snapshot_now()
        assert count == 1
        assert snapshot_repo.count() == 1

    def test_run_crawl_now_handles_crawler_error_gracefully(
        self,
        mock_channel_crawler: MagicMock,
        snapshot_repo: VideoSnapshotRepository,
        video_repo: VideoRepository,
    ) -> None:
        """If a crawler raises, the result should contain an error key (not crash)."""
        config = SchedulerConfig(enabled=False, crawl_queries=("failing_query",))
        broken_crawler = MagicMock()
        broken_crawler.crawl.side_effect = RuntimeError("API down")

        sched = CrawlScheduler(
            config=config,
            video_crawler=broken_crawler,
            channel_crawler=mock_channel_crawler,
            snapshot_repo=snapshot_repo,
            video_repo=video_repo,
        )
        results = sched.run_crawl_now()
        assert len(results) == 1
        assert "error" in results[0]
