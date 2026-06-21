"""Named SQL queries for YouTube Music Analytics.

All queries are parameterised strings intended for use with
SQLAlchemy ``text()`` or the session query API.  No raw f-strings.

Usage::

    from sqlalchemy import text
    from src.database.queries import TOP_TRENDING_VIDEOS

    rows = session.execute(
        text(TOP_TRENDING_VIDEOS),
        {"limit": 20},
    ).fetchall()
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Video queries
# ---------------------------------------------------------------------------

TOP_TRENDING_VIDEOS = """
    SELECT
        v.video_id,
        v.title,
        v.channel_id,
        v.view_count,
        v.like_count,
        v.comment_count,
        v.published_at,
        COALESCE(
            (SELECT vs.virality_score
             FROM video_snapshots vs
             WHERE vs.video_id = v.video_id
             ORDER BY vs.snapshot_at DESC
             LIMIT 1),
            0.0
        ) AS virality_score
    FROM videos v
    ORDER BY virality_score DESC
    LIMIT :limit
"""

VIDEOS_BY_CHANNEL = """
    SELECT *
    FROM videos
    WHERE channel_id = :channel_id
    ORDER BY published_at DESC
    LIMIT :limit
"""

RECENT_VIDEOS = """
    SELECT *
    FROM videos
    WHERE published_at >= :since
    ORDER BY published_at DESC
    LIMIT :limit
"""

VIDEO_COUNT = """
    SELECT COUNT(*) AS total
    FROM videos
"""

# ---------------------------------------------------------------------------
# Channel queries
# ---------------------------------------------------------------------------

TOP_CHANNELS_BY_SUBSCRIBERS = """
    SELECT *
    FROM channels
    ORDER BY subscriber_count DESC
    LIMIT :limit
"""

CHANNEL_GROWTH = """
    SELECT
        c.channel_id,
        c.title,
        c.subscriber_count,
        COUNT(v.video_id) AS video_count,
        SUM(v.view_count)  AS total_views
    FROM channels c
    LEFT JOIN videos v ON v.channel_id = c.channel_id
    GROUP BY c.channel_id, c.title, c.subscriber_count
    ORDER BY total_views DESC
    LIMIT :limit
"""

# ---------------------------------------------------------------------------
# Snapshot / time-series queries
# ---------------------------------------------------------------------------

LATEST_SNAPSHOTS_FOR_VIDEO = """
    SELECT *
    FROM video_snapshots
    WHERE video_id = :video_id
    ORDER BY snapshot_at DESC
    LIMIT :limit
"""

VIEW_VELOCITY_LAST_7D = """
    SELECT
        vs.video_id,
        v.title,
        MAX(vs.view_count) - MIN(vs.view_count) AS views_gained,
        COUNT(*) AS snapshot_count
    FROM video_snapshots vs
    JOIN videos v ON v.video_id = vs.video_id
    WHERE vs.snapshot_at >= :since
    GROUP BY vs.video_id, v.title
    HAVING snapshot_count >= 2
    ORDER BY views_gained DESC
    LIMIT :limit
"""

# ---------------------------------------------------------------------------
# Comment / sentiment queries
# ---------------------------------------------------------------------------

COMMENTS_FOR_VIDEO = """
    SELECT *
    FROM comments
    WHERE video_id = :video_id
    ORDER BY like_count DESC
    LIMIT :limit
"""

SENTIMENT_DISTRIBUTION = """
    SELECT
        sentiment_label,
        COUNT(*) AS count
    FROM comments
    WHERE sentiment_label IS NOT NULL
    GROUP BY sentiment_label
    ORDER BY count DESC
"""

POSITIVE_COMMENTS = """
    SELECT *
    FROM comments
    WHERE sentiment_label = 'positive'
    ORDER BY like_count DESC
    LIMIT :limit
"""

NEGATIVE_COMMENTS = """
    SELECT *
    FROM comments
    WHERE sentiment_label = 'negative'
    ORDER BY like_count DESC
    LIMIT :limit
"""

# ---------------------------------------------------------------------------
# Crawl job queries
# ---------------------------------------------------------------------------

RECENT_CRAWL_JOBS = """
    SELECT *
    FROM crawl_jobs
    ORDER BY started_at DESC
    LIMIT :limit
"""

CRAWL_JOB_STATS = """
    SELECT
        job_type,
        COUNT(*)                                   AS total_jobs,
        SUM(items_found)                           AS total_items_found,
        SUM(items_new)                             AS total_items_new,
        SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS succeeded,
        SUM(CASE WHEN status = 'failed'    THEN 1 ELSE 0 END) AS failed,
        SUM(api_units_used)                        AS total_api_units
    FROM crawl_jobs
    WHERE started_at >= :since
    GROUP BY job_type
"""

FAILED_CRAWL_JOBS = """
    SELECT *
    FROM crawl_jobs
    WHERE status = 'failed'
    ORDER BY started_at DESC
    LIMIT :limit
"""
