"""Unit tests for sentiment_analyzer module.

All NLP models are mocked — tests run fast without installing
underthesea or transformers.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.analysis.sentiment_analyzer import (
    SentimentAnalyzer,
    SentimentLabel,
    SentimentResult,
    analyze_batch,
    detect_language,
)

# ---------------------------------------------------------------------------
# SentimentLabel enum
# ---------------------------------------------------------------------------


class TestSentimentLabel:
    def test_has_positive(self) -> None:
        assert SentimentLabel.POSITIVE.value == "positive"

    def test_has_negative(self) -> None:
        assert SentimentLabel.NEGATIVE.value == "negative"

    def test_has_neutral(self) -> None:
        assert SentimentLabel.NEUTRAL.value == "neutral"


# ---------------------------------------------------------------------------
# SentimentResult dataclass
# ---------------------------------------------------------------------------


class TestSentimentResult:
    def test_is_frozen(self) -> None:
        result = SentimentResult(
            text="test",
            label=SentimentLabel.POSITIVE,
            score=0.9,
            language="en",
        )
        with pytest.raises(Exception):  # frozen dataclass raises FrozenInstanceError
            result.score = 0.5  # type: ignore[misc]

    def test_score_in_range(self) -> None:
        result = SentimentResult(
            text="hello",
            label=SentimentLabel.NEUTRAL,
            score=0.5,
            language="en",
        )
        assert 0.0 <= result.score <= 1.0

    def test_label_is_sentiment_label_enum(self) -> None:
        result = SentimentResult(
            text="bad",
            label=SentimentLabel.NEGATIVE,
            score=0.8,
            language="vi",
        )
        assert isinstance(result.label, SentimentLabel)


# ---------------------------------------------------------------------------
# detect_language
# ---------------------------------------------------------------------------


class TestDetectLanguage:
    def test_returns_vi_for_vietnamese_text(self) -> None:
        lang = detect_language("Bài hát này rất hay và cảm xúc")
        assert lang == "vi"

    def test_returns_en_for_english_text(self) -> None:
        lang = detect_language("This song is absolutely amazing")
        assert lang == "en"

    def test_returns_unknown_for_empty_string(self) -> None:
        lang = detect_language("")
        assert lang == "unknown"

    def test_returns_string(self) -> None:
        lang = detect_language("test")
        assert isinstance(lang, str)


# ---------------------------------------------------------------------------
# SentimentAnalyzer.analyze (mocked backends)
# ---------------------------------------------------------------------------


class TestSentimentAnalyzerAnalyze:
    @patch("src.analysis.sentiment_analyzer.SentimentAnalyzer._analyze_vietnamese")
    def test_routes_vietnamese_to_vi_backend(self, mock_vi: MagicMock) -> None:
        mock_vi.return_value = SentimentResult(
            text="hay lắm", label=SentimentLabel.POSITIVE, score=0.9, language="vi"
        )
        analyzer = SentimentAnalyzer()
        result = analyzer.analyze("hay lắm")
        mock_vi.assert_called_once_with("hay lắm")
        assert result.language == "vi"

    @patch("src.analysis.sentiment_analyzer.SentimentAnalyzer._analyze_english")
    def test_routes_english_to_en_backend(self, mock_en: MagicMock) -> None:
        mock_en.return_value = SentimentResult(
            text="great song", label=SentimentLabel.POSITIVE, score=0.95, language="en"
        )
        analyzer = SentimentAnalyzer()
        result = analyzer.analyze("great song")
        mock_en.assert_called_once_with("great song")
        assert result.language == "en"

    def test_returns_sentiment_result(self) -> None:
        analyzer = SentimentAnalyzer()
        result = analyzer.analyze("test text")
        assert isinstance(result, SentimentResult)

    def test_empty_text_returns_neutral(self) -> None:
        analyzer = SentimentAnalyzer()
        result = analyzer.analyze("")
        assert result.label == SentimentLabel.NEUTRAL
        assert result.score == 0.0

    def test_score_is_between_0_and_1(self) -> None:
        analyzer = SentimentAnalyzer()
        result = analyzer.analyze("amazing beautiful wonderful")
        assert 0.0 <= result.score <= 1.0


# ---------------------------------------------------------------------------
# analyze_batch
# ---------------------------------------------------------------------------


class TestAnalyzeBatch:
    def test_returns_same_length_as_input(self) -> None:
        texts = ["great song", "bad music", "okay I guess"]
        results = analyze_batch(texts)
        assert len(results) == len(texts)

    def test_returns_list_of_sentiment_results(self) -> None:
        results = analyze_batch(["test"])
        assert all(isinstance(r, SentimentResult) for r in results)

    def test_empty_batch_returns_empty(self) -> None:
        assert analyze_batch([]) == []

    def test_batch_processes_mixed_languages(self) -> None:
        texts = ["great song", "Bài hát hay", "amazing"]
        results = analyze_batch(texts)
        assert len(results) == 3
        # At least one should be detected as Vietnamese
        languages = {r.language for r in results}
        assert "vi" in languages

    def test_batch_returns_correct_text_field(self) -> None:
        texts = ["hello world", "xin chào"]
        results = analyze_batch(texts)
        for i, result in enumerate(results):
            assert result.text == texts[i]


# ---------------------------------------------------------------------------
# SentimentAnalyzer._analyze_vietnamese (mock underthesea)
# ---------------------------------------------------------------------------


class TestVietnameseBackend:
    @patch("src.analysis.sentiment_analyzer._HAS_UNDERTHESEA", True)
    @patch("src.analysis.sentiment_analyzer.underthesea")
    def test_uses_underthesea_when_available(self, mock_ut: MagicMock) -> None:
        mock_ut.sentiment.return_value = "positive"
        analyzer = SentimentAnalyzer()
        result = analyzer._analyze_vietnamese("Bài hát hay quá")
        assert result.language == "vi"
        assert result.label in list(SentimentLabel)

    @patch("src.analysis.sentiment_analyzer._HAS_UNDERTHESEA", False)
    def test_falls_back_to_keyword_when_no_underthesea(self) -> None:
        analyzer = SentimentAnalyzer()
        result = analyzer._analyze_vietnamese("tuyệt vời quá")
        assert result.language == "vi"
        assert result.label in list(SentimentLabel)


# ---------------------------------------------------------------------------
# SentimentAnalyzer._analyze_english (mock transformers)
# ---------------------------------------------------------------------------


class TestEnglishBackend:
    @patch("src.analysis.sentiment_analyzer._HAS_TRANSFORMERS", True)
    @patch("src.analysis.sentiment_analyzer._en_pipeline")
    def test_uses_transformers_when_available(self, mock_pipe: MagicMock) -> None:
        mock_pipe.return_value = [{"label": "POSITIVE", "score": 0.98}]
        analyzer = SentimentAnalyzer()
        result = analyzer._analyze_english("amazing song")
        assert result.language == "en"
        assert result.label == SentimentLabel.POSITIVE
        assert abs(result.score - 0.98) < 0.01

    @patch("src.analysis.sentiment_analyzer._HAS_TRANSFORMERS", False)
    def test_falls_back_to_keyword_when_no_transformers(self) -> None:
        analyzer = SentimentAnalyzer()
        result = analyzer._analyze_english("amazing wonderful perfect")
        assert result.language == "en"
        assert result.label in list(SentimentLabel)


# ---------------------------------------------------------------------------
# Keyword fallback (no external dependencies)
# ---------------------------------------------------------------------------


class TestKeywordFallback:
    def test_positive_keywords_detected(self) -> None:
        analyzer = SentimentAnalyzer()
        result = analyzer._keyword_fallback(
            "great amazing wonderful beautiful", language="en"
        )
        assert result.label == SentimentLabel.POSITIVE

    def test_negative_keywords_detected(self) -> None:
        analyzer = SentimentAnalyzer()
        result = analyzer._keyword_fallback(
            "terrible awful horrible bad", language="en"
        )
        assert result.label == SentimentLabel.NEGATIVE

    def test_neutral_when_no_clear_signal(self) -> None:
        analyzer = SentimentAnalyzer()
        result = analyzer._keyword_fallback(
            "the video has some notes in it", language="en"
        )
        assert result.label == SentimentLabel.NEUTRAL

    def test_vietnamese_positive_keywords(self) -> None:
        analyzer = SentimentAnalyzer()
        result = analyzer._keyword_fallback("tuyệt vời hay quá", language="vi")
        assert result.label == SentimentLabel.POSITIVE

    def test_vietnamese_negative_keywords(self) -> None:
        analyzer = SentimentAnalyzer()
        result = analyzer._keyword_fallback("tệ quá dở ẹc chán", language="vi")
        assert result.label == SentimentLabel.NEGATIVE
