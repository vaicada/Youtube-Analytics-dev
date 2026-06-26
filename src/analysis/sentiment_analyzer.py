"""Sentiment analysis module for YouTube Music Analytics.

Supports two languages:
- Vietnamese: underthesea (preferred) → keyword fallback
- English:    transformers pipeline (preferred) → keyword fallback

Both backends are optional — the module degrades gracefully when the
heavy NLP dependencies are not installed.

Usage:
    from src.analysis.sentiment_analyzer import SentimentAnalyzer, analyze_batch

    analyzer = SentimentAnalyzer()
    result   = analyzer.analyze("Bài hát này hay lắm!")
    # SentimentResult(text='...', label=<SentimentLabel.POSITIVE>,
    # score=0.9, language='vi')

    results = analyze_batch(["great song", "bài hát tệ"])
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Optional heavy dependencies — degrade gracefully when absent
# ---------------------------------------------------------------------------

try:
    import underthesea  # type: ignore[import]

    _HAS_UNDERTHESEA = True
except ImportError:
    underthesea = None  # type: ignore[assignment]
    _HAS_UNDERTHESEA = False
    logger.debug(
        "underthesea not installed — Vietnamese sentiment uses keyword fallback"
    )

try:
    from transformers import pipeline as _transformers_pipeline  # type: ignore[import]

    _en_pipeline = _transformers_pipeline(
        "sentiment-analysis",
        model="distilbert-base-uncased-finetuned-sst-2-english",
    )
    _HAS_TRANSFORMERS = True
except Exception:
    _en_pipeline = None  # type: ignore[assignment]
    _HAS_TRANSFORMERS = False
    logger.debug("transformers not available — English sentiment uses keyword fallback")


# ---------------------------------------------------------------------------
# Domain types
# ---------------------------------------------------------------------------


class SentimentLabel(StrEnum):
    """Three-class sentiment label."""

    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


@dataclass(frozen=True)
class SentimentResult:
    """Immutable result of sentiment analysis for a single text.

    Attributes:
        text: Original input text.
        label: SentimentLabel enum value.
        score: Confidence score in [0.0, 1.0].
        language: Detected language code ('vi', 'en', 'unknown').
    """

    text: str
    label: SentimentLabel
    score: float
    language: str


# ---------------------------------------------------------------------------
# Keyword dictionaries (fallback when NLP models unavailable)
# ---------------------------------------------------------------------------

_POSITIVE_EN = frozenset(
    [
        "amazing",
        "awesome",
        "beautiful",
        "best",
        "brilliant",
        "cool",
        "excellent",
        "fantastic",
        "good",
        "great",
        "incredible",
        "love",
        "lovely",
        "magnificent",
        "nice",
        "outstanding",
        "perfect",
        "superb",
        "wonderful",
        "wow",
    ]
)
_NEGATIVE_EN = frozenset(
    [
        "awful",
        "bad",
        "boring",
        "disappointing",
        "dislike",
        "dull",
        "hate",
        "horrible",
        "mediocre",
        "poor",
        "rubbish",
        "sad",
        "terrible",
        "ugly",
        "waste",
        "worst",
    ]
)

_POSITIVE_VI = frozenset(
    [
        "hay",
        "tuyệt",
        "tuyệt vời",
        "đỉnh",
        "xuất sắc",
        "yêu",
        "thích",
        "tốt",
        "đẹp",
        "hoàn hảo",
        "amazing",
        "cảm xúc",
        "nghe mãi",
        "nghe hoài",
        "chill",
        "chất",
        "xúc động",
    ]
)
_NEGATIVE_VI = frozenset(
    [
        "tệ",
        "dở",
        "chán",
        "buồn",
        "thất vọng",
        "kém",
        "nhạt",
        "không hay",
        "dở ẹc",
        "xấu",
        "tệ hại",
        "boring",
    ]
)

# Vietnamese character ranges for simple language detection
_VI_PATTERN = re.compile(
    r"[àáâãèéêìíòóôõùúýăđơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Language detection (lightweight heuristic)
# ---------------------------------------------------------------------------


def detect_language(text: str) -> str:
    """Heuristically detect language: 'vi', 'en', or 'unknown'.

    Uses Vietnamese diacritics as a signal. Falls back to 'en' for
    ASCII-dominant text and 'unknown' for empty/unrecognisable input.

    Args:
        text: Input string to classify.

    Returns:
        Language code string.
    """
    if not text or not text.strip():
        return "unknown"

    vi_chars = len(_VI_PATTERN.findall(text))
    total_chars = len(text.replace(" ", ""))

    if total_chars == 0:
        return "unknown"

    vi_ratio = vi_chars / total_chars
    return "vi" if vi_ratio > 0.05 else "en"  # noqa: PLR2004


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def analyze_batch(
    texts: list[str],
    *,
    analyzer: SentimentAnalyzer | None = None,
) -> list[SentimentResult]:
    """Analyze sentiment for a list of texts.

    Args:
        texts: List of input strings.
        analyzer: Optional pre-configured SentimentAnalyzer instance.
                  A default instance is created if not provided.

    Returns:
        List of SentimentResult in the same order as *texts*.
    """
    if not texts:
        return []
    _analyzer = analyzer or SentimentAnalyzer()
    return [_analyzer.analyze(t) for t in texts]


# ---------------------------------------------------------------------------
# SentimentAnalyzer class
# ---------------------------------------------------------------------------


class SentimentAnalyzer:
    """Multi-language sentiment analyzer.

    Routing:
        Vietnamese text → underthesea (if installed) → keyword fallback
        English text    → transformers (if installed) → keyword fallback
        Unknown / empty → NEUTRAL with score 0.0

    Example:
        >>> sa = SentimentAnalyzer()
        >>> r = sa.analyze("This song is amazing!")
        >>> r.label
        <SentimentLabel.POSITIVE: 'positive'>
    """

    def analyze(self, text: str) -> SentimentResult:
        """Analyze a single text and return a SentimentResult.

        Args:
            text: Input text.

        Returns:
            Immutable SentimentResult.
        """
        if not text or not text.strip():
            return SentimentResult(
                text=text,
                label=SentimentLabel.NEUTRAL,
                score=0.0,
                language="unknown",
            )

        language = detect_language(text)

        if language == "vi":
            return self._analyze_vietnamese(text)
        else:
            return self._analyze_english(text)

    # ------------------------------------------------------------------
    # Language-specific backends
    # ------------------------------------------------------------------

    def _analyze_vietnamese(self, text: str) -> SentimentResult:
        """Analyze Vietnamese text.

        Uses underthesea if available, otherwise keyword fallback.
        """
        if _HAS_UNDERTHESEA:
            try:
                raw = underthesea.sentiment(text)
                return self._parse_underthesea_result(text, raw)
            except Exception as exc:
                logger.warning("underthesea failed for text=%r: %s", text[:50], exc)

        return self._keyword_fallback(text, language="vi")

    def _analyze_english(self, text: str) -> SentimentResult:
        """Analyze English text.

        Uses transformers pipeline if available, otherwise keyword fallback.
        """
        if _HAS_TRANSFORMERS and _en_pipeline is not None:
            try:
                outputs: list[dict[str, Any]] = _en_pipeline(text[:512])
                label_str = outputs[0]["label"].upper()
                score = float(outputs[0]["score"])
                label = (
                    SentimentLabel.POSITIVE
                    if "POS" in label_str
                    else SentimentLabel.NEGATIVE
                )
                return SentimentResult(
                    text=text, label=label, score=score, language="en"
                )
            except Exception as exc:
                logger.warning("transformers failed for text=%r: %s", text[:50], exc)

        return self._keyword_fallback(text, language="en")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_underthesea_result(
        text: str, raw: Any  # noqa: ANN401
    ) -> SentimentResult:
        """Convert underthesea output to SentimentResult."""
        raw_str = str(raw).lower() if raw else ""
        if "positive" in raw_str:
            label, score = SentimentLabel.POSITIVE, 0.85
        elif "negative" in raw_str:
            label, score = SentimentLabel.NEGATIVE, 0.85
        else:
            label, score = SentimentLabel.NEUTRAL, 0.5
        return SentimentResult(text=text, label=label, score=score, language="vi")

    def _keyword_fallback(self, text: str, *, language: str) -> SentimentResult:
        """Simple keyword-based sentiment as fallback.

        Args:
            text: Input text.
            language: 'vi' or 'en' — selects the keyword dictionary.

        Returns:
            SentimentResult with language set to *language*.
        """
        lowered = text.lower()

        pos_keywords = _POSITIVE_VI if language == "vi" else _POSITIVE_EN
        neg_keywords = _NEGATIVE_VI if language == "vi" else _NEGATIVE_EN

        pos_hits = sum(1 for kw in pos_keywords if kw in lowered)
        neg_hits = sum(1 for kw in neg_keywords if kw in lowered)

        if pos_hits > neg_hits:
            label = SentimentLabel.POSITIVE
            score = min(0.5 + pos_hits * 0.1, 1.0)
        elif neg_hits > pos_hits:
            label = SentimentLabel.NEGATIVE
            score = min(0.5 + neg_hits * 0.1, 1.0)
        else:
            label = SentimentLabel.NEUTRAL
            score = 0.5

        return SentimentResult(text=text, label=label, score=score, language=language)
