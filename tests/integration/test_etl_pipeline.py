"""Integration tests for the full ETL pipeline.

Tests the complete flow: raw API items → extract → transform → validate → DB.
Uses in-memory SQLite — no real API calls.
"""

from __future__ import annotations

import pytest

from src.database.db_manager import DatabaseManager
from src.database.repository import ChannelRepository, VideoRepository
from src.etl.loader import ETLLoader


@pytest.fixture
def memory_db() -> DatabaseManager:
    db = DatabaseManager(url="sqlite:///:memory:")
    db.create_tables()
    return db


@pytest.fixture
def etl_loader(memory_db: DatabaseManager) -> ETLLoader:
    video_repo = VideoRepository(memory_db.session_factory)
    channel_repo = ChannelRepository(memory_db.session_factory)
    return ETLLoader(video_repo=video_repo, channel_repo=channel_repo)


class TestETLPipeline:
    def test_load_videos_returns_stats_dict(
        self, etl_loader: ETLLoader, raw_video_item: dict
    ) -> None:
        stats = etl_loader.load_videos([raw_video_item])
        assert "total" in stats
        assert "new" in stats
        assert "skipped" in stats
        assert "errors" in stats

    def test_load_videos_inserts_new_record(
        self, etl_loader: ETLLoader, raw_video_item: dict, memory_db: DatabaseManager
    ) -> None:
        stats = etl_loader.load_videos([raw_video_item])
        assert stats["new"] == 1
        video_repo = VideoRepository(memory_db.session_factory)
        assert video_repo.count() == 1

    def test_load_videos_deduplicates(
        self, etl_loader: ETLLoader, raw_video_item: dict
    ) -> None:
        etl_loader.load_videos([raw_video_item])
        stats2 = etl_loader.load_videos([raw_video_item])
        assert stats2["new"] == 0
        assert stats2["skipped"] >= 1

    def test_load_videos_skips_invalid_items(self, etl_loader: ETLLoader) -> None:
        """Item with missing title should be skipped, not crash the pipeline."""
        bad_item = {
            "id": "bad_vid",
            "snippet": {},  # missing title/channelId
            "statistics": {},
            "contentDetails": {},
        }
        stats = etl_loader.load_videos([bad_item])
        assert stats["errors"] >= 1
        assert stats["new"] == 0

    def test_load_videos_empty_list(self, etl_loader: ETLLoader) -> None:
        stats = etl_loader.load_videos([])
        assert stats["total"] == 0
        assert stats["new"] == 0

    def test_load_channels_inserts_new_record(
        self, etl_loader: ETLLoader, raw_channel_item: dict, memory_db: DatabaseManager
    ) -> None:
        stats = etl_loader.load_channels([raw_channel_item])
        assert stats["new"] == 1
        channel_repo = ChannelRepository(memory_db.session_factory)
        assert channel_repo.count() == 1

    def test_load_channels_deduplicates(
        self, etl_loader: ETLLoader, raw_channel_item: dict
    ) -> None:
        etl_loader.load_channels([raw_channel_item])
        stats2 = etl_loader.load_channels([raw_channel_item])
        assert stats2["new"] == 0

    def test_load_batch_multiple_videos(
        self, etl_loader: ETLLoader, raw_video_item: dict, memory_db: DatabaseManager
    ) -> None:
        """Load 3 videos with unique IDs."""
        items = []
        for i in range(3):
            item = {**raw_video_item, "id": f"batch_vid_{i:03d}"}
            items.append(item)
        stats = etl_loader.load_videos(items)
        assert stats["new"] == 3
        assert stats["total"] == 3
