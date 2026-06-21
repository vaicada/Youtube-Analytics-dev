"""Unit tests for src/crawler/filters.py — VideoFilter and FilterConfig."""

from __future__ import annotations

import pytest

from src.crawler.filters import MUSIC_CATEGORY_ID, FilterConfig, VideoFilter

# ─── Helpers ──────────────────────────────────────────────────────────────────


def _video(**overrides) -> dict:
    """Return a minimal valid video dict, optionally overriding fields."""
    base = {
        "video_id": "vid_001",
        "title": "Bài Hát Test | Test Song",
        "category_id": MUSIC_CATEGORY_ID,
        "language": "vi",
        "view_count": 10_000,
        "duration_seconds": 210,
    }
    return {**base, **overrides}


# ─── FilterConfig defaults ─────────────────────────────────────────────────────


class TestFilterConfigDefaults:
    def test_default_required_category_is_music(self) -> None:
        config = FilterConfig()
        assert MUSIC_CATEGORY_ID in config.required_categories

    def test_default_language_filter_empty_means_all_allowed(self) -> None:
        config = FilterConfig()
        assert not config.allowed_languages

    def test_default_no_blocked_keywords(self) -> None:
        config = FilterConfig()
        assert not config.blocked_keywords

    def test_frozen_config_immutable(self) -> None:
        config = FilterConfig()
        with pytest.raises((AttributeError, TypeError)):
            config.min_view_count = 999  # type: ignore[misc]


# ─── Category filter ──────────────────────────────────────────────────────────


class TestCategoryFilter:
    def test_keeps_music_category(self) -> None:
        filt = VideoFilter(FilterConfig(required_categories=frozenset({10})))
        assert filt.should_keep(_video(category_id=10))

    def test_rejects_non_music_category(self) -> None:
        filt = VideoFilter(FilterConfig(required_categories=frozenset({10})))
        assert not filt.should_keep(_video(category_id=1))  # Film & Animation

    def test_empty_required_categories_keeps_all(self) -> None:
        filt = VideoFilter(FilterConfig(required_categories=frozenset()))
        assert filt.should_keep(_video(category_id=999))

    def test_none_category_rejected_when_filter_active(self) -> None:
        filt = VideoFilter(FilterConfig(required_categories=frozenset({10})))
        assert not filt.should_keep(_video(category_id=None))


# ─── Language filter ──────────────────────────────────────────────────────────


class TestLanguageFilter:
    def test_keeps_allowed_language(self) -> None:
        config = FilterConfig(
            required_categories=frozenset(),
            allowed_languages=frozenset({"vi", "en"}),
        )
        assert VideoFilter(config).should_keep(_video(language="vi"))
        assert VideoFilter(config).should_keep(_video(language="en"))

    def test_rejects_non_allowed_language(self) -> None:
        config = FilterConfig(
            required_categories=frozenset(),
            allowed_languages=frozenset({"vi"}),
        )
        assert not VideoFilter(config).should_keep(_video(language="ko"))

    def test_none_language_kept_when_filter_active(self) -> None:
        """Videos without a language tag pass through (unknown language is OK)."""
        config = FilterConfig(
            required_categories=frozenset(),
            allowed_languages=frozenset({"vi"}),
        )
        assert VideoFilter(config).should_keep(_video(language=None))

    def test_empty_allowed_languages_keeps_all(self) -> None:
        config = FilterConfig(
            required_categories=frozenset(),
            allowed_languages=frozenset(),
        )
        assert VideoFilter(config).should_keep(_video(language="ja"))


# ─── Keyword filter ───────────────────────────────────────────────────────────


class TestKeywordFilter:
    def test_rejects_blocked_keyword_in_title(self) -> None:
        config = FilterConfig(
            required_categories=frozenset(),
            blocked_keywords=frozenset({"casino", "gamble"}),
        )
        filt = VideoFilter(config)
        assert not filt.should_keep(_video(title="Casino Night Music Mix"))
        assert not filt.should_keep(_video(title="Best Gamble Beats 2024"))

    def test_keeps_clean_title(self) -> None:
        config = FilterConfig(
            required_categories=frozenset(),
            blocked_keywords=frozenset({"casino"}),
        )
        assert VideoFilter(config).should_keep(_video(title="Bài Hát Hay Nhất"))

    def test_keyword_matching_is_case_insensitive(self) -> None:
        config = FilterConfig(
            required_categories=frozenset(),
            blocked_keywords=frozenset({"CASINO"}),
        )
        assert not VideoFilter(config).should_keep(_video(title="casino royale"))

    def test_empty_blocked_keywords_keeps_all(self) -> None:
        config = FilterConfig(
            required_categories=frozenset(), blocked_keywords=frozenset()
        )
        assert VideoFilter(config).should_keep(_video(title="anything goes"))


# ─── View count filter ────────────────────────────────────────────────────────


class TestViewCountFilter:
    def test_keeps_video_above_minimum(self) -> None:
        config = FilterConfig(required_categories=frozenset(), min_view_count=1000)
        assert VideoFilter(config).should_keep(_video(view_count=5000))

    def test_rejects_video_below_minimum(self) -> None:
        config = FilterConfig(required_categories=frozenset(), min_view_count=1000)
        assert not VideoFilter(config).should_keep(_video(view_count=100))

    def test_keeps_video_exactly_at_minimum(self) -> None:
        config = FilterConfig(required_categories=frozenset(), min_view_count=1000)
        assert VideoFilter(config).should_keep(_video(view_count=1000))

    def test_zero_minimum_keeps_all(self) -> None:
        config = FilterConfig(required_categories=frozenset(), min_view_count=0)
        assert VideoFilter(config).should_keep(_video(view_count=0))


# ─── Duration filter ──────────────────────────────────────────────────────────


class TestDurationFilter:
    def test_keeps_video_within_range(self) -> None:
        config = FilterConfig(
            required_categories=frozenset(),
            min_duration_seconds=60,
            max_duration_seconds=600,
        )
        assert VideoFilter(config).should_keep(_video(duration_seconds=300))

    def test_rejects_video_below_min_duration(self) -> None:
        config = FilterConfig(required_categories=frozenset(), min_duration_seconds=60)
        assert not VideoFilter(config).should_keep(_video(duration_seconds=30))

    def test_rejects_video_above_max_duration(self) -> None:
        config = FilterConfig(required_categories=frozenset(), max_duration_seconds=600)
        assert not VideoFilter(config).should_keep(_video(duration_seconds=700))

    def test_none_duration_always_kept(self) -> None:
        config = FilterConfig(
            required_categories=frozenset(),
            min_duration_seconds=60,
            max_duration_seconds=600,
        )
        assert VideoFilter(config).should_keep(_video(duration_seconds=None))

    def test_zero_bounds_means_no_duration_filter(self) -> None:
        config = FilterConfig(
            required_categories=frozenset(),
            min_duration_seconds=0,
            max_duration_seconds=0,
        )
        assert VideoFilter(config).should_keep(_video(duration_seconds=9999))


# ─── filter_batch ─────────────────────────────────────────────────────────────


class TestFilterBatch:
    def test_filter_batch_returns_only_kept(self) -> None:
        config = FilterConfig(required_categories=frozenset({10}))
        filt = VideoFilter(config)
        videos = [
            _video(video_id="v1", category_id=10),  # keep
            _video(video_id="v2", category_id=1),  # reject
            _video(video_id="v3", category_id=10),  # keep
        ]
        result = filt.filter_batch(videos)
        assert len(result) == 2
        assert all(v["category_id"] == 10 for v in result)

    def test_filter_batch_empty_input(self) -> None:
        filt = VideoFilter()
        assert filt.filter_batch([]) == []

    def test_filter_batch_all_rejected(self) -> None:
        config = FilterConfig(required_categories=frozenset({10}))
        filt = VideoFilter(config)
        videos = [_video(category_id=99), _video(category_id=1)]
        assert filt.filter_batch(videos) == []

    def test_filter_batch_all_kept(self) -> None:
        config = FilterConfig(required_categories=frozenset())
        filt = VideoFilter(config)
        videos = [_video(video_id=f"v{i}") for i in range(5)]
        assert len(filt.filter_batch(videos)) == 5


# ─── Default config (no args) ─────────────────────────────────────────────────


class TestDefaultVideoFilter:
    def test_default_filter_keeps_music_video(self) -> None:
        filt = VideoFilter()
        assert filt.should_keep(_video(category_id=10))

    def test_default_filter_rejects_non_music(self) -> None:
        filt = VideoFilter()
        assert not filt.should_keep(_video(category_id=22))  # People & Blogs
