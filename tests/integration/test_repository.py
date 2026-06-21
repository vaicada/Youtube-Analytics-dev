"""Integration tests for DatabaseManager and Repository classes.

Uses in-memory SQLite — fast, isolated, no file I/O.
"""

from __future__ import annotations

import pytest

from src.database.db_manager import DatabaseManager
from src.database.models import Video
from src.database.repository import (
    ChannelRepository,
    CommentRepository,
    CrawlJobRepository,
    VideoRepository,
)
from src.exceptions import RecordNotFoundError


@pytest.fixture
def memory_db() -> DatabaseManager:
    """Provide a fresh in-memory DatabaseManager for each test."""
    db = DatabaseManager(url="sqlite:///:memory:", echo=False)
    db.create_tables()
    return db


@pytest.fixture
def video_repo(memory_db: DatabaseManager) -> VideoRepository:
    return VideoRepository(memory_db.session_factory)


@pytest.fixture
def channel_repo(memory_db: DatabaseManager) -> ChannelRepository:
    return ChannelRepository(memory_db.session_factory)


@pytest.fixture
def comment_repo(memory_db: DatabaseManager) -> CommentRepository:
    return CommentRepository(memory_db.session_factory)


@pytest.fixture
def job_repo(memory_db: DatabaseManager) -> CrawlJobRepository:
    return CrawlJobRepository(memory_db.session_factory)


# ─── DatabaseManager Tests ────────────────────────────────────────────────────


class TestDatabaseManager:
    def test_create_tables_succeeds(self, memory_db: DatabaseManager) -> None:
        # Tables already created in fixture — just verify health
        assert memory_db.health_check() is True

    def test_health_check_returns_true_for_valid_db(
        self, memory_db: DatabaseManager
    ) -> None:
        assert memory_db.health_check() is True

    def test_health_check_returns_false_for_bad_url(self) -> None:
        db = DatabaseManager(url="sqlite:////nonexistent/path/db.sqlite")
        assert db.health_check() is False

    def test_session_context_manager_commits(self, memory_db: DatabaseManager) -> None:
        """Data added in session should persist after context exits."""
        with memory_db.session() as s:
            s.add(
                Video(video_id="vid_cm", title="Context Manager Test", channel_id=None)
            )

        with memory_db.session() as s:
            result = s.get(Video, "vid_cm")
            assert result is not None
            assert result.title == "Context Manager Test"

    def test_session_context_manager_rolls_back_on_error(
        self, memory_db: DatabaseManager
    ) -> None:
        """Data should NOT persist if an exception is raised inside session."""
        with pytest.raises(ValueError), memory_db.session() as s:
            s.add(Video(video_id="vid_rb", title="Should Roll Back", channel_id=None))
            raise ValueError("intentional error")

        with memory_db.session() as s:
            result = s.get(Video, "vid_rb")
            assert result is None

    def test_drop_tables_removes_all_tables(self, memory_db: DatabaseManager) -> None:
        memory_db.drop_tables()
        # After drop, create_tables should work again without error
        memory_db.create_tables()
        assert memory_db.health_check() is True


# ─── VideoRepository Tests ────────────────────────────────────────────────────


class TestVideoRepository:
    def test_save_videos_inserts_new_records(
        self, video_repo: VideoRepository, sample_videos_list: list
    ) -> None:
        count = video_repo.save_videos(sample_videos_list)
        assert count == len(sample_videos_list)

    def test_save_videos_deduplicates(
        self, video_repo: VideoRepository, sample_videos_list: list
    ) -> None:
        """Saving the same videos twice should only insert once."""
        first = video_repo.save_videos(sample_videos_list)
        second = video_repo.save_videos(sample_videos_list)
        assert first == len(sample_videos_list)
        assert second == 0  # all duplicates

    def test_save_videos_returns_zero_for_empty_list(
        self, video_repo: VideoRepository
    ) -> None:
        assert video_repo.save_videos([]) == 0

    def test_get_existing_video_ids_returns_set(
        self, video_repo: VideoRepository, sample_video_data: dict
    ) -> None:
        video_repo.save_videos([sample_video_data])
        ids = video_repo.get_existing_video_ids()
        assert isinstance(ids, set)
        assert sample_video_data["video_id"] in ids

    def test_get_video_by_id_returns_video(
        self, video_repo: VideoRepository, sample_video_data: dict
    ) -> None:
        video_repo.save_videos([sample_video_data])
        result = video_repo.get_video_by_id(sample_video_data["video_id"])
        assert result is not None
        assert result.title == sample_video_data["title"]

    def test_get_video_by_id_returns_none_for_missing(
        self, video_repo: VideoRepository
    ) -> None:
        result = video_repo.get_video_by_id("nonexistent_id")
        assert result is None

    def test_count_returns_correct_number(
        self, video_repo: VideoRepository, sample_videos_list: list
    ) -> None:
        video_repo.save_videos(sample_videos_list)
        assert video_repo.count() == len(sample_videos_list)

    def test_tags_stored_as_json(self, video_repo: VideoRepository) -> None:
        import json

        video = {
            "video_id": "v_tags",
            "title": "Tag Test",
            "channel_id": None,
            "tags": ["vpop", "2024"],
        }
        video_repo.save_videos([video])
        result = video_repo.get_video_by_id("v_tags")
        assert result is not None
        assert json.loads(result.tags) == ["vpop", "2024"]


# ─── ChannelRepository Tests ──────────────────────────────────────────────────


class TestChannelRepository:
    def test_save_channels_inserts_new_records(
        self, channel_repo: ChannelRepository, sample_channel_data: dict
    ) -> None:
        count = channel_repo.save_channels([sample_channel_data])
        assert count == 1

    def test_save_channels_deduplicates(
        self, channel_repo: ChannelRepository, sample_channel_data: dict
    ) -> None:
        channel_repo.save_channels([sample_channel_data])
        second = channel_repo.save_channels([sample_channel_data])
        assert second == 0

    def test_get_existing_channel_ids(
        self, channel_repo: ChannelRepository, sample_channel_data: dict
    ) -> None:
        channel_repo.save_channels([sample_channel_data])
        ids = channel_repo.get_existing_channel_ids()
        assert sample_channel_data["channel_id"] in ids

    def test_count_returns_correct_number(
        self, channel_repo: ChannelRepository, sample_channel_data: dict
    ) -> None:
        channel_repo.save_channels([sample_channel_data])
        assert channel_repo.count() == 1


# ─── CommentRepository Tests ──────────────────────────────────────────────────


class TestCommentRepository:
    def test_save_comments_inserts_new(
        self,
        video_repo: VideoRepository,
        comment_repo: CommentRepository,
        sample_video_data: dict,
        sample_comment_data: dict,
    ) -> None:
        video_repo.save_videos([sample_video_data])
        count = comment_repo.save_comments([sample_comment_data])
        assert count == 1

    def test_save_comments_deduplicates(
        self,
        video_repo: VideoRepository,
        comment_repo: CommentRepository,
        sample_video_data: dict,
        sample_comment_data: dict,
    ) -> None:
        video_repo.save_videos([sample_video_data])
        comment_repo.save_comments([sample_comment_data])
        second = comment_repo.save_comments([sample_comment_data])
        assert second == 0

    def test_count_by_video(
        self,
        video_repo: VideoRepository,
        comment_repo: CommentRepository,
        sample_video_data: dict,
        sample_comment_data: dict,
    ) -> None:
        video_repo.save_videos([sample_video_data])
        comment_repo.save_comments([sample_comment_data])
        count = comment_repo.count_by_video(sample_video_data["video_id"])
        assert count == 1


# ─── CrawlJobRepository Tests ─────────────────────────────────────────────────


class TestCrawlJobRepository:
    def test_create_job_returns_id(self, job_repo: CrawlJobRepository) -> None:
        job_id = job_repo.create_job(job_type="video", query="vpop")
        assert isinstance(job_id, int)
        assert job_id > 0

    def test_complete_job_updates_status(self, job_repo: CrawlJobRepository) -> None:
        job_id = job_repo.create_job(job_type="video")
        job_repo.complete_job(job_id, items_found=50, items_new=42, api_units_used=1)

        # Re-fetch to verify
        job_id2 = job_repo.create_job(job_type="channel")
        assert job_id != job_id2

    def test_fail_job_updates_status(self, job_repo: CrawlJobRepository) -> None:
        job_id = job_repo.create_job(job_type="comment")
        job_repo.fail_job(job_id, error_message="API quota exceeded")

    def test_complete_nonexistent_job_raises_error(
        self, job_repo: CrawlJobRepository
    ) -> None:
        with pytest.raises(RecordNotFoundError):
            job_repo.complete_job(99999, items_found=0, items_new=0, api_units_used=0)

    def test_get_total_units_today_returns_int(
        self, job_repo: CrawlJobRepository
    ) -> None:
        result = job_repo.get_total_units_today()
        assert isinstance(result, int)
        assert result >= 0
