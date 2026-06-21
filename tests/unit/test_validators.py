"""Unit tests for src/etl/validators.py.

Tests raw YouTube API response validation before ETL processing.
All tests use fixture data — no real API calls.
"""

from __future__ import annotations

import pytest

from src.etl.validators import validate_channel, validate_comment, validate_video
from src.exceptions import DataValidationError


class TestValidateVideo:
    """Tests for validate_video() function."""

    def test_valid_video_passes(self, sample_raw_api_video: dict) -> None:
        """A well-formed API response should pass validation without error."""
        result = validate_video(sample_raw_api_video)
        assert result["video_id"] == "raw_video_001"

    def test_missing_id_raises_validation_error(self) -> None:
        data = {
            "snippet": {"title": "Test"},
            "statistics": {},
            "contentDetails": {"duration": "PT3M"},
        }
        with pytest.raises(DataValidationError) as exc_info:
            validate_video(data)
        assert "id" in str(exc_info.value)

    def test_missing_snippet_raises_validation_error(self) -> None:
        data = {
            "id": "vid_001",
            "statistics": {},
            "contentDetails": {"duration": "PT3M"},
        }
        with pytest.raises(DataValidationError):
            validate_video(data)

    def test_missing_title_raises_validation_error(self) -> None:
        data = {
            "id": "vid_001",
            "snippet": {"channelId": "ch_001", "publishedAt": "2024-01-01T00:00:00Z"},
            "statistics": {},
            "contentDetails": {"duration": "PT3M"},
        }
        with pytest.raises(DataValidationError) as exc_info:
            validate_video(data)
        assert "title" in str(exc_info.value)

    def test_missing_channel_id_raises_validation_error(self) -> None:
        data = {
            "id": "vid_001",
            "snippet": {"title": "Test", "publishedAt": "2024-01-01T00:00:00Z"},
            "statistics": {},
            "contentDetails": {"duration": "PT3M"},
        }
        with pytest.raises(DataValidationError):
            validate_video(data)

    def test_empty_statistics_uses_defaults(self, sample_raw_api_video: dict) -> None:
        """Missing statistics fields should default to 0, not raise error."""
        sample_raw_api_video["statistics"] = {}
        result = validate_video(sample_raw_api_video)
        assert result["view_count"] == 0
        assert result["like_count"] == 0
        assert result["comment_count"] == 0

    def test_view_count_coerced_to_int(self, sample_raw_api_video: dict) -> None:
        """YouTube API returns counts as strings — should be coerced to int."""
        sample_raw_api_video["statistics"]["viewCount"] = "1500000"
        result = validate_video(sample_raw_api_video)
        assert result["view_count"] == 1_500_000
        assert isinstance(result["view_count"], int)

    def test_tags_default_to_empty_list_when_missing(
        self, sample_raw_api_video: dict
    ) -> None:
        sample_raw_api_video["snippet"].pop("tags", None)
        result = validate_video(sample_raw_api_video)
        assert result["tags"] == []

    def test_language_defaults_to_none_when_missing(
        self, sample_raw_api_video: dict
    ) -> None:
        sample_raw_api_video["snippet"].pop("defaultAudioLanguage", None)
        result = validate_video(sample_raw_api_video)
        assert result["language"] is None

    @pytest.mark.parametrize(
        "view_count_str,expected",
        [
            ("0", 0),
            ("1000", 1000),
            ("200000000", 200_000_000),
        ],
    )
    def test_view_count_values(
        self,
        sample_raw_api_video: dict,
        view_count_str: str,
        expected: int,
    ) -> None:
        sample_raw_api_video["statistics"]["viewCount"] = view_count_str
        result = validate_video(sample_raw_api_video)
        assert result["view_count"] == expected


class TestValidateChannel:
    """Tests for validate_channel() function."""

    def test_valid_channel_passes(self) -> None:
        data = {
            "id": "ch_001",
            "snippet": {
                "title": "Test Channel",
                "country": "VN",
                "description": "Test description",
            },
            "statistics": {
                "subscriberCount": "500000",
                "viewCount": "10000000",
                "videoCount": "50",
            },
        }
        result = validate_channel(data)
        assert result["channel_id"] == "ch_001"
        assert result["title"] == "Test Channel"
        assert result["subscriber_count"] == 500_000

    def test_missing_id_raises_error(self) -> None:
        with pytest.raises(DataValidationError):
            validate_channel({"snippet": {"title": "Test"}, "statistics": {}})

    def test_missing_title_raises_error(self) -> None:
        with pytest.raises(DataValidationError):
            validate_channel({"id": "ch_001", "snippet": {}, "statistics": {}})

    def test_hidden_subscriber_count_defaults_to_zero(self) -> None:
        """Some channels hide subscriber count — should default to 0."""
        data = {
            "id": "ch_001",
            "snippet": {"title": "Private Channel"},
            "statistics": {},  # no subscriberCount
        }
        result = validate_channel(data)
        assert result["subscriber_count"] == 0


class TestValidateComment:
    """Tests for validate_comment() function."""

    def test_valid_comment_passes(self) -> None:
        data = {
            "id": "cmt_001",
            "snippet": {
                "videoId": "vid_001",
                "topLevelComment": {
                    "id": "cmt_001",
                    "snippet": {
                        "videoId": "vid_001",
                        "textDisplay": "Hay quá!",
                        "authorDisplayName": "User A",
                        "likeCount": 10,
                        "publishedAt": "2024-01-01T00:00:00Z",
                    },
                },
            },
        }
        result = validate_comment(data)
        assert result["comment_id"] == "cmt_001"
        assert result["text"] == "Hay quá!"

    def test_empty_text_raises_validation_error(self) -> None:
        data = {
            "id": "cmt_empty",
            "snippet": {
                "videoId": "vid_001",
                "topLevelComment": {
                    "id": "cmt_empty",
                    "snippet": {
                        "videoId": "vid_001",
                        "textDisplay": "",
                        "authorDisplayName": "User",
                        "likeCount": 0,
                        "publishedAt": "2024-01-01T00:00:00Z",
                    },
                },
            },
        }
        with pytest.raises(DataValidationError) as exc_info:
            validate_comment(data)
        assert "text" in str(exc_info.value)

    def test_missing_video_id_raises_error(self) -> None:
        with pytest.raises(DataValidationError):
            validate_comment({"id": "cmt_001", "snippet": {}})
