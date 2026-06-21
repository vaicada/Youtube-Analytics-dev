"""Pre-filter layer — reject irrelevant videos before ETL processing.

Filters are applied after getting raw API items but BEFORE validation and DB
insertion. This reduces wasted quota and keeps the database focused on music.

Design:
- Each filter function receives a validated dict (post-validate_video()) and
  returns True to KEEP the item, False to REJECT.
- VideoFilter composes multiple filters — all must pass for a video to proceed.
- Filters are configured from config.yaml (keywords, language, category).

Usage:
    from src.crawler.filters import VideoFilter, FilterConfig

    config = FilterConfig(
        required_categories={10},          # Music only
        allowed_languages={"vi", "en"},    # Vietnamese and English
        blocked_keywords={"gamble", "casino"},
    )
    filt = VideoFilter(config)

    kept = [v for v in validated_videos if filt.should_keep(v)]
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

# YouTube Music category ID
MUSIC_CATEGORY_ID = 10


@dataclass(frozen=True)
class FilterConfig:
    """Immutable configuration for the VideoFilter.

    Args:
        required_categories: Set of YouTube category IDs to keep.
                             Empty set = no category filtering.
        allowed_languages:   Set of BCP-47 language codes to keep.
                             Empty set = no language filtering.
        blocked_keywords:    If any keyword (case-insensitive) appears in the
                             title, the video is rejected.
        min_view_count:      Minimum view count to keep (0 = no minimum).
        min_duration_seconds: Minimum duration in seconds (0 = no minimum).
        max_duration_seconds: Maximum duration in seconds (0 = no maximum).
    """

    required_categories: frozenset[int] = field(
        default_factory=lambda: frozenset({MUSIC_CATEGORY_ID})
    )
    allowed_languages: frozenset[str] = field(default_factory=frozenset)
    blocked_keywords: frozenset[str] = field(default_factory=frozenset)
    min_view_count: int = 0
    min_duration_seconds: int = 0
    max_duration_seconds: int = 0


class VideoFilter:
    """Composable filter that decides whether a validated video dict should
    be kept for storage and analysis.

    All sub-filters must return True for a video to be kept.
    """

    def __init__(self, config: FilterConfig | None = None) -> None:
        self._config = config or FilterConfig()

    def should_keep(self, video: dict[str, Any]) -> bool:
        """Return True if the video passes all configured filters.

        Args:
            video: Validated video dict (output of validate_video()).

        Returns:
            True to keep, False to reject.
        """
        if not self._passes_category(video):
            logger.debug(
                "Rejected %r — category %s not in %s",
                video.get("video_id"),
                video.get("category_id"),
                self._config.required_categories,
            )
            return False

        if not self._passes_language(video):
            logger.debug(
                "Rejected %r — language %r not in allowed_languages",
                video.get("video_id"),
                video.get("language"),
            )
            return False

        if not self._passes_keyword(video):
            logger.debug(
                "Rejected %r — title contains blocked keyword",
                video.get("video_id"),
            )
            return False

        if not self._passes_view_count(video):
            logger.debug(
                "Rejected %r — view_count %d below minimum %d",
                video.get("video_id"),
                video.get("view_count", 0),
                self._config.min_view_count,
            )
            return False

        if not self._passes_duration(video):
            logger.debug(
                "Rejected %r — duration %s outside [%d, %d]",
                video.get("video_id"),
                video.get("duration_seconds"),
                self._config.min_duration_seconds,
                self._config.max_duration_seconds,
            )
            return False

        return True

    def filter_batch(self, videos: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Apply should_keep() to a list of videos, returning only kept ones.

        Args:
            videos: List of validated video dicts.

        Returns:
            Filtered list with rejected videos removed.
        """
        kept = [v for v in videos if self.should_keep(v)]
        rejected = len(videos) - len(kept)
        if rejected:
            logger.info(
                "filter_batch: kept %d / %d (rejected %d)",
                len(kept),
                len(videos),
                rejected,
            )
        return kept

    # ─── Private Sub-filters ───────────────────────────────────────────────────

    def _passes_category(self, video: dict[str, Any]) -> bool:
        """Keep if no category restriction, or video matches a required category."""
        if not self._config.required_categories:
            return True
        cat = video.get("category_id")
        return cat in self._config.required_categories

    def _passes_language(self, video: dict[str, Any]) -> bool:
        """Keep if no language restriction, or video matches an allowed language."""
        if not self._config.allowed_languages:
            return True
        lang = video.get("language")
        # Videos without language tag are kept (unknown language)
        if lang is None:
            return True
        return lang in self._config.allowed_languages

    def _passes_keyword(self, video: dict[str, Any]) -> bool:
        """Reject if title contains any blocked keyword (case-insensitive)."""
        if not self._config.blocked_keywords:
            return True
        title = (video.get("title") or "").lower()
        return not any(kw.lower() in title for kw in self._config.blocked_keywords)

    def _passes_view_count(self, video: dict[str, Any]) -> bool:
        """Reject if view_count is below the configured minimum."""
        if self._config.min_view_count <= 0:
            return True
        return (video.get("view_count") or 0) >= self._config.min_view_count

    def _passes_duration(self, video: dict[str, Any]) -> bool:
        """Reject if duration is outside [min, max] range (0 = no bound)."""
        duration = video.get("duration_seconds")
        if duration is None:
            return True  # unknown duration — keep

        min_sec = self._config.min_duration_seconds
        if min_sec > 0 and duration < min_sec:
            return False
        return not (
            self._config.max_duration_seconds > 0
            and duration > self._config.max_duration_seconds
        )
