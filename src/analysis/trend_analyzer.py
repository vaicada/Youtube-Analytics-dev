"""Trend analysis module for YouTube Music Analytics.

Provides pure functions (no DB access) for:
- View velocity: views gained per day between snapshots
- Top trending: videos sorted by virality_score
- Emerging artists: channels with highest subscriber growth rate
- Best posting hours: hours of day with highest average view_count

All functions accept plain dicts/lists so they are easy to test and
can be called with data fetched from any source (DB, API, fixtures).

Usage:
    from src.analysis.trend_analyzer import top_trending, TrendAnalyzer

    trending = top_trending(videos, top_n=20)
    summary  = TrendAnalyzer().summary(videos)
"""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import UTC, datetime
from statistics import mean
from typing import Any

logger = logging.getLogger(__name__)

_DEFAULT_TOP_N = 10


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------


def _parse_dt(value: str | datetime | None) -> datetime | None:
    """Parse ISO-8601 string or pass through datetime; return None if absent."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _days_between(a: datetime, b: datetime) -> float:
    """Return absolute number of days between two datetimes (float)."""
    delta = abs((b - a).total_seconds())
    return delta / 86_400.0


# ---------------------------------------------------------------------------
# Public pure functions
# ---------------------------------------------------------------------------


def compute_view_velocity(
    snapshots: list[dict[str, Any]],
    *,
    video_id: str,
) -> float:
    """Compute average daily view growth for a single video.

    Args:
        snapshots: List of snapshot dicts with keys:
            ``video_id``, ``view_count``, ``snapshot_at`` (ISO-8601 string).
        video_id: The video to compute velocity for.

    Returns:
        Views per day (float). 0.0 if fewer than 2 snapshots exist.
    """
    relevant = [s for s in snapshots if s.get("video_id") == video_id]
    if len(relevant) < 2:
        return 0.0

    # Sort by snapshot_at ascending
    _dt_min = datetime.min.replace(tzinfo=UTC)
    sorted_snaps = sorted(
        relevant,
        key=lambda s: _parse_dt(s.get("snapshot_at")) or _dt_min,
    )

    oldest = sorted_snaps[0]
    newest = sorted_snaps[-1]

    dt_oldest = _parse_dt(oldest.get("snapshot_at"))
    dt_newest = _parse_dt(newest.get("snapshot_at"))

    if dt_oldest is None or dt_newest is None:
        return 0.0

    days = _days_between(dt_oldest, dt_newest)
    if days == 0.0:
        return 0.0

    oldest_views = int(oldest.get("view_count", 0) or 0)
    newest_views = int(newest.get("view_count", 0) or 0)
    view_delta = newest_views - oldest_views
    return float(view_delta) / days


def top_trending(
    videos: list[dict[str, Any]],
    top_n: int = _DEFAULT_TOP_N,
) -> list[dict[str, Any]]:
    """Return top-N trending videos sorted by virality_score descending.

    Args:
        videos: List of video dicts with a ``virality_score`` field.
        top_n: Maximum number of videos to return.

    Returns:
        Sorted list of up to *top_n* video dicts.
    """
    if not videos:
        return []
    return sorted(
        videos,
        key=lambda v: v.get("virality_score", 0.0) or 0.0,
        reverse=True,
    )[:top_n]


def detect_emerging_artists(
    channel_snapshots: list[dict[str, Any]],
    top_n: int = _DEFAULT_TOP_N,
) -> list[dict[str, Any]]:
    """Detect channels with the highest subscriber growth rate.

    Growth rate is computed as:
        (latest_subscribers - earliest_subscribers) / earliest_subscribers * 100

    Channels with fewer than 2 snapshots are excluded.

    Args:
        channel_snapshots: List of snapshot dicts with keys:
            ``channel_id``, ``subscriber_count``, ``snapshot_at``.
        top_n: Maximum number of results.

    Returns:
        List of dicts with keys: ``channel_id``, ``growth_rate_pct``,
        ``subscribers_start``, ``subscribers_end``.
        Sorted by ``growth_rate_pct`` descending.
    """
    if not channel_snapshots:
        return []

    # Group snapshots per channel
    by_channel: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for snap in channel_snapshots:
        cid = snap.get("channel_id")
        if cid:
            by_channel[cid].append(snap)

    results: list[dict[str, Any]] = []
    for channel_id, snaps in by_channel.items():
        if len(snaps) < 2:
            continue

        _dt_min = datetime.min.replace(tzinfo=UTC)
        sorted_snaps = sorted(
            snaps,
            key=lambda s: _parse_dt(s.get("snapshot_at")) or _dt_min,
        )
        start_subs = sorted_snaps[0].get("subscriber_count", 0)
        end_subs = sorted_snaps[-1].get("subscriber_count", 0)

        if start_subs <= 0:
            continue

        growth_pct = (end_subs - start_subs) / start_subs * 100.0
        results.append(
            {
                "channel_id": channel_id,
                "growth_rate_pct": round(growth_pct, 4),
                "subscribers_start": start_subs,
                "subscribers_end": end_subs,
            }
        )

    return sorted(results, key=lambda r: r["growth_rate_pct"], reverse=True)[:top_n]


def best_posting_hours(
    videos: list[dict[str, Any]],
    top_n: int = _DEFAULT_TOP_N,
) -> list[dict[str, Any]]:
    """Identify hours of day associated with the highest average view counts.

    Args:
        videos: List of video dicts with ``published_at`` (ISO-8601) and
            ``view_count`` keys.
        top_n: Maximum number of hours to return.

    Returns:
        List of dicts with keys: ``hour`` (0-23), ``avg_view_count``,
        ``video_count``. Sorted by ``avg_view_count`` descending.
    """
    if not videos:
        return []

    # Accumulate view counts per hour
    hour_views: dict[int, list[int]] = defaultdict(list)
    for v in videos:
        dt = _parse_dt(v.get("published_at"))
        if dt is None:
            continue
        hour_views[dt.hour].append(v.get("view_count", 0))

    if not hour_views:
        return []

    stats = [
        {
            "hour": hour,
            "avg_view_count": round(mean(views), 2),
            "video_count": len(views),
        }
        for hour, views in hour_views.items()
    ]
    return sorted(stats, key=lambda s: s["avg_view_count"], reverse=True)[:top_n]


# ---------------------------------------------------------------------------
# TrendAnalyzer class — convenience wrapper
# ---------------------------------------------------------------------------


class TrendAnalyzer:
    """High-level trend analysis facade.

    Wraps the pure functions above into a single cohesive API.
    Operates on plain dicts so it can be used with any data source.
    """

    def __init__(self, top_n: int = _DEFAULT_TOP_N) -> None:
        self._top_n = top_n

    def summary(self, videos: list[dict[str, Any]]) -> dict[str, Any]:
        """Generate a trend summary for a list of videos.

        Args:
            videos: List of video dicts with at minimum ``virality_score``.

        Returns:
            Dict with keys:
                - ``total_videos``: int
                - ``avg_virality_score``: float
                - ``top_trending``: list of top-N video dicts
        """
        if not videos:
            return {
                "total_videos": 0,
                "avg_virality_score": 0.0,
                "top_trending": [],
            }

        scores = [v.get("virality_score", 0.0) or 0.0 for v in videos]
        avg_score = round(mean(scores), 4) if scores else 0.0

        logger.info(
            "TrendAnalyzer.summary: %d videos, avg_virality=%.2f",
            len(videos),
            avg_score,
        )

        return {
            "total_videos": len(videos),
            "avg_virality_score": avg_score,
            "top_trending": top_trending(videos, top_n=self._top_n),
        }
