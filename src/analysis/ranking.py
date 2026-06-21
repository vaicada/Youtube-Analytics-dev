"""Ranking module — top-N video rankings per metric.

All functions are pure (no DB access) — they operate on lists of dicts
and return sorted results. DB access is handled by the repository layer.

Available rankings:
- rank_by_views   : Sort by view_count descending
- rank_by_virality: Sort by virality_score descending
- rank_by_engagement: Sort by like_rate (likes/views) descending
- top_n           : Generic top-N helper for any numeric field
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_DEFAULT_TOP_N = 10


def rank_by_views(
    videos: list[dict[str, Any]],
    top_n: int = _DEFAULT_TOP_N,
) -> list[dict[str, Any]]:
    """Return top-N videos sorted by view_count descending.

    Args:
        videos: List of video dicts with at least a "view_count" key.
        top_n: Maximum number of results to return.

    Returns:
        Sorted list of up to top_n video dicts.
    """
    if not videos:
        return []
    return sorted(videos, key=lambda v: v.get("view_count", 0), reverse=True)[:top_n]


def rank_by_virality(
    videos: list[dict[str, Any]],
    top_n: int = _DEFAULT_TOP_N,
) -> list[dict[str, Any]]:
    """Return top-N videos sorted by virality_score descending.

    Args:
        videos: List of video dicts with a "virality_score" key.
        top_n: Maximum number of results to return.

    Returns:
        Sorted list of up to top_n video dicts.
    """
    if not videos:
        return []
    return sorted(
        videos,
        key=lambda v: v.get("virality_score", 0.0) or 0.0,
        reverse=True,
    )[:top_n]


def rank_by_engagement(
    videos: list[dict[str, Any]],
    top_n: int = _DEFAULT_TOP_N,
) -> list[dict[str, Any]]:
    """Return top-N videos sorted by engagement rate (likes / views).

    Engagement rate = like_count / view_count (0 if view_count is 0).

    Args:
        videos: List of video dicts with "like_count" and "view_count".
        top_n: Maximum number of results to return.

    Returns:
        Sorted list of up to top_n video dicts, each with "engagement_rate" added.
    """
    if not videos:
        return []

    def _engagement_rate(v: dict[str, Any]) -> float:
        views = v.get("view_count", 0)
        likes = v.get("like_count", 0)
        return likes / views if views > 0 else 0.0

    enriched = [{**v, "engagement_rate": _engagement_rate(v)} for v in videos]
    return sorted(enriched, key=lambda v: v["engagement_rate"], reverse=True)[:top_n]


def top_n(
    videos: list[dict[str, Any]],
    field: str,
    n: int = _DEFAULT_TOP_N,
    ascending: bool = False,
) -> list[dict[str, Any]]:
    """Generic top-N ranking for any numeric field.

    Args:
        videos: List of video dicts.
        field: Name of the numeric field to sort by.
        n: Number of results to return.
        ascending: If True, return bottom-N instead.

    Returns:
        Sorted list of up to n video dicts.

    Raises:
        ValueError: If n is not positive.
    """
    if n <= 0:
        raise ValueError(f"n must be a positive integer, got {n}")
    if not videos:
        return []
    return sorted(videos, key=lambda v: v.get(field, 0) or 0, reverse=not ascending)[:n]
