"""Unit tests for src/etl/extractor.py.

Extractor parses raw YouTube API response items into clean, typed dicts.
Validators handle schema checks — extractor focuses on field mapping & parsing.
"""

from __future__ import annotations

from src.etl.extractor import extract_channel, extract_comment, extract_video


class TestExtractVideo:
    def test_extract_video_returns_required_fields(self, raw_video_item: dict) -> None:
        result = extract_video(raw_video_item)
        assert "video_id" in result
        assert "title" in result
        assert "channel_id" in result
        assert "view_count" in result
        assert "like_count" in result

    def test_extract_video_id_from_id_field(self, raw_video_item: dict) -> None:
        result = extract_video(raw_video_item)
        assert result["video_id"] == raw_video_item["id"]

    def test_extract_video_title_from_snippet(self, raw_video_item: dict) -> None:
        result = extract_video(raw_video_item)
        assert result["title"] == raw_video_item["snippet"]["title"]

    def test_extract_view_count_as_int(self, raw_video_item: dict) -> None:
        result = extract_video(raw_video_item)
        assert isinstance(result["view_count"], int)
        assert result["view_count"] > 0

    def test_extract_duration_seconds_from_iso8601(self, raw_video_item: dict) -> None:
        """PT4M53S → 293 seconds."""
        result = extract_video(raw_video_item)
        assert isinstance(result["duration_seconds"], int)
        assert result["duration_seconds"] == 293  # 4*60+53

    def test_extract_tags_as_list(self, raw_video_item: dict) -> None:
        result = extract_video(raw_video_item)
        assert isinstance(result["tags"], list)

    def test_extract_published_at_as_string(self, raw_video_item: dict) -> None:
        result = extract_video(raw_video_item)
        assert isinstance(result["published_at"], str)
        assert "T" in result["published_at"]

    def test_extract_thumbnail_url(self, raw_video_item: dict) -> None:
        result = extract_video(raw_video_item)
        assert result["thumbnail_url"] is not None
        assert result["thumbnail_url"].startswith("https://")

    def test_extract_handles_missing_statistics_gracefully(self) -> None:
        """Missing statistics block should produce 0 counts."""
        item = {
            "id": "vid_no_stats",
            "snippet": {
                "title": "No Stats",
                "channelId": "ch_001",
                "publishedAt": "2024-01-01T00:00:00Z",
                "tags": [],
                "thumbnails": {},
            },
            "statistics": {},
            "contentDetails": {"duration": "PT0S"},
        }
        result = extract_video(item)
        assert result["view_count"] == 0
        assert result["like_count"] == 0
        assert result["comment_count"] == 0

    def test_extract_handles_missing_tags(self) -> None:
        """Missing tags key should return empty list."""
        item = {
            "id": "vid_no_tags",
            "snippet": {
                "title": "No Tags",
                "channelId": "ch_001",
                "publishedAt": "2024-01-01T00:00:00Z",
                "thumbnails": {},
            },
            "statistics": {"viewCount": "100"},
            "contentDetails": {"duration": "PT1M"},
        }
        result = extract_video(item)
        assert result["tags"] == []


class TestExtractChannel:
    def test_extract_channel_returns_required_fields(
        self, raw_channel_item: dict
    ) -> None:
        result = extract_channel(raw_channel_item)
        assert "channel_id" in result
        assert "title" in result
        assert "subscriber_count" in result

    def test_extract_channel_id(self, raw_channel_item: dict) -> None:
        result = extract_channel(raw_channel_item)
        assert result["channel_id"] == raw_channel_item["id"]

    def test_extract_subscriber_count_as_int(self, raw_channel_item: dict) -> None:
        result = extract_channel(raw_channel_item)
        assert isinstance(result["subscriber_count"], int)


class TestExtractComment:
    def test_extract_comment_returns_required_fields(
        self, raw_comment_item: dict
    ) -> None:
        result = extract_comment(raw_comment_item)
        assert "comment_id" in result
        assert "video_id" in result
        assert "text" in result

    def test_extract_comment_id(self, raw_comment_item: dict) -> None:
        result = extract_comment(raw_comment_item)
        assert result["comment_id"] == raw_comment_item["id"]

    def test_extract_comment_text(self, raw_comment_item: dict) -> None:
        result = extract_comment(raw_comment_item)
        snippet = raw_comment_item["snippet"]["topLevelComment"]["snippet"]
        assert result["text"] == snippet["textDisplay"]

    def test_extract_like_count_as_int(self, raw_comment_item: dict) -> None:
        result = extract_comment(raw_comment_item)
        assert isinstance(result["like_count"], int)


class TestParseDuration:
    """Test ISO 8601 duration string parsing used internally by extractor."""

    def test_parse_duration_minutes_and_seconds(self) -> None:
        from src.etl.extractor import _parse_duration_seconds

        assert _parse_duration_seconds("PT4M53S") == 293

    def test_parse_duration_hours_minutes_seconds(self) -> None:
        from src.etl.extractor import _parse_duration_seconds

        assert _parse_duration_seconds("PT1H2M3S") == 3723

    def test_parse_duration_seconds_only(self) -> None:
        from src.etl.extractor import _parse_duration_seconds

        assert _parse_duration_seconds("PT30S") == 30

    def test_parse_duration_zero(self) -> None:
        from src.etl.extractor import _parse_duration_seconds

        assert _parse_duration_seconds("PT0S") == 0

    def test_parse_duration_missing_returns_none(self) -> None:
        from src.etl.extractor import _parse_duration_seconds

        assert _parse_duration_seconds(None) is None

    def test_parse_duration_empty_returns_none(self) -> None:
        from src.etl.extractor import _parse_duration_seconds

        assert _parse_duration_seconds("") is None
