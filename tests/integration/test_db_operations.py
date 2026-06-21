"""Integration tests for database models and db_manager.

Uses an in-memory SQLite database — no file I/O, fast, isolated.
Each test gets a fresh session via the test_db fixture in conftest.py.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from src.database.models import Channel, Comment, CrawlJob, Video, VideoSnapshot


class TestVideoModel:
    """Tests for the Video ORM model."""

    def test_create_video(self, test_db) -> None:
        """Video can be created and queried by primary key."""
        video = Video(
            video_id="vid_001",
            title="Test Song",
            channel_id="ch_001",
            view_count=1000,
            like_count=100,
            comment_count=50,
        )
        test_db.add(video)
        test_db.commit()

        result = test_db.get(Video, "vid_001")
        assert result is not None
        assert result.title == "Test Song"
        assert result.channel_id == "ch_001"

    def test_video_has_default_zero_counts(self, test_db) -> None:
        """Count fields should default to 0 when not provided."""
        video = Video(video_id="vid_002", title="Min Video", channel_id="ch_001")
        test_db.add(video)
        test_db.commit()

        result = test_db.get(Video, "vid_002")
        assert result.view_count == 0
        assert result.like_count == 0
        assert result.comment_count == 0

    def test_video_primary_key_is_video_id(self, test_db) -> None:
        """Duplicate video_id should raise IntegrityError."""
        from sqlalchemy.exc import IntegrityError

        test_db.add(Video(video_id="vid_dup", title="First", channel_id="ch_001"))
        test_db.commit()
        test_db.add(Video(video_id="vid_dup", title="Duplicate", channel_id="ch_001"))
        with pytest.raises(IntegrityError):
            test_db.commit()

    def test_video_stores_tags_as_json_string(self, test_db) -> None:
        """Tags should be stored as a JSON string and retrieved correctly."""
        import json

        tags = '["vpop", "nhạc việt", "2024"]'
        video = Video(
            video_id="vid_003", title="Tagged", channel_id="ch_001", tags=tags
        )
        test_db.add(video)
        test_db.commit()

        result = test_db.get(Video, "vid_003")
        assert json.loads(result.tags) == ["vpop", "nhạc việt", "2024"]

    def test_created_at_auto_populated(self, test_db) -> None:
        """created_at should be set automatically on insert."""
        video = Video(video_id="vid_ts", title="Timestamp Test", channel_id="ch_001")
        test_db.add(video)
        test_db.commit()

        result = test_db.get(Video, "vid_ts")
        assert result.created_at is not None


class TestChannelModel:
    """Tests for the Channel ORM model."""

    def test_create_channel(self, test_db) -> None:
        channel = Channel(
            channel_id="ch_001",
            title="Sơn Tùng M-TP Official",
            subscriber_count=6_800_000,
            total_view_count=3_500_000_000,
            video_count=85,
            country="VN",
        )
        test_db.add(channel)
        test_db.commit()

        result = test_db.get(Channel, "ch_001")
        assert result.title == "Sơn Tùng M-TP Official"
        assert result.subscriber_count == 6_800_000
        assert result.country == "VN"

    def test_channel_has_default_zero_counts(self, test_db) -> None:
        channel = Channel(channel_id="ch_new", title="New Channel")
        test_db.add(channel)
        test_db.commit()

        result = test_db.get(Channel, "ch_new")
        assert result.subscriber_count == 0
        assert result.total_view_count == 0
        assert result.video_count == 0


class TestCommentModel:
    """Tests for the Comment ORM model."""

    def test_create_comment(self, test_db) -> None:
        # Add required parent records first
        test_db.add(Video(video_id="vid_c", title="V", channel_id="ch_c"))
        test_db.commit()

        comment = Comment(
            comment_id="cmt_001",
            video_id="vid_c",
            author="User A",
            text="Hay quá!",
            like_count=100,
        )
        test_db.add(comment)
        test_db.commit()

        result = test_db.get(Comment, "cmt_001")
        assert result.text == "Hay quá!"
        assert result.like_count == 100

    def test_comment_sentiment_fields_nullable(self, test_db) -> None:
        """Sentiment fields should be nullable (filled later by analysis)."""
        test_db.add(Video(video_id="vid_sent", title="V", channel_id="ch_s"))
        test_db.commit()

        comment = Comment(comment_id="cmt_null", video_id="vid_sent", text="Test")
        test_db.add(comment)
        test_db.commit()

        result = test_db.get(Comment, "cmt_null")
        assert result.sentiment_score is None
        assert result.sentiment_label is None


class TestVideoSnapshotModel:
    """Tests for the VideoSnapshot time-series model."""

    def test_create_snapshot(self, test_db) -> None:
        test_db.add(Video(video_id="vid_snap", title="V", channel_id="ch_sn"))
        test_db.commit()

        snap = VideoSnapshot(
            video_id="vid_snap",
            snapshot_at=datetime.now(tz=UTC),
            view_count=500_000,
            like_count=25_000,
            virality_score=72.5,
        )
        test_db.add(snap)
        test_db.commit()

        results = test_db.query(VideoSnapshot).filter_by(video_id="vid_snap").all()
        assert len(results) == 1
        assert results[0].virality_score == pytest.approx(72.5)

    def test_multiple_snapshots_per_video(self, test_db) -> None:
        """A single video can have multiple time-series snapshots."""
        test_db.add(Video(video_id="vid_multi", title="V", channel_id="ch_m"))
        test_db.commit()

        now = datetime.now(tz=UTC)
        for i in range(3):
            test_db.add(
                VideoSnapshot(
                    video_id="vid_multi",
                    snapshot_at=now,
                    view_count=i * 1000,
                )
            )
        test_db.commit()

        count = test_db.query(VideoSnapshot).filter_by(video_id="vid_multi").count()
        assert count == 3


class TestCrawlJobModel:
    """Tests for the CrawlJob tracking model."""

    def test_create_crawl_job(self, test_db) -> None:
        job = CrawlJob(
            job_type="video",
            query="V-pop 2024",
            status="completed",
            items_found=50,
            items_new=42,
            api_units_used=1,
        )
        test_db.add(job)
        test_db.commit()

        result = test_db.query(CrawlJob).filter_by(query="V-pop 2024").first()
        assert result is not None
        assert result.status == "completed"
        assert result.items_new == 42

    def test_crawl_job_status_defaults_to_pending(self, test_db) -> None:
        job = CrawlJob(job_type="channel")
        test_db.add(job)
        test_db.commit()

        result = test_db.query(CrawlJob).first()
        assert result.status == "pending"
        assert result.items_found == 0
        assert result.api_units_used == 0
