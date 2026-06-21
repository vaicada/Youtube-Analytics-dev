"""Repository pattern — abstract data access for YouTube Music Analytics.

All database operations go through these repositories, never via raw sessions
in business logic. This enables:
- Easy testing with in-memory SQLite
- Storage backend swapping (SQLite → PostgreSQL)
- Deduplication logic in one place

Usage:
    from src.database.repository import VideoRepository, ChannelRepository

    repo = VideoRepository(session_factory)
    saved = repo.save_videos(validated_video_list)
    existing_ids = repo.get_existing_video_ids()
"""

from __future__ import annotations

import json
import logging
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from src.database.models import Channel, Comment, CrawlJob, Video, VideoSnapshot
from src.exceptions import RecordNotFoundError


def _parse_dt(value: str | datetime | None) -> datetime | None:
    """Parse an ISO 8601 string or pass through a datetime; return None if absent."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    # Handle 'Z' suffix (Python < 3.11 doesn't support it in fromisoformat)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(tz=UTC)


@contextmanager
def _managed_session(session_factory: sessionmaker) -> Generator[Session, None, None]:
    """Context manager for repository session lifecycle."""
    session: Session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


class VideoRepository:
    """Data access layer for videos table."""

    def __init__(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def save_videos(self, videos: list[dict[str, Any]]) -> int:
        """Batch upsert videos with deduplication.

        Returns:
            Number of NEW records inserted (not counting updates).
        """
        if not videos:
            return 0

        with _managed_session(self._session_factory) as session:
            existing_ids = self._get_existing_ids(session)
            new_videos = [v for v in videos if v.get("video_id") not in existing_ids]

            now = _utcnow()
            for v in new_videos:
                tags = v.get("tags", [])
                video = Video(
                    video_id=v["video_id"],
                    title=v["title"],
                    channel_id=v.get("channel_id"),
                    published_at=_parse_dt(v.get("published_at")),
                    view_count=v.get("view_count", 0),
                    like_count=v.get("like_count", 0),
                    comment_count=v.get("comment_count", 0),
                    duration_seconds=v.get("duration_seconds"),
                    tags=(
                        json.dumps(tags, ensure_ascii=False)
                        if isinstance(tags, list)
                        else tags
                    ),
                    category_id=v.get("category_id"),
                    language=v.get("language"),
                    thumbnail_url=v.get("thumbnail_url"),
                    crawled_at=now,
                )
                session.add(video)

            logger.info(
                "save_videos: %d total, %d new, %d skipped (duplicates)",
                len(videos),
                len(new_videos),
                len(videos) - len(new_videos),
            )
            return len(new_videos)

    def get_existing_video_ids(self) -> set[str]:
        """Return set of all video_ids in the database (for deduplication)."""
        with _managed_session(self._session_factory) as session:
            return self._get_existing_ids(session)

    def _get_existing_ids(self, session: Session) -> set[str]:
        rows = session.query(Video.video_id).all()
        return {row[0] for row in rows}

    def get_video_by_id(self, video_id: str) -> Video | None:
        """Fetch a single video by its YouTube ID."""
        with _managed_session(self._session_factory) as session:
            return session.get(Video, video_id)

    def get_videos_by_channel(self, channel_id: str) -> list[Video]:
        """Fetch all videos belonging to a channel."""
        with _managed_session(self._session_factory) as session:
            return session.query(Video).filter_by(channel_id=channel_id).all()

    def count(self) -> int:
        """Return total number of videos in the database."""
        with _managed_session(self._session_factory) as session:
            return session.query(Video).count()


class ChannelRepository:
    """Data access layer for channels table."""

    def __init__(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def save_channels(self, channels: list[dict[str, Any]]) -> int:
        """Batch upsert channels with deduplication."""
        if not channels:
            return 0

        with _managed_session(self._session_factory) as session:
            existing_ids = self._get_existing_ids(session)
            new_channels = [
                c for c in channels if c.get("channel_id") not in existing_ids
            ]

            now = _utcnow()
            for c in new_channels:
                channel = Channel(
                    channel_id=c["channel_id"],
                    title=c["title"],
                    subscriber_count=c.get("subscriber_count", 0),
                    total_view_count=c.get("total_view_count", 0),
                    video_count=c.get("video_count", 0),
                    country=c.get("country"),
                    description=c.get("description"),
                    crawled_at=now,
                )
                session.add(channel)

            logger.info(
                "save_channels: %d total, %d new, %d skipped",
                len(channels),
                len(new_channels),
                len(channels) - len(new_channels),
            )
            return len(new_channels)

    def get_existing_channel_ids(self) -> set[str]:
        """Return set of all channel_ids in the database."""
        with _managed_session(self._session_factory) as session:
            return self._get_existing_ids(session)

    def _get_existing_ids(self, session: Session) -> set[str]:
        rows = session.query(Channel.channel_id).all()
        return {row[0] for row in rows}

    def get_channel_by_id(self, channel_id: str) -> Channel | None:
        """Fetch a single channel by its YouTube ID."""
        with _managed_session(self._session_factory) as session:
            return session.get(Channel, channel_id)

    def count(self) -> int:
        """Return total number of channels in the database."""
        with _managed_session(self._session_factory) as session:
            return session.query(Channel).count()


class CommentRepository:
    """Data access layer for comments table."""

    def __init__(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def save_comments(self, comments: list[dict[str, Any]]) -> int:
        """Insert new comments (comments are immutable, no upsert needed)."""
        if not comments:
            return 0

        with _managed_session(self._session_factory) as session:
            existing_ids: set[str] = {
                row[0] for row in session.query(Comment.comment_id).all()
            }
            new_comments = [
                c for c in comments if c.get("comment_id") not in existing_ids
            ]
            now = _utcnow()
            for c in new_comments:
                comment = Comment(
                    comment_id=c["comment_id"],
                    video_id=c["video_id"],
                    author=c.get("author"),
                    text=c["text"],
                    like_count=c.get("like_count", 0),
                    published_at=_parse_dt(c.get("published_at")),
                    crawled_at=now,
                )
                session.add(comment)

            return len(new_comments)

    def count_by_video(self, video_id: str) -> int:
        """Return number of comments for a specific video."""
        with _managed_session(self._session_factory) as session:
            return session.query(Comment).filter_by(video_id=video_id).count()


class CrawlJobRepository:
    """Data access layer for crawl_jobs audit log."""

    def __init__(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def create_job(self, job_type: str, query: str | None = None) -> int:
        """Create a new crawl job record. Returns the job_id."""
        with _managed_session(self._session_factory) as session:
            job = CrawlJob(
                job_type=job_type,
                query=query,
                status="running",
                started_at=_utcnow(),
            )
            session.add(job)
            session.flush()  # populate job_id before commit
            job_id = job.job_id
        return job_id

    def complete_job(
        self,
        job_id: int,
        items_found: int,
        items_new: int,
        api_units_used: int,
    ) -> None:
        """Mark a crawl job as completed with results."""
        with _managed_session(self._session_factory) as session:
            job = session.get(CrawlJob, job_id)
            if job is None:
                raise RecordNotFoundError(str(job_id))
            job.status = "completed"
            job.items_found = items_found
            job.items_new = items_new
            job.api_units_used = api_units_used
            job.completed_at = _utcnow()

    def fail_job(self, job_id: int, error_message: str) -> None:
        """Mark a crawl job as failed with an error message."""
        with _managed_session(self._session_factory) as session:
            job = session.get(CrawlJob, job_id)
            if job is None:
                raise RecordNotFoundError(str(job_id))
            job.status = "failed"
            job.error_message = error_message
            job.completed_at = _utcnow()

    def get_total_units_today(self) -> int:
        """Return total API units used today (for quota tracking)."""
        from sqlalchemy import func

        today_start = datetime.now(tz=UTC).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        with _managed_session(self._session_factory) as session:
            result = (
                session.query(func.sum(CrawlJob.api_units_used))
                .filter(CrawlJob.started_at >= today_start)
                .scalar()
            )
        return result or 0


class VideoSnapshotRepository:
    """Data access layer for video_snapshots time-series table.

    A snapshot records the metric values (views, likes, comments) for a video
    at a specific point in time. Snapshots are always inserted (never updated)
    so the full history is preserved.
    """

    def __init__(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def save_snapshot(
        self,
        video_id: str,
        view_count: int,
        like_count: int,
        comment_count: int,
        virality_score: float | None = None,
    ) -> int:
        """Insert a single snapshot record for a video.

        Args:
            video_id: YouTube video ID.
            view_count: Current view count.
            like_count: Current like count.
            comment_count: Current comment count.
            virality_score: Optional pre-computed virality score (0-100).

        Returns:
            The new snapshot_id (auto-incremented).
        """
        with _managed_session(self._session_factory) as session:
            snapshot = VideoSnapshot(
                video_id=video_id,
                snapshot_at=_utcnow(),
                view_count=view_count,
                like_count=like_count,
                comment_count=comment_count,
                virality_score=virality_score,
            )
            session.add(snapshot)
            session.flush()
            snapshot_id = snapshot.snapshot_id
        logger.debug(
            "save_snapshot: video=%r id=%d views=%d",
            video_id,
            snapshot_id,
            view_count,
        )
        return snapshot_id

    def save_snapshots_bulk(self, snapshots: list[dict[str, Any]]) -> int:
        """Bulk-insert multiple snapshot records.

        Args:
            snapshots: List of dicts with keys: video_id, view_count,
                       like_count, comment_count, virality_score (optional).

        Returns:
            Number of snapshots inserted.
        """
        if not snapshots:
            return 0

        now = _utcnow()
        with _managed_session(self._session_factory) as session:
            records = [
                VideoSnapshot(
                    video_id=s["video_id"],
                    snapshot_at=now,
                    view_count=s.get("view_count", 0),
                    like_count=s.get("like_count", 0),
                    comment_count=s.get("comment_count", 0),
                    virality_score=s.get("virality_score"),
                )
                for s in snapshots
            ]
            session.add_all(records)

        logger.info("save_snapshots_bulk: inserted %d snapshots", len(records))
        return len(records)

    def get_snapshots_for_video(self, video_id: str) -> list[VideoSnapshot]:
        """Return all snapshots for a video ordered by time ascending.

        Args:
            video_id: YouTube video ID.

        Returns:
            List of VideoSnapshot ORM objects, oldest first.
        """
        with _managed_session(self._session_factory) as session:
            return (
                session.query(VideoSnapshot)
                .filter_by(video_id=video_id)
                .order_by(VideoSnapshot.snapshot_at.asc())
                .all()
            )

    def count(self) -> int:
        """Return total number of snapshots in the database."""
        with _managed_session(self._session_factory) as session:
            return session.query(VideoSnapshot).count()
