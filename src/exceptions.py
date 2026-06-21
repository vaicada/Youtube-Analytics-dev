"""Custom exception hierarchy for the YouTube Music Analytics project.

All exceptions inherit from AppError to allow broad catching at the
application boundary while still enabling specific handling per layer.

Usage:
    from src.exceptions import APIQuotaExceededError, DataValidationError
    raise APIQuotaExceededError("Daily quota of 10,000 units exceeded")
"""


class AppError(Exception):
    """Base exception for the entire application.

    Catch this at the top level to handle any application error.
    """


# ─── Crawler Exceptions ───────────────────────────────────────────────────────


class CrawlerError(AppError):
    """Base exception for errors in the crawler layer."""


class APIQuotaExceededError(CrawlerError):
    """Raised when the YouTube API daily quota (10,000 units) is exhausted.

    When caught, the crawler should stop immediately and schedule
    a retry for the next day.
    """


class APIRateLimitError(CrawlerError):
    """Raised when the API returns 429 Too Many Requests.

    The caller should apply exponential backoff before retrying.
    """


class APIResponseError(CrawlerError):
    """Raised when the API returns an unexpected HTTP error (not 429/503)."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        super().__init__(f"HTTP {status_code}: {message}")


class CrawlerConfigError(CrawlerError):
    """Raised when crawler configuration is invalid or missing."""


# ─── ETL / Validation Exceptions ─────────────────────────────────────────────


class ETLError(AppError):
    """Base exception for errors in the ETL pipeline."""


class DataValidationError(ETLError):
    """Raised when raw API data fails schema validation.

    The invalid data should be logged and skipped — do not crash the pipeline.
    """

    def __init__(self, field: str, value: object, reason: str) -> None:
        self.field = field
        self.value = value
        msg = f"Validation failed for field '{field}': {reason} (got: {value!r})"
        super().__init__(msg)


class TransformationError(ETLError):
    """Raised when data transformation fails (e.g., type coercion error)."""


# ─── Database Exceptions ──────────────────────────────────────────────────────


class DatabaseError(AppError):
    """Base exception for database operations."""


class DuplicateRecordError(DatabaseError):
    """Raised when attempting to insert a record that already exists."""

    def __init__(self, record_id: str) -> None:
        self.record_id = record_id
        super().__init__(f"Record already exists: {record_id!r}")


class RecordNotFoundError(DatabaseError):
    """Raised when a queried record does not exist."""

    def __init__(self, record_id: str) -> None:
        self.record_id = record_id
        super().__init__(f"Record not found: {record_id!r}")


# ─── Analysis Exceptions ──────────────────────────────────────────────────────


class AnalysisError(AppError):
    """Base exception for errors in the analysis layer."""


class InsufficientDataError(AnalysisError):
    """Raised when there is not enough data to perform an analysis."""

    def __init__(self, required: int, actual: int) -> None:
        super().__init__(f"Insufficient data: need {required} records, got {actual}")


class SentimentModelError(AnalysisError):
    """Raised when the sentiment model fails to load or run inference."""


# ─── Config Exceptions ────────────────────────────────────────────────────────


class ConfigError(AppError):
    """Raised when application configuration is invalid or missing."""

    def __init__(self, key: str) -> None:
        self.key = key
        super().__init__(f"Missing or invalid configuration key: '{key}'")
