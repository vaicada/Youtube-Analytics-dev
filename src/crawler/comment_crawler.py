"""Comment Crawler — fetch and store top-level YouTube comments per video.

Flow:
    1. Accept a list of video_ids to fetch comments for
    2. commentThreads.list (1 unit per request, max 100 results)
    3. Validate each comment thread via validate_comment()
    4. Save new comments via CommentRepository

Cost note:
    1 unit per video for first page (≤100 comments).
    Each additional page costs another unit — this crawler fetches 1 page only
    to keep costs predictable.

Usage:
    from src.crawler.comment_crawler import CommentCrawler

    crawler = CommentCrawler(
        client=youtube_client,
        comment_repo=comment_repo,
        job_repo=job_repo,
    )
    result = crawler.crawl(video_ids=["id1", "id2"], max_comments_per_video=100)
    print(f"New comments: {result.new}")
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from googleapiclient.errors import HttpError

from src.crawler.youtube_client import YouTubeClient
from src.database.repository import CommentRepository, CrawlJobRepository
from src.etl.validators import validate_comment
from src.exceptions import DataValidationError

logger = logging.getLogger(__name__)

# YouTube API returns error 403 with "commentsDisabled" when comments are off
_COMMENTS_DISABLED_REASON = "commentsDisabled"


@dataclass
class CommentCrawlResult:
    """Summary of a completed comment crawl run."""

    video_ids_requested: list[str] = field(default_factory=list)
    videos_processed: int = 0  # Videos we actually fetched comments for
    videos_skipped: int = 0  # Videos with disabled comments or errors
    new: int = 0  # New comment records inserted
    skipped: int = 0  # Duplicate or invalid comments
    api_units_used: int = 0
    errors: list[str] = field(default_factory=list)


class CommentCrawler:
    """Crawls top-level comments for a batch of video IDs.

    One request per video (1 unit each). Videos with disabled comments
    are gracefully skipped without raising an exception.

    Args:
        client: YouTubeClient instance (manages quota + retry).
        comment_repo: CommentRepository for storage.
        job_repo: CrawlJobRepository for audit logging.
    """

    def __init__(
        self,
        client: YouTubeClient,
        comment_repo: CommentRepository,
        job_repo: CrawlJobRepository,
    ) -> None:
        self._client = client
        self._comment_repo = comment_repo
        self._job_repo = job_repo

    def crawl(
        self,
        video_ids: list[str],
        max_comments_per_video: int = 100,
    ) -> CommentCrawlResult:
        """Fetch and store top-level comments for the given video IDs.

        Args:
            video_ids: List of YouTube video IDs.
            max_comments_per_video: Max comments to fetch per video (≤100).

        Returns:
            CommentCrawlResult with counts of processed/new/skipped.
        """
        result = CommentCrawlResult(video_ids_requested=list(video_ids))

        if not video_ids:
            logger.info("CommentCrawler.crawl: empty video_ids list — nothing to do")
            return result

        job_id = self._job_repo.create_job(job_type="comment", query=None)
        units_before = self._client.units_used

        try:
            for video_id in video_ids:
                self._crawl_single_video(
                    video_id=video_id,
                    result=result,
                    max_comments=max_comments_per_video,
                )

            logger.info(
                "CommentCrawler done: processed=%d skipped=%d new=%d",
                result.videos_processed,
                result.videos_skipped,
                result.new,
            )

        except Exception as exc:
            logger.error("CommentCrawler failed: %s", exc)
            result.errors.append(str(exc))
            result.api_units_used = self._client.units_used - units_before
            self._job_repo.fail_job(job_id, error_message=str(exc))
            raise

        self._finalize_job(job_id, result, units_before)
        return result

    def _crawl_single_video(
        self,
        video_id: str,
        result: CommentCrawlResult,
        max_comments: int,
    ) -> None:
        """Fetch and store comments for a single video. Updates result in-place."""
        try:
            raw_items = self._client.get_comments(
                video_id=video_id, max_results=max_comments
            )
        except HttpError as exc:
            # 403 with commentsDisabled is expected — skip silently
            if exc.resp.status == 403 and _COMMENTS_DISABLED_REASON in str(exc):
                logger.info("Comments disabled for video %r — skipping", video_id)
                result.videos_skipped += 1
                return
            # Other HTTP errors — log and skip this video, don't abort batch
            logger.warning(
                "HTTP %d fetching comments for %r — skipping: %s",
                exc.resp.status,
                video_id,
                exc,
            )
            result.videos_skipped += 1
            result.errors.append(f"{video_id}: {exc}")
            return

        result.videos_processed += 1

        validated = []
        for item in raw_items:
            try:
                clean = validate_comment(item)
                validated.append(clean)
            except DataValidationError as exc:
                logger.debug("Comment validation failed — skipping: %s", exc)
                result.skipped += 1

        if validated:
            new_count = self._comment_repo.save_comments(validated)
            result.new += new_count
            result.skipped += len(validated) - new_count  # duplicates

    def _finalize_job(
        self, job_id: int, result: CommentCrawlResult, units_before: int
    ) -> None:
        result.api_units_used = self._client.units_used - units_before
        self._job_repo.complete_job(
            job_id=job_id,
            items_found=result.videos_processed,
            items_new=result.new,
            api_units_used=result.api_units_used,
        )
