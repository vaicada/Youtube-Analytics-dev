"""ETL Validators — validate raw YouTube API response dicts.

All data from the YouTube API must pass through these validators before
any further ETL processing. Invalid records are rejected with a
DataValidationError (never silently skipped without logging).

Design:
- Each validate_*() function receives a raw API dict
- Returns a clean, normalized dict ready for the transformer
- Raises DataValidationError with detailed context on failure
- String statistics counts are coerced to int (YouTube API quirk)
- Missing optional fields use safe defaults (None or 0)

Usage:
    from src.etl.validators import validate_video, validate_channel, validate_comment

    try:
        clean = validate_video(raw_api_item)
    except DataValidationError as e:
        logger.warning("Skipping invalid video: %s", e)
"""

from __future__ import annotations

import logging
from typing import Any

from src.exceptions import DataValidationError

logger = logging.getLogger(__name__)

# YouTube API returns all counts as strings — must coerce to int
_MISSING_COUNT = 0


def _require(
    data: dict[str, Any], field: str, context: str = ""
) -> Any:  # noqa: ANN401
    """Extract a required field; raise DataValidationError if absent or empty."""
    value = data.get(field)
    if value is None or value == "":
        raise DataValidationError(
            field=field,
            value=value,
            reason=(
                f"required field is missing or empty"
                f"{' in ' + context if context else ''}"
            ),
        )
    return value


def _coerce_int(
    value: Any,  # noqa: ANN401
    field: str,
    default: int = _MISSING_COUNT,
) -> int:
    """Coerce a value to int, returning default if absent or non-numeric."""
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        logger.debug(
            "Could not coerce field '%s' value %r to int; using %d",
            field,
            value,
            default,
        )
        return default


def validate_video(item: dict[str, Any]) -> dict[str, Any]:
    """Validate a raw YouTube API video item.

    Args:
        item: Raw dict from videos().list() API response items array.

    Returns:
        Normalized dict with typed fields, ready for transformer.

    Raises:
        DataValidationError: If any required field is missing.
    """
    video_id = _require(item, "id", context="video item")
    snippet = _require(item, "snippet", context=f"video {video_id!r}")
    title = _require(snippet, "title", context=f"video {video_id!r} snippet")
    channel_id = _require(snippet, "channelId", context=f"video {video_id!r} snippet")

    statistics = item.get("statistics", {}) or {}
    content_details = item.get("contentDetails", {}) or {}

    return {
        "video_id": video_id,
        "title": title,
        "channel_id": channel_id,
        "published_at": snippet.get("publishedAt"),
        "view_count": _coerce_int(statistics.get("viewCount"), "viewCount"),
        "like_count": _coerce_int(statistics.get("likeCount"), "likeCount"),
        "comment_count": _coerce_int(statistics.get("commentCount"), "commentCount"),
        "duration": content_details.get("duration"),
        "tags": snippet.get("tags") or [],
        "category_id": _coerce_int(
            snippet.get("categoryId"),
            "categoryId",
            default=0,
        )
        or None,
        "language": snippet.get("defaultAudioLanguage"),
        "thumbnail_url": (snippet.get("thumbnails", {}).get("high", {}).get("url")),
    }


def validate_channel(item: dict[str, Any]) -> dict[str, Any]:
    """Validate a raw YouTube API channel item.

    Args:
        item: Raw dict from channels().list() API response items array.

    Returns:
        Normalized dict with typed fields, ready for transformer.

    Raises:
        DataValidationError: If any required field is missing.
    """
    channel_id = _require(item, "id", context="channel item")
    snippet = item.get("snippet", {}) or {}
    title = _require(snippet, "title", context=f"channel {channel_id!r} snippet")

    statistics = item.get("statistics", {}) or {}

    return {
        "channel_id": channel_id,
        "title": title,
        "country": snippet.get("country"),
        "description": snippet.get("description"),
        "subscriber_count": _coerce_int(
            statistics.get("subscriberCount"), "subscriberCount"
        ),
        "total_view_count": _coerce_int(statistics.get("viewCount"), "viewCount"),
        "video_count": _coerce_int(statistics.get("videoCount"), "videoCount"),
    }


def validate_comment(item: dict[str, Any]) -> dict[str, Any]:
    """Validate a raw YouTube API commentThread item.

    Args:
        item: Raw dict from commentThreads().list() API response items array.

    Returns:
        Normalized dict with typed fields, ready for transformer.

    Raises:
        DataValidationError: If required fields are missing or text is empty.
    """
    comment_id = _require(item, "id", context="comment thread item")
    snippet = _require(item, "snippet", context=f"comment thread {comment_id!r}")
    video_id = _require(snippet, "videoId", context=f"comment thread {comment_id!r}")

    top_comment = snippet.get("topLevelComment", {}).get("snippet", {})
    text = top_comment.get("textDisplay", "")

    if not text or not text.strip():
        raise DataValidationError(
            field="text",
            value=text,
            reason="comment text is empty or whitespace-only",
        )

    return {
        "comment_id": comment_id,
        "video_id": video_id,
        "author": top_comment.get("authorDisplayName"),
        "text": text.strip(),
        "like_count": _coerce_int(top_comment.get("likeCount"), "likeCount"),
        "published_at": top_comment.get("publishedAt"),
    }
