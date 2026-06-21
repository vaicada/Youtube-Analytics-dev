"""Channel Crawler — fetch and store YouTube channel metadata.

Flow:
    1. Accept a list of channel_ids (extracted from crawled videos)
    2. Filter out already-known channel_ids via ChannelRepository
    3. channels.list in batches of 50 (1 unit/batch)
    4. Validate each item via validate_channel()
    5. Save new channels via ChannelRepository

Usage:
    from src.crawler.channel_crawler import ChannelCrawler

    crawler = ChannelCrawler(
        client=youtube_client,
        channel_repo=channel_repo,
        job_repo=job_repo,
    )
    result = crawler.crawl(channel_ids=["UCxxx", "UCyyy"])
    print(f"New channels: {result.new}/{result.found}")
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from src.crawler.youtube_client import YouTubeClient
from src.database.repository import ChannelRepository, CrawlJobRepository
from src.etl.validators import validate_channel
from src.exceptions import DataValidationError

logger = logging.getLogger(__name__)


@dataclass
class ChannelCrawlResult:
    """Summary of a completed channel crawl run."""

    channel_ids_requested: list[str] = field(default_factory=list)
    found: int = 0  # Total channel IDs submitted
    fetched: int = 0  # Items returned by API
    new: int = 0  # New records inserted into DB
    skipped: int = 0  # Already existing or failed validation
    api_units_used: int = 0
    errors: list[str] = field(default_factory=list)


class ChannelCrawler:
    """Crawls YouTube channel metadata for a list of channel IDs.

    Designed to be called after VideoCrawler to enrich channel data
    for all channels seen in crawled videos.

    Args:
        client: YouTubeClient instance (manages quota + retry).
        channel_repo: ChannelRepository for deduplication + storage.
        job_repo: CrawlJobRepository for audit logging.
    """

    def __init__(
        self,
        client: YouTubeClient,
        channel_repo: ChannelRepository,
        job_repo: CrawlJobRepository,
    ) -> None:
        self._client = client
        self._channel_repo = channel_repo
        self._job_repo = job_repo

    def crawl(self, channel_ids: list[str]) -> ChannelCrawlResult:
        """Fetch and store metadata for the given channel IDs.

        Args:
            channel_ids: List of YouTube channel IDs to crawl.

        Returns:
            ChannelCrawlResult with counts of found/fetched/new/skipped.
        """
        result = ChannelCrawlResult(channel_ids_requested=list(channel_ids))
        result.found = len(channel_ids)

        if not channel_ids:
            logger.info("ChannelCrawler.crawl: empty channel_ids list — nothing to do")
            return result

        job_id = self._job_repo.create_job(job_type="channel", query=None)
        units_before = self._client.units_used

        try:
            # Step 1: Deduplicate — skip already-known channels
            existing_ids = self._channel_repo.get_existing_channel_ids()
            new_ids = [cid for cid in channel_ids if cid not in existing_ids]
            result.skipped += len(channel_ids) - len(new_ids)
            logger.info(
                "ChannelCrawler: %d new IDs (skipped %d already in DB)",
                len(new_ids),
                result.skipped,
            )

            if not new_ids:
                self._finalize_job(job_id, result, units_before)
                return result

            # Step 2: Batch fetch — 1 unit per 50 channels
            raw_items = self._client.get_channels_batch(new_ids)
            result.fetched = len(raw_items)

            # Step 3: Validate each item
            validated: list[dict[str, Any]] = []
            for item in raw_items:
                try:
                    clean = validate_channel(item)
                    validated.append(clean)
                except DataValidationError as exc:
                    logger.warning("Channel validation failed — skipping: %s", exc)
                    result.skipped += 1
                    result.errors.append(str(exc))

            # Step 4: Save to database
            result.new = self._channel_repo.save_channels(validated)
            logger.info(
                "ChannelCrawler done: found=%d fetched=%d new=%d skipped=%d",
                result.found,
                result.fetched,
                result.new,
                result.skipped,
            )

        except Exception as exc:
            logger.error("ChannelCrawler failed: %s", exc)
            result.errors.append(str(exc))
            result.api_units_used = self._client.units_used - units_before
            self._job_repo.fail_job(job_id, error_message=str(exc))
            raise

        self._finalize_job(job_id, result, units_before)
        return result

    def _finalize_job(
        self, job_id: int, result: ChannelCrawlResult, units_before: int
    ) -> None:
        result.api_units_used = self._client.units_used - units_before
        self._job_repo.complete_job(
            job_id=job_id,
            items_found=result.found,
            items_new=result.new,
            api_units_used=result.api_units_used,
        )
