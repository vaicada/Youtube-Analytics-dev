"""Protocol-based interfaces for the YouTube Music Analytics project.

Using Protocol (structural subtyping) allows:
- Swapping implementations without changing business logic
  (e.g., SQLite → PostgreSQL, mock → real in tests)
- Clear contracts between layers
- Easy mocking in tests without inheritance

Usage:
    from src.interfaces import DataStore, Crawler, Analyzer
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

# ─── Data Storage Interface ───────────────────────────────────────────────────


@runtime_checkable
class DataStore(Protocol):
    """Abstract interface for data persistence.

    Any class implementing these methods can be used as a DataStore,
    whether backed by SQLite, PostgreSQL, or an in-memory dict (for tests).
    """

    def save_videos(self, videos: list[dict[str, Any]]) -> int:
        """Upsert a list of video dicts. Returns count of NEW records inserted."""
        ...

    def save_channels(self, channels: list[dict[str, Any]]) -> int:
        """Upsert a list of channel dicts. Returns count of NEW records inserted."""
        ...

    def save_comments(self, comments: list[dict[str, Any]]) -> int:
        """Insert a list of comment dicts. Returns count inserted."""
        ...

    def get_video_by_id(self, video_id: str) -> dict[str, Any] | None:
        """Fetch a single video by its YouTube ID. Returns None if not found."""
        ...

    def get_existing_video_ids(self) -> set[str]:
        """Return the set of all video_ids already in storage (for deduplication)."""
        ...

    def get_existing_channel_ids(self) -> set[str]:
        """Return the set of all channel_ids already in storage."""
        ...


# ─── Crawler Interface ────────────────────────────────────────────────────────


@runtime_checkable
class Crawler(Protocol):
    """Abstract interface for data crawlers."""

    def fetch(self, query: str, max_results: int = 50) -> list[dict[str, Any]]:
        """Fetch raw records matching the query. Returns list of raw API dicts."""
        ...

    def fetch_by_ids(self, ids: list[str]) -> list[dict[str, Any]]:
        """Fetch raw records for specific IDs (batch mode). Returns raw API dicts."""
        ...


# ─── Analyzer Interface ───────────────────────────────────────────────────────


@runtime_checkable
class Analyzer(Protocol):
    """Abstract interface for analysis modules."""

    def analyze(self, data: list[dict[str, Any]]) -> dict[str, Any]:
        """Run analysis on data. Returns a dict with analysis results."""
        ...


# ─── Sentiment Analyzer Interface ─────────────────────────────────────────────


@runtime_checkable
class SentimentAnalyzer(Protocol):
    """Abstract interface for sentiment analysis (supports VI and EN)."""

    def analyze_text(self, text: str, language: str = "vi") -> dict[str, Any]:
        """Analyze sentiment of a single text.

        Returns:
            {"label": "positive"|"negative"|"neutral", "score": float[-1, 1]}
        """
        ...

    def analyze_batch(
        self,
        texts: list[str],
        language: str = "vi",
    ) -> list[dict[str, Any]]:
        """Analyze sentiment for a batch of texts efficiently."""
        ...


# ─── Report Generator Interface ───────────────────────────────────────────────


@runtime_checkable
class ReportGenerator(Protocol):
    """Abstract interface for report generation."""

    def generate_excel(
        self,
        data: dict[str, Any],
        output_path: str,
    ) -> str:
        """Generate an Excel report. Returns the output file path."""
        ...

    def generate_pdf(
        self,
        data: dict[str, Any],
        output_path: str,
    ) -> str:
        """Generate a PDF report. Returns the output file path."""
        ...
