"""ETL Loader — orchestrates extract → transform → validate → save pipeline.

Loader connects all ETL components:
1. extract_video/channel/comment (extractor.py) → raw_item → clean dict
2. transform_video/channel (transformer.py)     → clean dict → normalized dict
3. validate_video/channel/comment (validators.py) → validated dict
4. repository.save_*(validated_list)            → DB upsert

Usage:
    from src.etl.loader import ETLLoader

    loader = ETLLoader(video_repo=video_repo, channel_repo=channel_repo)
    stats = loader.load_videos(raw_api_items)
    print(f"Loaded {stats['new']} new videos, {stats['skipped']} skipped")
"""

from __future__ import annotations

import logging
from typing import Any

from src.database.repository import ChannelRepository, VideoRepository
from src.etl.extractor import extract_channel, extract_video
from src.etl.transformer import transform_channel, transform_video
from src.etl.validators import validate_channel, validate_video
from src.exceptions import DataValidationError

logger = logging.getLogger(__name__)


class ETLLoader:
    """Orchestrates the full ETL pipeline for video and channel data.

    Args:
        video_repo: VideoRepository for deduplication and storage.
        channel_repo: ChannelRepository for channel storage.
    """

    def __init__(
        self,
        video_repo: VideoRepository,
        channel_repo: ChannelRepository,
    ) -> None:
        self._video_repo = video_repo
        self._channel_repo = channel_repo

    def load_videos(self, raw_items: list[dict[str, Any]]) -> dict[str, int]:
        """Run the ETL pipeline for a batch of raw videos.list API items.

        Args:
            raw_items: List of raw dicts from YouTube videos.list response["items"].

        Returns:
            Stats dict: {"total": int, "new": int, "skipped": int, "errors": int}
        """
        stats = {"total": len(raw_items), "new": 0, "skipped": 0, "errors": 0}
        validated: list[dict[str, Any]] = []

        for item in raw_items:
            try:
                extracted = extract_video(item)
                transformed = transform_video(extracted)
                clean = validate_video(self._to_api_format(transformed))
                validated.append(clean)
            except (DataValidationError, KeyError, TypeError) as exc:
                logger.warning("Skipping video %s: %s", item.get("id"), exc)
                stats["errors"] += 1
                stats["skipped"] += 1
                continue

        if validated:
            new_count = self._video_repo.save_videos(validated)
            stats["new"] = new_count
            stats["skipped"] += len(validated) - new_count

        logger.info(
            "load_videos: total=%d new=%d skipped=%d errors=%d",
            stats["total"],
            stats["new"],
            stats["skipped"],
            stats["errors"],
        )
        return stats

    def load_channels(self, raw_items: list[dict[str, Any]]) -> dict[str, int]:
        """Run the ETL pipeline for a batch of raw channels.list API items.

        Args:
            raw_items: List of raw dicts from YouTube channels.list response["items"].

        Returns:
            Stats dict: {"total", "new", "skipped", "errors"}
        """
        stats = {"total": len(raw_items), "new": 0, "skipped": 0, "errors": 0}
        validated: list[dict[str, Any]] = []

        for item in raw_items:
            try:
                extracted = extract_channel(item)
                transformed = transform_channel(extracted)
                clean = validate_channel(self._channel_to_api_format(transformed))
                validated.append(clean)
            except (DataValidationError, KeyError, TypeError) as exc:
                logger.warning("Skipping channel %s: %s", item.get("id"), exc)
                stats["errors"] += 1
                stats["skipped"] += 1
                continue

        if validated:
            new_count = self._channel_repo.save_channels(validated)
            stats["new"] = new_count
            stats["skipped"] += len(validated) - new_count

        return stats

    # ─── Format Converters ─────────────────────────────────────────────────────

    @staticmethod
    def _to_api_format(video: dict[str, Any]) -> dict[str, Any]:
        """Convert extracted/transformed video dict to the format
        expected by validators.

        The validator expects a raw API-style dict
        (with snippet/statistics/contentDetails).
        We reconstruct this minimally from the flat extracted dict.
        """
        tags = video.get("tags") or []
        return {
            "id": video["video_id"],
            "snippet": {
                "title": video.get("title", ""),
                "channelId": video.get("channel_id", ""),
                "publishedAt": video.get("published_at"),
                "tags": tags,
                "defaultAudioLanguage": video.get("language"),
                "thumbnails": (
                    {"high": {"url": video.get("thumbnail_url")}}
                    if video.get("thumbnail_url")
                    else {}
                ),
                "categoryId": (
                    str(video["category_id"]) if video.get("category_id") else None
                ),
            },
            "statistics": {
                "viewCount": str(video.get("view_count", 0)),
                "likeCount": str(video.get("like_count", 0)),
                "commentCount": str(video.get("comment_count", 0)),
            },
            "contentDetails": {
                "duration": (
                    f"PT{video.get('duration_seconds', 0)}S"
                    if video.get("duration_seconds") is not None
                    else "PT0S"
                ),
            },
        }

    @staticmethod
    def _channel_to_api_format(channel: dict[str, Any]) -> dict[str, Any]:
        """Convert extracted channel dict to the format expected by validate_channel."""
        return {
            "id": channel["channel_id"],
            "snippet": {
                "title": channel.get("title", ""),
                "country": channel.get("country"),
                "description": channel.get("description"),
            },
            "statistics": {
                "subscriberCount": str(channel.get("subscriber_count", 0)),
                "viewCount": str(channel.get("total_view_count", 0)),
                "videoCount": str(channel.get("video_count", 0)),
            },
        }
