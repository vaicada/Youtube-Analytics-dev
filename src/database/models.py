"""SQLAlchemy 2.0 ORM models for YouTube Music Analytics.

Table overview:
- videos          : YouTube video metadata (PK: video_id)
- channels        : YouTube channel metadata (PK: channel_id)
- comments        : Video comments with optional sentiment (PK: comment_id)
- video_snapshots : Time-series metrics per video (PK: snapshot_id)
- crawl_jobs      : Crawl session tracking and audit log (PK: job_id)

Design decisions:
- Uses SQLAlchemy 2.0 Mapped[] annotations for type safety
- All count fields default to 0 (nullable counts are not useful)
- Sentiment fields on comments are nullable (filled by analysis phase)
- crawled_at is separate from created_at for tracking data freshness
- crawl_jobs tracks API units used for quota management
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utcnow() -> datetime:
    """Return current UTC datetime (timezone-aware)."""
    return datetime.now(tz=UTC)


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""


# ─── Channels (defined before Videos due to FK reference) ─────────────────────


class Channel(Base):
    """YouTube channel metadata."""

    __tablename__ = "channels"

    channel_id: Mapped[str] = mapped_column(String, primary_key=True, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    subscriber_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    video_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    country: Mapped[str | None] = mapped_column(String(10), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    crawled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    # Relationships
    videos: Mapped[list[Video]] = relationship("Video", back_populates="channel")

    def __repr__(self) -> str:
        return f"<Channel id={self.channel_id!r} title={self.title!r}>"


# ─── Videos ───────────────────────────────────────────────────────────────────


class Video(Base):
    """YouTube video metadata."""

    __tablename__ = "videos"

    video_id: Mapped[str] = mapped_column(String, primary_key=True, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    channel_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("channels.channel_id"), nullable=True, index=True
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    like_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comment_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tags: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array string
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    crawled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    # Relationships
    channel: Mapped[Channel | None] = relationship("Channel", back_populates="videos")
    comments: Mapped[list[Comment]] = relationship("Comment", back_populates="video")
    snapshots: Mapped[list[VideoSnapshot]] = relationship(
        "VideoSnapshot", back_populates="video"
    )

    def __repr__(self) -> str:
        return f"<Video id={self.video_id!r} title={self.title!r}>"


# ─── Comments ─────────────────────────────────────────────────────────────────


class Comment(Base):
    """YouTube video comment with optional sentiment annotation."""

    __tablename__ = "comments"

    comment_id: Mapped[str] = mapped_column(String, primary_key=True, nullable=False)
    video_id: Mapped[str] = mapped_column(
        String, ForeignKey("videos.video_id"), nullable=False, index=True
    )
    author: Mapped[str | None] = mapped_column(String, nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    like_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sentiment_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    sentiment_label: Mapped[str | None] = mapped_column(
        String(20), nullable=True, index=True
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    crawled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    video: Mapped[Video] = relationship("Video", back_populates="comments")

    def __repr__(self) -> str:
        return f"<Comment id={self.comment_id!r} video={self.video_id!r}>"


# ─── Video Snapshots (Time-series) ────────────────────────────────────────────


class VideoSnapshot(Base):
    """Periodic snapshot of video metrics for time-series analysis."""

    __tablename__ = "video_snapshots"
    __table_args__ = (
        Index("ix_video_snapshots_video_time", "video_id", "snapshot_at"),
    )

    snapshot_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    video_id: Mapped[str] = mapped_column(
        String, ForeignKey("videos.video_id"), nullable=False
    )
    snapshot_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    like_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comment_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    virality_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Relationships
    video: Mapped[Video] = relationship("Video", back_populates="snapshots")

    def __repr__(self) -> str:
        return (
            f"<VideoSnapshot video={self.video_id!r} at={self.snapshot_at} "
            f"views={self.view_count}>"
        )


# ─── Crawl Jobs (Audit Log) ────────────────────────────────────────────────────


class CrawlJob(Base):
    """Audit log for crawl sessions — tracks quota usage and results."""

    __tablename__ = "crawl_jobs"

    job_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_type: Mapped[str] = mapped_column(String(20), nullable=False)
    query: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    items_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_new: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    api_units_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    def __repr__(self) -> str:
        return (
            f"<CrawlJob id={self.job_id} type={self.job_type!r} "
            f"status={self.status!r} new={self.items_new}>"
        )
