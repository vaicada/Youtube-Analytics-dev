"""Scheduler — APScheduler-based cron jobs for periodic crawl and snapshot tasks.

Manages automated background tasks:
- Periodic video crawl (search + metadata refresh)
- Periodic channel metadata refresh
- Periodic snapshot recording (view/like counts over time)

Usage:
    from src.reporting.scheduler import CrawlScheduler, SchedulerConfig

    config = SchedulerConfig(
        crawl_interval_hours=6,
        snapshot_interval_hours=1,
    )
    scheduler = CrawlScheduler(config, video_crawler, channel_crawler, snapshot_repo)
    scheduler.start()

    # ... run app ...

    scheduler.stop()
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from src.crawler.channel_crawler import ChannelCrawler
    from src.crawler.video_crawler import VideoCrawler
    from src.database.repository import VideoRepository, VideoSnapshotRepository

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SchedulerConfig:
    """Immutable configuration for the CrawlScheduler.

    Args:
        crawl_interval_hours: How often to run the video crawl job.
        snapshot_interval_hours: How often to take metric snapshots.
        crawl_queries: Search queries to run each crawl cycle.
        max_results_per_query: Max videos per search query.
        enabled: Master switch — set to False to disable all jobs.
    """

    crawl_interval_hours: int = 6
    snapshot_interval_hours: int = 1
    crawl_queries: tuple[str, ...] = ("V-pop", "nhạc việt 2024", "vpop trending")
    max_results_per_query: int = 50
    enabled: bool = True


class CrawlScheduler:
    """Manages periodic crawl and snapshot jobs via APScheduler.

    All jobs are registered as interval jobs. The scheduler is started
    and stopped explicitly (useful for testing and graceful shutdown).

    Args:
        config: Immutable SchedulerConfig.
        video_crawler: VideoCrawler instance to run for each crawl cycle.
        channel_crawler: ChannelCrawler instance for channel enrichment.
        snapshot_repo: VideoSnapshotRepository for metric snapshots.
        video_repo: VideoRepository for fetching videos to snapshot.
    """

    def __init__(
        self,
        config: SchedulerConfig,
        video_crawler: VideoCrawler,
        channel_crawler: ChannelCrawler,
        snapshot_repo: VideoSnapshotRepository,
        video_repo: VideoRepository,
    ) -> None:
        self._config = config
        self._video_crawler = video_crawler
        self._channel_crawler = channel_crawler
        self._snapshot_repo = snapshot_repo
        self._video_repo = video_repo
        self._scheduler: Any = None
        self._is_running = False

    @property
    def is_running(self) -> bool:
        """True if the scheduler is currently active."""
        return self._is_running

    def start(self) -> None:
        """Start the APScheduler and register all configured jobs.

        Raises:
            RuntimeError: If APScheduler is not installed.
            RuntimeError: If scheduler is already running.
        """
        if self._is_running:
            raise RuntimeError("Scheduler is already running")

        if not self._config.enabled:
            logger.info("CrawlScheduler: disabled by config — not starting")
            return

        try:
            from apscheduler.schedulers.background import BackgroundScheduler
        except ImportError as exc:
            raise RuntimeError(
                "APScheduler not installed. Run: pip install apscheduler"
            ) from exc

        self._scheduler = BackgroundScheduler()

        # Register crawl job
        self._scheduler.add_job(
            func=self._run_crawl_cycle,
            trigger="interval",
            hours=self._config.crawl_interval_hours,
            id="crawl_cycle",
            name="Periodic video crawl",
            replace_existing=True,
            max_instances=1,  # Prevent overlapping runs
        )

        # Register snapshot job
        self._scheduler.add_job(
            func=self._run_snapshot_cycle,
            trigger="interval",
            hours=self._config.snapshot_interval_hours,
            id="snapshot_cycle",
            name="Periodic metric snapshots",
            replace_existing=True,
            max_instances=1,
        )

        self._scheduler.start()
        self._is_running = True
        logger.info(
            "CrawlScheduler started: crawl every %dh, snapshots every %dh",
            self._config.crawl_interval_hours,
            self._config.snapshot_interval_hours,
        )

    def stop(self) -> None:
        """Stop the scheduler gracefully, waiting for running jobs to finish."""
        if not self._is_running or self._scheduler is None:
            return
        self._scheduler.shutdown(wait=True)
        self._is_running = False
        logger.info("CrawlScheduler stopped")

    def run_crawl_now(self) -> list[dict[str, Any]]:
        """Trigger a crawl cycle immediately (blocking). Useful for manual runs.

        Returns:
            List of CrawlResult dicts, one per query.
        """
        return self._run_crawl_cycle()

    def run_snapshot_now(self) -> int:
        """Trigger a snapshot cycle immediately (blocking). Useful for manual runs.

        Returns:
            Number of snapshots inserted.
        """
        return self._run_snapshot_cycle()

    # ─── Job Implementations ───────────────────────────────────────────────────

    def _run_crawl_cycle(self) -> list[dict[str, Any]]:
        """Run a full crawl cycle for all configured queries.

        Returns:
            List of result dicts, one per query.
        """
        results = []
        for query in self._config.crawl_queries:
            try:
                logger.info("Scheduled crawl: query=%r", query)
                result = self._video_crawler.crawl(
                    query=query,
                    max_results=self._config.max_results_per_query,
                )
                results.append(
                    {
                        "query": query,
                        "found": result.found,
                        "new": result.new,
                        "api_units": result.api_units_used,
                    }
                )
                logger.info(
                    "Crawl done for %r: found=%d new=%d",
                    query,
                    result.found,
                    result.new,
                )
            except Exception as exc:
                logger.error("Crawl failed for query %r: %s", query, exc)
                results.append({"query": query, "error": str(exc)})

        return results

    def _run_snapshot_cycle(self) -> int:
        """Take metric snapshots for all videos currently in the database.

        Returns:
            Number of snapshot records inserted.
        """
        try:
            # Fetch all existing video ids — lightweight query
            existing_ids = self._video_repo.get_existing_video_ids()
            if not existing_ids:
                logger.info("Snapshot cycle: no videos in DB — skipping")
                return 0

            # Build snapshot dicts from current video metrics
            snapshots: list[dict[str, Any]] = []
            for vid_id in existing_ids:
                video = self._video_repo.get_video_by_id(vid_id)
                if video is None:
                    continue
                snapshots.append(
                    {
                        "video_id": video.video_id,
                        "view_count": video.view_count,
                        "like_count": video.like_count,
                        "comment_count": video.comment_count,
                    }
                )

            count = self._snapshot_repo.save_snapshots_bulk(snapshots)
            logger.info(
                "Snapshot cycle: inserted %d snapshots for %d videos",
                count,
                len(existing_ids),
            )
            return count

        except Exception as exc:
            logger.error("Snapshot cycle failed: %s", exc)
            return 0
