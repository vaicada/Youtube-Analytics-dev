"""Video Crawler — orchestrates search → batch fetch → validate → store pipeline.

Flow:
    1. search.list (100 units) → get video_ids
    2. Filter out already-known IDs via repository (free)
    3. videos.list in batches of 50 (1 unit/batch) → raw metadata
    4. Validate each item via validators.py
    5. Save new videos via VideoRepository

Usage:
    from src.crawler.video_crawler import VideoCrawler

    crawler = VideoCrawler(
        client=youtube_client, video_repo=video_repo, job_repo=job_repo
    )
    result = crawler.crawl(query="V-pop 2024", max_results=50)
    print(f"New videos: {result['new']}/{result['found']}")
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from src.crawler.youtube_client import YouTubeClient
from src.database.repository import CrawlJobRepository, VideoRepository
from src.etl.validators import validate_video
from src.exceptions import DataValidationError

logger = logging.getLogger(__name__)


@dataclass
class CrawlResult:
    """Summary of a completed crawl run."""

    query: str
    found: int = 0  # Total video IDs returned by search
    fetched: int = 0  # Videos successfully fetched from videos.list
    new: int = 0  # New records inserted into DB
    skipped: int = 0  # Videos skipped (validation error or duplicate)
    api_units_used: int = 0
    errors: list[str] = field(default_factory=list)


class VideoCrawler:
    """Orchestrates the full video crawl pipeline for a single query.

    Args:
        client: YouTubeClient instance (manages quota + retry).
        video_repo: VideoRepository for deduplication + storage.
        job_repo: CrawlJobRepository for audit logging.
    """

    def __init__(
        self,
        client: YouTubeClient,
        video_repo: VideoRepository,
        job_repo: CrawlJobRepository,
    ) -> None:
        self._client = client
        self._video_repo = video_repo
        self._job_repo = job_repo

    def crawl(self, query: str, max_results: int = 50) -> CrawlResult:
        """Run the full crawl pipeline for a single query.

        Args:
            query: YouTube search query string.
            max_results: Max videos to collect (1–50, YouTube limit).

        Returns:
            CrawlResult with counts of found/fetched/new/skipped videos.
        """
        result = CrawlResult(query=query)
        job_id = self._job_repo.create_job(job_type="video", query=query)
        units_before = self._client.units_used

        try:
            # Step 1: Search — costs 100 units
            logger.info(
                "Searching YouTube: query=%r max_results=%d", query, max_results
            )
            video_ids = self._client.search_video_ids(
                query=query, max_results=max_results
            )
            result.found = len(video_ids)

            if not video_ids:
                logger.info("No videos found for query: %r", query)
                self._finalize_job(job_id, result, units_before)
                return result

            # Step 2: Filter already-known IDs (deduplication, free)
            existing_ids = self._video_repo.get_existing_video_ids()
            new_ids = [vid for vid in video_ids if vid not in existing_ids]
            result.skipped += len(video_ids) - len(new_ids)
            logger.info(
                "After dedup: %d new IDs (skipped %d already in DB)",
                len(new_ids),
                result.skipped,
            )

            if not new_ids:
                self._finalize_job(job_id, result, units_before)
                return result

            # Step 3: Batch fetch video metadata — 1 unit per 50 videos
            raw_items = self._client.get_videos_batch(new_ids)
            result.fetched = len(raw_items)

            # Step 4: Validate each item
            validated: list[dict[str, Any]] = []
            for item in raw_items:
                try:
                    clean = validate_video(item)
                    validated.append(clean)
                except DataValidationError as exc:
                    logger.warning("Validation failed — skipping: %s", exc)
                    result.skipped += 1
                    result.errors.append(str(exc))

            # Step 5: Save to database
            result.new = self._video_repo.save_videos(validated)
            logger.info(
                "Crawl complete: found=%d fetched=%d new=%d skipped=%d",
                result.found,
                result.fetched,
                result.new,
                result.skipped,
            )

        except Exception as exc:
            logger.error("Crawl failed: %s", exc)
            result.errors.append(str(exc))
            result.api_units_used = self._client.units_used - units_before
            self._job_repo.fail_job(job_id, error_message=str(exc))
            raise

        self._finalize_job(job_id, result, units_before)
        return result

    def _finalize_job(
        self, job_id: int, result: CrawlResult, units_before: int
    ) -> None:
        result.api_units_used = self._client.units_used - units_before
        self._job_repo.complete_job(
            job_id=job_id,
            items_found=result.found,
            items_new=result.new,
            api_units_used=result.api_units_used,
        )
