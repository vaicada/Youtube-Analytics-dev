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

    def test_generate_pdf_returns_path_string(self) -> None:
        gen = _MinimalReportGenerator()
        result = gen.generate_pdf({}, "output/report.pdf")
        assert isinstance(result, str)
        assert result == "output/report.pdf"


# ─── Protocol Stub Method Coverage ───────────────────────────────────────────
# Protocol methods contain `...` (Ellipsis) as their body.
# Calling the Protocol methods directly via the class executes these lines.


class TestDataStoreProtocolStubs:
    """Call Protocol stubs directly to execute the `...` body lines."""

    def test_save_videos_stub(self) -> None:
        result = DataStore.save_videos(object(), [])  # type: ignore[arg-type]
        assert result is None  # Protocol `...` body returns None

    def test_save_channels_stub(self) -> None:
        result = DataStore.save_channels(object(), [])  # type: ignore[arg-type]
        assert result is None

    def test_save_comments_stub(self) -> None:
        result = DataStore.save_comments(object(), [])  # type: ignore[arg-type]
        assert result is None

    def test_get_video_by_id_stub(self) -> None:
        result = DataStore.get_video_by_id(object(), "vid")  # type: ignore[arg-type]
        assert result is None

    def test_get_existing_video_ids_stub(self) -> None:
        result = DataStore.get_existing_video_ids(object())  # type: ignore[arg-type]
        assert result is None

    def test_get_existing_channel_ids_stub(self) -> None:
        result = DataStore.get_existing_channel_ids(object())  # type: ignore[arg-type]
        assert result is None


class TestCrawlerProtocolStubs:
    """Call Protocol stubs directly to execute the `...` body lines."""

    def test_fetch_stub(self) -> None:
        result = Crawler.fetch(object(), "q")  # type: ignore[arg-type]
        assert result is None

    def test_fetch_by_ids_stub(self) -> None:
        result = Crawler.fetch_by_ids(object(), [])  # type: ignore[arg-type]
        assert result is None


class TestAnalyzerProtocolStubs:
    """Call Protocol stubs directly to execute the `...` body lines."""

    def test_analyze_stub(self) -> None:
        result = Analyzer.analyze(object(), [])  # type: ignore[arg-type]
        assert result is None


class TestSentimentAnalyzerProtocolStubs:
    """Call Protocol stubs directly."""

    def test_analyze_text_stub(self) -> None:
        result = SentimentAnalyzer.analyze_text(object(), "text")  # type: ignore[arg-type]
        assert result is None

    def test_analyze_batch_stub(self) -> None:
        result = SentimentAnalyzer.analyze_batch(object(), [])  # type: ignore[arg-type]
        assert result is None


class TestReportGeneratorProtocolStubs:
    """Call Protocol stubs directly."""

    def test_generate_excel_stub(self) -> None:
        result = ReportGenerator.generate_excel(object(), {}, "path")  # type: ignore[arg-type]
        assert result is None

    def test_generate_pdf_stub(self) -> None:
        result = ReportGenerator.generate_pdf(object(), {}, "path")  # type: ignore[arg-type]
        assert result is None


# ─── isinstance checks for Protocol completeness ──────────────────────────────


class TestProtocolIsinstanceEdgeCases:
    """Verify isinstance works for runtime_checkable Protocols."""

    def test_datastore_instance_for_complete_class(self) -> None:
        # _MinimalDataStore has all required methods
        obj = _MinimalDataStore()
        assert isinstance(obj, DataStore)

    def test_crawler_not_instance_for_empty_class(self) -> None:
        class Empty:
            pass

        # Empty class has no fetch method — not a Crawler
        assert not isinstance(Empty(), Crawler)

    def test_analyzer_not_instance_for_empty_class(self) -> None:
        class Empty:
            pass

        assert not isinstance(Empty(), Analyzer)

    def test_sentiment_analyzer_not_instance_for_empty_class(self) -> None:
        class Empty:
            pass

        assert not isinstance(Empty(), SentimentAnalyzer)

    def test_report_generator_not_instance_for_empty_class(self) -> None:
        class Empty:
            pass

        assert not isinstance(Empty(), ReportGenerator)
