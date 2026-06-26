"""Unit tests for src/reporting/scheduler.py.

All APScheduler and crawler dependencies are mocked so tests
run fast without installing the full scheduling stack.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from src.reporting.scheduler import CrawlScheduler, SchedulerConfig

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def config() -> SchedulerConfig:
    return SchedulerConfig(
        crawl_interval_hours=6,
        snapshot_interval_hours=1,
        crawl_queries=("vpop", "nhạc việt"),
        max_results_per_query=10,
        enabled=True,
    )


@pytest.fixture()
def mock_video_crawler() -> MagicMock:
    crawler = MagicMock()
    result = MagicMock()
    result.found = 5
    result.new = 3
    result.api_units_used = 101
    crawler.crawl.return_value = result
    return crawler


@pytest.fixture()
def mock_channel_crawler() -> MagicMock:
    return MagicMock()


@pytest.fixture()
def mock_snapshot_repo() -> MagicMock:
    repo = MagicMock()
    repo.save_snapshots_bulk.return_value = 10
    return repo


@pytest.fixture()
def mock_video_repo() -> MagicMock:
    repo = MagicMock()
    repo.get_existing_video_ids.return_value = {"v1", "v2"}
    video = MagicMock()
    video.video_id = "v1"
    video.view_count = 1000
    video.like_count = 50
    video.comment_count = 10
    repo.get_video_by_id.return_value = video
    return repo


@pytest.fixture()
def scheduler(
    config: SchedulerConfig,
    mock_video_crawler: MagicMock,
    mock_channel_crawler: MagicMock,
    mock_snapshot_repo: MagicMock,
    mock_video_repo: MagicMock,
) -> CrawlScheduler:
    return CrawlScheduler(
        config=config,
        video_crawler=mock_video_crawler,
        channel_crawler=mock_channel_crawler,
        snapshot_repo=mock_snapshot_repo,
        video_repo=mock_video_repo,
    )


# ---------------------------------------------------------------------------
# SchedulerConfig
# ---------------------------------------------------------------------------


class TestSchedulerConfig:
    def test_default_values(self) -> None:
        cfg = SchedulerConfig()
        assert cfg.crawl_interval_hours == 6
        assert cfg.snapshot_interval_hours == 1
        assert cfg.enabled is True
        assert "V-pop" in cfg.crawl_queries

    def test_is_frozen(self) -> None:
        cfg = SchedulerConfig()
        with pytest.raises(Exception):
            cfg.enabled = False  # type: ignore[misc]

    def test_custom_values(self) -> None:
        cfg = SchedulerConfig(
            crawl_interval_hours=12,
            snapshot_interval_hours=2,
            enabled=False,
        )
        assert cfg.crawl_interval_hours == 12
        assert cfg.enabled is False


# ---------------------------------------------------------------------------
# CrawlScheduler — init & properties
# ---------------------------------------------------------------------------


class TestCrawlSchedulerInit:
    def test_is_not_running_initially(self, scheduler: CrawlScheduler) -> None:
        assert scheduler.is_running is False

    def test_stores_config(
        self, scheduler: CrawlScheduler, config: SchedulerConfig
    ) -> None:
        assert scheduler._config is config


# ---------------------------------------------------------------------------
# start()
# ---------------------------------------------------------------------------


class TestCrawlSchedulerStart:
    def test_start_sets_is_running(self, scheduler: CrawlScheduler) -> None:
        mock_bg = MagicMock()
        with (
            patch(
                "src.reporting.scheduler.BackgroundScheduler",
                return_value=mock_bg,
                create=True,
            ),
            patch.dict(
                "sys.modules",
                {
                    "apscheduler": MagicMock(),
                    "apscheduler.schedulers": MagicMock(),
                    "apscheduler.schedulers.background": MagicMock(
                        BackgroundScheduler=MagicMock(return_value=mock_bg)
                    ),
                },
            ),
        ):
            scheduler.start()

        assert scheduler.is_running is True

    def test_start_raises_if_already_running(self, scheduler: CrawlScheduler) -> None:
        scheduler._is_running = True
        with pytest.raises(RuntimeError, match="already running"):
            scheduler.start()

    def test_start_raises_import_error_when_apscheduler_missing(
        self, scheduler: CrawlScheduler
    ) -> None:
        with patch.dict(
            "sys.modules",
            {
                "apscheduler": None,  # type: ignore[dict-item]
                "apscheduler.schedulers": None,  # type: ignore[dict-item]
                "apscheduler.schedulers.background": None,  # type: ignore[dict-item]
            },
        ):
            with pytest.raises(RuntimeError, match="APScheduler"):
                scheduler.start()

    def test_start_skips_when_disabled(
        self,
        mock_video_crawler: MagicMock,
        mock_channel_crawler: MagicMock,
        mock_snapshot_repo: MagicMock,
        mock_video_repo: MagicMock,
    ) -> None:
        disabled_config = SchedulerConfig(enabled=False)
        sched = CrawlScheduler(
            config=disabled_config,
            video_crawler=mock_video_crawler,
            channel_crawler=mock_channel_crawler,
            snapshot_repo=mock_snapshot_repo,
            video_repo=mock_video_repo,
        )
        sched.start()  # Should NOT raise even without apscheduler installed
        assert sched.is_running is False

    def test_start_registers_two_jobs(self, scheduler: CrawlScheduler) -> None:
        mock_bg = MagicMock()
        with patch.dict(
            "sys.modules",
            {
                "apscheduler.schedulers.background": MagicMock(
                    BackgroundScheduler=MagicMock(return_value=mock_bg)
                )
            },
        ):
            scheduler.start()

        assert mock_bg.add_job.call_count == 2
        job_ids = {call.kwargs["id"] for call in mock_bg.add_job.call_args_list}
        assert "crawl_cycle" in job_ids
        assert "snapshot_cycle" in job_ids


# ---------------------------------------------------------------------------
# stop()
# ---------------------------------------------------------------------------


class TestCrawlSchedulerStop:
    def test_stop_sets_is_running_false(self, scheduler: CrawlScheduler) -> None:
        mock_bg = MagicMock()
        scheduler._scheduler = mock_bg
        scheduler._is_running = True
        scheduler.stop()
        assert scheduler.is_running is False
        mock_bg.shutdown.assert_called_once_with(wait=True)

    def test_stop_is_noop_when_not_running(self, scheduler: CrawlScheduler) -> None:
        # Should not raise
        scheduler.stop()
        assert scheduler.is_running is False

    def test_stop_is_noop_when_scheduler_is_none(
        self, scheduler: CrawlScheduler
    ) -> None:
        scheduler._is_running = True
        scheduler._scheduler = None
        scheduler.stop()  # Should not raise


# ---------------------------------------------------------------------------
# run_crawl_now() / _run_crawl_cycle()
# ---------------------------------------------------------------------------


class TestRunCrawlNow:
    def test_returns_list_of_results(
        self, scheduler: CrawlScheduler, mock_video_crawler: MagicMock
    ) -> None:
        results = scheduler.run_crawl_now()
        assert isinstance(results, list)
        # One result per query (2 queries in fixture config)
        assert len(results) == 2

    def test_result_contains_query_and_counts(self, scheduler: CrawlScheduler) -> None:
        results = scheduler.run_crawl_now()
        first = results[0]
        assert "query" in first
        assert "found" in first
        assert "new" in first
        assert "api_units" in first

    def test_result_found_equals_crawler_return(
        self, scheduler: CrawlScheduler, mock_video_crawler: MagicMock
    ) -> None:
        results = scheduler.run_crawl_now()
        assert results[0]["found"] == 5
        assert results[0]["new"] == 3

    def test_crawl_error_is_captured_not_raised(
        self,
        scheduler: CrawlScheduler,
        mock_video_crawler: MagicMock,
    ) -> None:
        mock_video_crawler.crawl.side_effect = Exception("API quota exceeded")
        results = scheduler.run_crawl_now()
        # Should still return results with error key, not raise
        assert len(results) == 2
        assert "error" in results[0]
        assert "API quota exceeded" in results[0]["error"]


# ---------------------------------------------------------------------------
# run_snapshot_now() / _run_snapshot_cycle()
# ---------------------------------------------------------------------------


class TestRunSnapshotNow:
    def test_returns_count_of_snapshots(
        self, scheduler: CrawlScheduler, mock_snapshot_repo: MagicMock
    ) -> None:
        count = scheduler.run_snapshot_now()
        assert isinstance(count, int)
        assert count == 10

    def test_calls_save_snapshots_bulk(
        self,
        scheduler: CrawlScheduler,
        mock_snapshot_repo: MagicMock,
    ) -> None:
        scheduler.run_snapshot_now()
        mock_snapshot_repo.save_snapshots_bulk.assert_called_once()

    def test_snapshot_skips_none_videos(
        self,
        scheduler: CrawlScheduler,
        mock_video_repo: MagicMock,
        mock_snapshot_repo: MagicMock,
    ) -> None:
        """If get_video_by_id returns None, that video is skipped."""
        mock_video_repo.get_video_by_id.return_value = None
        count = scheduler.run_snapshot_now()
        # save_snapshots_bulk called with empty list → returns whatever mock returns
        called_snapshots: list[Any] = mock_snapshot_repo.save_snapshots_bulk.call_args[
            0
        ][0]
        assert called_snapshots == []

    def test_snapshot_returns_zero_when_no_videos(
        self,
        scheduler: CrawlScheduler,
        mock_video_repo: MagicMock,
        mock_snapshot_repo: MagicMock,
    ) -> None:
        mock_video_repo.get_existing_video_ids.return_value = set()
        count = scheduler.run_snapshot_now()
        assert count == 0
        mock_snapshot_repo.save_snapshots_bulk.assert_not_called()

    def test_snapshot_error_returns_zero(
        self,
        scheduler: CrawlScheduler,
        mock_video_repo: MagicMock,
    ) -> None:
        mock_video_repo.get_existing_video_ids.side_effect = Exception("DB error")
        count = scheduler.run_snapshot_now()
        assert count == 0
