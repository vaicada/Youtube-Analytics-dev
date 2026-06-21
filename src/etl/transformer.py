"""ETL Transformer — cleans and normalizes extracted video/channel data.

Responsibilities:
- Strip/normalize text fields (whitespace, Unicode)
- Detect and cap outlier view counts
- Compute age in days from published_at
- Normalize tags to lowercase, deduplicated list
- Return new dicts — never mutates input (immutability principle)
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime
from typing import Any

logger = logging.getLogger(__name__)

# Cap counts above this to flag potential API anomalies (not clip, just flag)
_MAX_REALISTIC_VIEWS = 10_000_000_000
_MAX_REALISTIC_LIKES = 500_000_000


def transform_video(video: dict[str, Any]) -> dict[str, Any]:
    """Clean and normalize an extracted video dict.

    Args:
        video: Extracted video dict from extractor.extract_video().

    Returns:
        New dict with cleaned, normalized values. Input is not mutated.
    """
    transformed = dict(video)  # shallow copy — never mutate input

    # Normalize title
    transformed["title"] = _clean_text(video.get("title", ""))

    # Normalize tags
    raw_tags = video.get("tags") or []
    if isinstance(raw_tags, list):
        transformed["tags"] = _normalize_tags(raw_tags)
    else:
        transformed["tags"] = []

    # Flag outlier counts
    view_count = video.get("view_count", 0)
    if view_count > _MAX_REALISTIC_VIEWS:
        logger.warning(
            "Suspiciously high view_count=%d for video_id=%s",
            view_count,
            video.get("video_id"),
        )

    # Add computed age_days (None if published_at is missing)
    transformed["age_days"] = _compute_age_days(video.get("published_at"))

    return transformed


def transform_channel(channel: dict[str, Any]) -> dict[str, Any]:
    """Clean and normalize an extracted channel dict.

    Args:
        channel: Extracted channel dict from extractor.extract_channel().

    Returns:
        New dict with cleaned values.
    """
    transformed = dict(channel)
    transformed["title"] = _clean_text(channel.get("title", ""))
    if channel.get("description"):
        transformed["description"] = _clean_text(channel["description"])
    return transformed


# ─── Internal Helpers ──────────────────────────────────────────────────────────


def _clean_text(text: str) -> str:
    """Strip leading/trailing whitespace and collapse internal whitespace."""
    return re.sub(r"\s+", " ", text.strip())


def _normalize_tags(tags: list[str]) -> list[str]:
    """Lowercase, strip, deduplicate, and sort tags."""
    seen: set[str] = set()
    result: list[str] = []
    for tag in tags:
        cleaned = tag.strip().lower()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return sorted(result)


def _compute_age_days(published_at: str | None) -> int | None:
    """Compute number of days between published_at and now (UTC).

    Args:
        published_at: ISO 8601 string (e.g. "2024-01-15T10:00:00Z") or None.

    Returns:
        Days since publication as non-negative int, or None if unparseable.
    """
    if not published_at:
        return None
    try:
        dt = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        delta = datetime.now(tz=UTC) - dt
        return max(0, delta.days)
    except (ValueError, TypeError) as exc:
        logger.debug("Could not parse published_at=%r: %s", published_at, exc)
        return None
