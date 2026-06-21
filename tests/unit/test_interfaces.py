"""Unit tests for src/interfaces.py.

Tests that Protocol interfaces are correctly defined and that mock
implementations satisfy them (structural subtyping check).
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

from src.interfaces import (
    Analyzer,
    Crawler,
    DataStore,
    ReportGenerator,
    SentimentAnalyzer,
)

# ─── Minimal Implementations (Structural Conformance) ────────────────────────


class _MinimalDataStore:
    """Minimal concrete DataStore for testing Protocol conformance."""

    def save_videos(self, videos: list[dict[str, Any]]) -> int:
        return len(videos)

    def save_channels(self, channels: list[dict[str, Any]]) -> int:
        return len(channels)

    def save_comments(self, comments: list[dict[str, Any]]) -> int:
        return len(comments)

    def get_video_by_id(self, video_id: str) -> dict[str, Any] | None:
        return None

    def get_existing_video_ids(self) -> set[str]:
        return set()

    def get_existing_channel_ids(self) -> set[str]:
        return set()


class _MinimalCrawler:
    """Minimal concrete Crawler for testing Protocol conformance."""

    def fetch(self, query: str, max_results: int = 50) -> list[dict[str, Any]]:
        return []

    def fetch_by_ids(self, ids: list[str]) -> list[dict[str, Any]]:
        return []


class _MinimalAnalyzer:
    """Minimal concrete Analyzer for testing Protocol conformance."""

    def analyze(self, data: list[dict[str, Any]]) -> dict[str, Any]:
        return {}


class _MinimalSentimentAnalyzer:
    """Minimal concrete SentimentAnalyzer for testing Protocol conformance."""

    def analyze_text(self, text: str, language: str = "vi") -> dict[str, Any]:
        return {"label": "neutral", "score": 0.0}

    def analyze_batch(
        self,
        texts: list[str],
        language: str = "vi",
    ) -> list[dict[str, Any]]:
        return [{"label": "neutral", "score": 0.0} for _ in texts]


class _MinimalReportGenerator:
    """Minimal concrete ReportGenerator for testing Protocol conformance."""

    def generate_excel(self, data: dict[str, Any], output_path: str) -> str:
        return output_path

    def generate_pdf(self, data: dict[str, Any], output_path: str) -> str:
        return output_path


# ─── Protocol Conformance Tests ───────────────────────────────────────────────


class TestDataStoreProtocol:
    """Verify DataStore Protocol is satisfied by minimal implementation."""

    def test_minimal_implementation_satisfies_protocol(self) -> None:
        store = _MinimalDataStore()
        assert isinstance(store, DataStore)

    def test_save_videos_returns_int(self) -> None:
        store = _MinimalDataStore()
        result = store.save_videos([{"video_id": "v1"}])
        assert isinstance(result, int)

    def test_save_channels_returns_int(self) -> None:
        store = _MinimalDataStore()
        result = store.save_channels([{"channel_id": "c1"}])
        assert isinstance(result, int)

    def test_get_existing_video_ids_returns_set(self) -> None:
        store = _MinimalDataStore()
        result = store.get_existing_video_ids()
        assert isinstance(result, set)

    def test_get_video_by_id_returns_none_when_not_found(self) -> None:
        store = _MinimalDataStore()
        result = store.get_video_by_id("nonexistent")
        assert result is None

    def test_mock_satisfies_protocol(self) -> None:
        """MagicMock can be used as DataStore in tests."""
        mock_store = MagicMock(spec=_MinimalDataStore)
        mock_store.get_existing_video_ids.return_value = {"vid_001"}
        assert mock_store.get_existing_video_ids() == {"vid_001"}


class TestCrawlerProtocol:
    """Verify Crawler Protocol is satisfied by minimal implementation."""

    def test_minimal_implementation_satisfies_protocol(self) -> None:
        crawler = _MinimalCrawler()
        assert isinstance(crawler, Crawler)

    def test_fetch_returns_list(self) -> None:
        crawler = _MinimalCrawler()
        result = crawler.fetch(query="vpop", max_results=10)
        assert isinstance(result, list)

    def test_fetch_by_ids_returns_list(self) -> None:
        crawler = _MinimalCrawler()
        result = crawler.fetch_by_ids(["id1", "id2"])
        assert isinstance(result, list)


class TestAnalyzerProtocol:
    """Verify Analyzer Protocol is satisfied by minimal implementation."""

    def test_minimal_implementation_satisfies_protocol(self) -> None:
        analyzer = _MinimalAnalyzer()
        assert isinstance(analyzer, Analyzer)

    def test_analyze_returns_dict(self) -> None:
        analyzer = _MinimalAnalyzer()
        result = analyzer.analyze([{"video_id": "v1"}])
        assert isinstance(result, dict)


class TestSentimentAnalyzerProtocol:
    """Verify SentimentAnalyzer Protocol is satisfied."""

    def test_minimal_implementation_satisfies_protocol(self) -> None:
        analyzer = _MinimalSentimentAnalyzer()
        assert isinstance(analyzer, SentimentAnalyzer)

    def test_analyze_text_returns_dict_with_label_and_score(self) -> None:
        analyzer = _MinimalSentimentAnalyzer()
        result = analyzer.analyze_text("Bài hát hay quá!", language="vi")
        assert "label" in result
        assert "score" in result
        assert result["label"] in ("positive", "negative", "neutral")

    def test_analyze_batch_returns_list_same_length(self) -> None:
        analyzer = _MinimalSentimentAnalyzer()
        texts = ["text1", "text2", "text3"]
        results = analyzer.analyze_batch(texts)
        assert len(results) == len(texts)


class TestReportGeneratorProtocol:
    """Verify ReportGenerator Protocol is satisfied."""

    def test_minimal_implementation_satisfies_protocol(self) -> None:
        gen = _MinimalReportGenerator()
        assert isinstance(gen, ReportGenerator)

    def test_generate_excel_returns_path_string(self) -> None:
        gen = _MinimalReportGenerator()
        result = gen.generate_excel({}, "output/report.xlsx")
        assert isinstance(result, str)
        assert result == "output/report.xlsx"
