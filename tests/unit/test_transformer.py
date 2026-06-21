"""Unit tests for src/etl/transformer.py."""

from __future__ import annotations

import pytest

from src.etl.transformer import (
    _clean_text,
    _compute_age_days,
    _normalize_tags,
    transform_channel,
    transform_video,
)


class TestTransformVideo:
    def test_returns_new_dict_not_mutating_input(self) -> None:
        original = {"video_id": "v1", "title": "Original", "tags": ["A"]}
        result = transform_video(original)
        assert result is not original

    def test_strips_whitespace_from_title(self) -> None:
        video = {"video_id": "v1", "title": "  Bài Hát  ", "tags": []}
        result = transform_video(video)
        assert result["title"] == "Bài Hát"

    def test_collapses_internal_whitespace_in_title(self) -> None:
        video = {"video_id": "v1", "title": "Bài   Hát   Test", "tags": []}
        result = transform_video(video)
        assert result["title"] == "Bài Hát Test"

    def test_tags_normalized_to_lowercase(self) -> None:
        video = {"video_id": "v1", "title": "T", "tags": ["VPOP", "Nhạc Việt"]}
        result = transform_video(video)
        assert "vpop" in result["tags"]
        assert "nhạc việt" in result["tags"]

    def test_tags_deduplicated(self) -> None:
        video = {"video_id": "v1", "title": "T", "tags": ["vpop", "VPOP", "vpop"]}
        result = transform_video(video)
        assert result["tags"].count("vpop") == 1

    def test_tags_sorted(self) -> None:
        video = {"video_id": "v1", "title": "T", "tags": ["zing", "apple", "mango"]}
        result = transform_video(video)
        assert result["tags"] == sorted(result["tags"])

    def test_missing_tags_returns_empty_list(self) -> None:
        video = {"video_id": "v1", "title": "T"}
        result = transform_video(video)
        assert result["tags"] == []

    def test_age_days_computed_from_published_at(self) -> None:
        video = {
            "video_id": "v1",
            "title": "T",
            "tags": [],
            "published_at": "2020-01-01T00:00:00Z",
        }
        result = transform_video(video)
        assert result["age_days"] is not None
        assert result["age_days"] > 365  # published years ago

    def test_age_days_none_when_published_at_missing(self) -> None:
        video = {"video_id": "v1", "title": "T", "tags": [], "published_at": None}
        result = transform_video(video)
        assert result["age_days"] is None

    def test_age_days_not_negative(self) -> None:
        video = {
            "video_id": "v1",
            "title": "T",
            "tags": [],
            "published_at": "2099-01-01T00:00:00Z",  # future
        }
        result = transform_video(video)
        assert result["age_days"] == 0


class TestTransformChannel:
    def test_strips_whitespace_from_title(self) -> None:
        channel = {"channel_id": "c1", "title": "  Artist  "}
        result = transform_channel(channel)
        assert result["title"] == "Artist"

    def test_cleans_description(self) -> None:
        channel = {
            "channel_id": "c1",
            "title": "T",
            "description": "  Line 1   Line 2  ",
        }
        result = transform_channel(channel)
        assert result["description"] == "Line 1 Line 2"

    def test_returns_new_dict(self) -> None:
        channel = {"channel_id": "c1", "title": "T"}
        result = transform_channel(channel)
        assert result is not channel


class TestCleanText:
    @pytest.mark.parametrize(
        "input_text,expected",
        [
            ("  hello  ", "hello"),
            ("a  b  c", "a b c"),
            ("\t tab \n newline \t", "tab newline"),
            ("", ""),
            ("no changes", "no changes"),
        ],
    )
    def test_clean_text_cases(self, input_text: str, expected: str) -> None:
        assert _clean_text(input_text) == expected


class TestNormalizeTags:
    def test_empty_list_returns_empty(self) -> None:
        assert _normalize_tags([]) == []

    def test_deduplicates_case_insensitive(self) -> None:
        result = _normalize_tags(["VPOP", "vpop", "Vpop"])
        assert result == ["vpop"]

    def test_removes_empty_strings(self) -> None:
        result = _normalize_tags(["", "vpop", " "])
        assert result == ["vpop"]


class TestComputeAgeDays:
    def test_past_date_returns_positive_days(self) -> None:
        age = _compute_age_days("2020-01-01T00:00:00Z")
        assert age is not None
        assert age > 0

    def test_none_input_returns_none(self) -> None:
        assert _compute_age_days(None) is None

    def test_invalid_string_returns_none(self) -> None:
        assert _compute_age_days("not-a-date") is None

    def test_future_date_returns_zero(self) -> None:
        assert _compute_age_days("2099-12-31T00:00:00Z") == 0
