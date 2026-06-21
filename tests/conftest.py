"""Shared pytest fixtures for the YouTube Music Analytics test suite.

This module provides:
- test_db: In-memory SQLite session (auto-rolled-back after each test)
- mock_youtube_api: Mocked YouTube Data API client (no quota used)
- sample_video_data / sample_channel_data / sample_comment_data: Realistic dicts
- app_config: Loaded config.yaml for config-dependent tests

Usage in tests:
    def test_something(test_db, sample_video_data):
        ...
"""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


# ─── Database Fixtures ────────────────────────────────────────────────────────


@pytest.fixture(scope="function")
def test_db() -> Generator[Any, None, None]:
    """Provide an in-memory SQLite session for each test.

    The session is automatically rolled back after each test to ensure isolation.
    Import models lazily to avoid circular imports at collection time.
    """
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    # Import Base lazily — models may not exist yet during early Phase 0
    try:
        from src.database.models import Base

        engine = create_engine("sqlite:///:memory:", echo=False)
        Base.metadata.create_all(engine)
        session = Session(bind=engine)
        yield session
        session.rollback()
        session.close()
    except ImportError:
        # Models not yet implemented — yield None for placeholder tests
        yield None


# ─── YouTube API Mock Fixtures ────────────────────────────────────────────────


@pytest.fixture
def mock_youtube_api() -> Generator[MagicMock, None, None]:
    """Provide a fully mocked YouTube Data API service.

    Patches `googleapiclient.discovery.build` so no real API calls are made.
    Pre-configured with realistic response structures for videos, channels,
    and comments.
    """
    with patch("googleapiclient.discovery.build") as mock_build:
        service = MagicMock()
        mock_build.return_value = service

        # ── videos().list().execute() ──
        service.videos.return_value.list.return_value.execute.return_value = {
            "kind": "youtube#videoListResponse",
            "items": [
                {
                    "kind": "youtube#video",
                    "id": "test_video_001",
                    "snippet": {
                        "title": "Bài Hát Test | Test Song",
                        "channelId": "test_channel_001",
                        "publishedAt": "2024-01-15T10:00:00Z",
                        "categoryId": "10",
                        "tags": ["vpop", "nhạc việt", "2024"],
                        "defaultAudioLanguage": "vi",
                    },
                    "statistics": {
                        "viewCount": "1000000",
                        "likeCount": "50000",
                        "commentCount": "5000",
                    },
                    "contentDetails": {
                        "duration": "PT3M45S",
                    },
                }
            ],
        }

        # ── search().list().execute() ──
        service.search.return_value.list.return_value.execute.return_value = {
            "kind": "youtube#searchListResponse",
            "nextPageToken": None,
            "items": [
                {
                    "kind": "youtube#searchResult",
                    "id": {"kind": "youtube#video", "videoId": "test_video_001"},
                    "snippet": {"title": "Bài Hát Test"},
                }
            ],
        }

        # ── channels().list().execute() ──
        service.channels.return_value.list.return_value.execute.return_value = {
            "kind": "youtube#channelListResponse",
            "items": [
                {
                    "kind": "youtube#channel",
                    "id": "test_channel_001",
                    "snippet": {
                        "title": "Nghệ Sĩ Test",
                        "country": "VN",
                        "description": "Kênh nhạc Việt test",
                    },
                    "statistics": {
                        "subscriberCount": "500000",
                        "viewCount": "50000000",
                        "videoCount": "100",
                    },
                }
            ],
        }

        # ── commentThreads().list().execute() ──
        service.commentThreads.return_value.list.return_value.execute.return_value = {
            "kind": "youtube#commentThreadListResponse",
            "nextPageToken": None,
            "items": [
                {
                    "id": "comment_thread_001",
                    "snippet": {
                        "videoId": "test_video_001",
                        "topLevelComment": {
                            "id": "comment_001",
                            "snippet": {
                                "videoId": "test_video_001",
                                "textDisplay": "Bài hát hay quá! 🎵",
                                "authorDisplayName": "User Test",
                                "likeCount": 100,
                                "publishedAt": "2024-01-16T08:00:00Z",
                            },
                        },
                    },
                }
            ],
        }

        yield service


# ─── Sample Data Fixtures ─────────────────────────────────────────────────────


@pytest.fixture
def sample_video_data() -> dict[str, Any]:
    """Return a realistic processed video dict (post-ETL, ready for DB)."""
    return {
        "video_id": "test_video_001",
        "title": "Bài Hát Test | Test Song",
        "channel_id": "test_channel_001",
        "published_at": "2024-01-15T10:00:00Z",
        "view_count": 1_000_000,
        "like_count": 50_000,
        "comment_count": 5_000,
        "duration_seconds": 225,
        "tags": '["vpop", "nhạc việt", "2024"]',
        "category_id": 10,
        "language": "vi",
        "thumbnail_url": "https://i.ytimg.com/vi/test_video_001/hqdefault.jpg",
    }


@pytest.fixture
def sample_channel_data() -> dict[str, Any]:
    """Return a realistic processed channel dict (post-ETL, ready for DB)."""
    return {
        "channel_id": "test_channel_001",
        "title": "Nghệ Sĩ Test",
        "subscriber_count": 500_000,
        "total_view_count": 50_000_000,
        "video_count": 100,
        "country": "VN",
        "description": "Kênh nhạc Việt test",
    }


@pytest.fixture
def sample_comment_data() -> dict[str, Any]:
    """Return a realistic processed comment dict (post-ETL, ready for DB)."""
    return {
        "comment_id": "comment_001",
        "video_id": "test_video_001",
        "author": "User Test",
        "text": "Bài hát hay quá! 🎵",
        "like_count": 100,
        "published_at": "2024-01-16T08:00:00Z",
    }


@pytest.fixture
def sample_videos_list(sample_video_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return a list of 5 video dicts with unique IDs for batch testing."""
    videos = []
    for i in range(5):
        video = sample_video_data.copy()
        video["video_id"] = f"test_video_{i:03d}"
        video["view_count"] = (i + 1) * 100_000
        video["like_count"] = (i + 1) * 5_000
        videos.append(video)
    return videos


@pytest.fixture
def sample_raw_api_video() -> dict[str, Any]:
    """Return a raw YouTube API video item (pre-ETL) for validator/extractor tests."""
    return {
        "kind": "youtube#video",
        "id": "raw_video_001",
        "snippet": {
            "title": "Raw API Test Video",
            "channelId": "raw_channel_001",
            "publishedAt": "2024-02-01T12:00:00Z",
            "categoryId": "10",
            "tags": ["test", "raw"],
            "defaultAudioLanguage": "vi",
        },
        "statistics": {
            "viewCount": "500000",
            "likeCount": "25000",
            "commentCount": "2500",
        },
        "contentDetails": {
            "duration": "PT4M20S",
        },
    }


# ─── Config Fixture ───────────────────────────────────────────────────────────


@pytest.fixture
def app_config() -> dict[str, Any]:
    """Return the application config dict from config/config.yaml."""
    import yaml

    config_path = Path(__file__).parent.parent / "config" / "config.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


# ─── Raw API Item Fixtures (pre-ETL) ─────────────────────────────────────────


@pytest.fixture
def raw_video_item() -> dict[str, Any]:
    """Raw YouTube videos.list API item — used by extractor/validator tests."""
    return {
        "kind": "youtube#video",
        "id": "raw_video_001",
        "snippet": {
            "title": "Bài Hát Test | Test Song",
            "channelId": "raw_channel_001",
            "publishedAt": "2024-02-01T12:00:00Z",
            "categoryId": "10",
            "tags": ["vpop", "nhạc việt", "2024"],
            "defaultAudioLanguage": "vi",
            "thumbnails": {
                "high": {"url": "https://i.ytimg.com/vi/raw_video_001/hqdefault.jpg"}
            },
        },
        "statistics": {
            "viewCount": "1000000",
            "likeCount": "50000",
            "commentCount": "5000",
        },
        "contentDetails": {
            "duration": "PT4M53S",  # 293 seconds
        },
    }


@pytest.fixture
def raw_channel_item() -> dict[str, Any]:
    """Raw YouTube channels.list API item — used by extractor tests."""
    return {
        "kind": "youtube#channel",
        "id": "raw_channel_001",
        "snippet": {
            "title": "Nghệ Sĩ Test Official",
            "description": "Kênh âm nhạc chính thức",
            "country": "VN",
        },
        "statistics": {
            "subscriberCount": "6800000",
            "viewCount": "3500000000",
            "videoCount": "85",
            "hiddenSubscriberCount": False,
        },
    }


@pytest.fixture
def raw_comment_item() -> dict[str, Any]:
    """Raw YouTube commentThreads.list API item — used by extractor tests."""
    return {
        "kind": "youtube#commentThread",
        "id": "comment_thread_001",
        "snippet": {
            "videoId": "raw_video_001",
            "topLevelComment": {
                "id": "comment_001",
                "snippet": {
                    "videoId": "raw_video_001",
                    "textDisplay": "Bài hát hay quá! 🎵",
                    "authorDisplayName": "Fan Nhạc Việt",
                    "likeCount": 250,
                    "publishedAt": "2024-02-02T08:00:00Z",
                },
            },
        },
    }
