"""ETL Extractor — maps raw YouTube API response items to clean typed dicts.

Responsibility: field mapping only. Schema validation is handled upstream
by validators.py. The extractor trusts that required fields already exist.

Three public functions:
- extract_video(item)   : videos.list item → clean dict
- extract_channel(item) : channels.list item → clean dict
- extract_comment(item) : commentThreads.list item → clean dict

Internal helper:
- _parse_duration_seconds(iso_str) : "PT4M53S" → 293
"""

from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

# ISO 8601 duration regex: captures H, M, S components
_DURATION_RE = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", re.IGNORECASE)


def _parse_duration_seconds(iso_str: str | None) -> int | None:
    """Parse an ISO 8601 duration string to total seconds.

    Args:
        iso_str: e.g. "PT4M53S", "PT1H2M3S", "PT30S"

    Returns:
        Total seconds as int, or None if input is empty/None.
    """
    if not iso_str:
        return None
    match = _DURATION_RE.match(iso_str)
    if not match:
        logger.debug("Could not parse duration: %r", iso_str)
        return None
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


def extract_video(item: dict[str, Any]) -> dict[str, Any]:
    """Extract and normalize a raw videos.list API item.

    Args:
        item: Raw dict from YouTube videos.list response["items"][n].

    Returns:
        Clean dict with standardized field names and Python types.
    """
    snippet = item.get("snippet", {})
    stats = item.get("statistics", {})
    details = item.get("contentDetails", {})

    thumbnails = snippet.get("thumbnails", {})
    thumbnail_url: str | None = (
        thumbnails.get("maxres", {}).get("url")
        or thumbnails.get("high", {}).get("url")
        or thumbnails.get("medium", {}).get("url")
        or thumbnails.get("default", {}).get("url")
    )

    return {
        "video_id": item["id"],
        "title": snippet.get("title", ""),
        "channel_id": snippet.get("channelId"),
        "published_at": snippet.get("publishedAt"),
        "view_count": _to_int(stats.get("viewCount"), 0),
        "like_count": _to_int(stats.get("likeCount"), 0),
        "comment_count": _to_int(stats.get("commentCount"), 0),
        "duration_seconds": _parse_duration_seconds(details.get("duration")),
        "tags": snippet.get("tags") or [],
        "category_id": _to_int(snippet.get("categoryId"), None),
        "language": snippet.get("defaultAudioLanguage"),
        "thumbnail_url": thumbnail_url,
    }


def extract_channel(item: dict[str, Any]) -> dict[str, Any]:
    """Extract and normalize a raw channels.list API item.

    Args:
        item: Raw dict from YouTube channels.list response["items"][n].

    Returns:
        Clean dict with standardized field names and Python types.
    """
    snippet = item.get("snippet", {})
    stats = item.get("statistics", {})

    return {
        "channel_id": item["id"],
        "title": snippet.get("title", ""),
        "description": snippet.get("description"),
        "country": snippet.get("country"),
        "subscriber_count": _to_int(stats.get("subscriberCount"), 0),
        "total_view_count": _to_int(stats.get("viewCount"), 0),
        "video_count": _to_int(stats.get("videoCount"), 0),
    }


def extract_comment(item: dict[str, Any]) -> dict[str, Any]:
    """Extract and normalize a raw commentThreads.list API item.

    Args:
        item: Raw dict from YouTube commentThreads.list response["items"][n].

    Returns:
        Clean dict with standardized field names and Python types.
    """
    top = item.get("snippet", {}).get("topLevelComment", {})
    snippet = top.get("snippet", {})

    return {
        "comment_id": item["id"],
        "video_id": item.get("snippet", {}).get("videoId", ""),
        "author": snippet.get("authorDisplayName"),
        "text": snippet.get("textDisplay", ""),
        "like_count": _to_int(snippet.get("likeCount"), 0),
        "published_at": snippet.get("publishedAt"),
    }


def _to_int(value: Any, default: int | None) -> int | None:  # noqa: ANN401
    """Safely convert a value to int, returning default on failure."""
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        return default
