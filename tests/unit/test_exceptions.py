"""Unit tests for src/exceptions.py.

Tests the custom exception hierarchy — verifies correct inheritance chain,
meaningful error messages, and contextual attributes.
"""

from __future__ import annotations

import pytest

from src.exceptions import (
    AnalysisError,
    APIQuotaExceededError,
    APIRateLimitError,
    APIResponseError,
    AppError,
    ConfigError,
    CrawlerConfigError,
    CrawlerError,
    DatabaseError,
    DataValidationError,
    DuplicateRecordError,
    ETLError,
    InsufficientDataError,
    RecordNotFoundError,
    SentimentModelError,
    TransformationError,
)

# ─── Inheritance Chain Tests ──────────────────────────────────────────────────


class TestExceptionHierarchy:
    """Verify exceptions inherit from the correct parent classes."""

    def test_crawler_error_is_app_error(self) -> None:
        assert issubclass(CrawlerError, AppError)

    def test_api_quota_exceeded_is_crawler_error(self) -> None:
        assert issubclass(APIQuotaExceededError, CrawlerError)
        assert issubclass(APIQuotaExceededError, AppError)

    def test_api_rate_limit_is_crawler_error(self) -> None:
        assert issubclass(APIRateLimitError, CrawlerError)

    def test_api_response_error_is_crawler_error(self) -> None:
        assert issubclass(APIResponseError, CrawlerError)

    def test_etl_error_is_app_error(self) -> None:
        assert issubclass(ETLError, AppError)

    def test_data_validation_error_is_etl_error(self) -> None:
        assert issubclass(DataValidationError, ETLError)
        assert issubclass(DataValidationError, AppError)

    def test_transformation_error_is_etl_error(self) -> None:
        assert issubclass(TransformationError, ETLError)

    def test_database_error_is_app_error(self) -> None:
        assert issubclass(DatabaseError, AppError)

    def test_analysis_error_is_app_error(self) -> None:
        assert issubclass(AnalysisError, AppError)

    def test_insufficient_data_error_is_analysis_error(self) -> None:
        assert issubclass(InsufficientDataError, AnalysisError)

    def test_sentiment_model_error_is_analysis_error(self) -> None:
        assert issubclass(SentimentModelError, AnalysisError)


# ─── Message Content Tests ────────────────────────────────────────────────────


class TestExceptionMessages:
    """Verify error messages contain useful context."""

    def test_api_response_error_includes_status_code(self) -> None:
        err = APIResponseError(status_code=403, message="Forbidden")
        assert "403" in str(err)
        assert "Forbidden" in str(err)
        assert err.status_code == 403

    def test_data_validation_error_includes_field_and_reason(self) -> None:
        err = DataValidationError(
            field="view_count",
            value="not_a_number",
            reason="must be a non-negative integer",
        )
        assert "view_count" in str(err)
        assert "must be a non-negative integer" in str(err)
        assert "not_a_number" in str(err)
        assert err.field == "view_count"
        assert err.value == "not_a_number"

    def test_duplicate_record_error_includes_id(self) -> None:
        err = DuplicateRecordError(record_id="vid_123")
        assert "vid_123" in str(err)
        assert err.record_id == "vid_123"

    def test_record_not_found_error_includes_id(self) -> None:
        err = RecordNotFoundError(record_id="ch_456")
        assert "ch_456" in str(err)
        assert err.record_id == "ch_456"

    def test_insufficient_data_error_includes_counts(self) -> None:
        err = InsufficientDataError(required=100, actual=5)
        assert "100" in str(err)
        assert "5" in str(err)

    def test_config_error_includes_key_name(self) -> None:
        err = ConfigError(key="YOUTUBE_API_KEY")
        assert "YOUTUBE_API_KEY" in str(err)
        assert err.key == "YOUTUBE_API_KEY"


# ─── Catch-by-Parent Tests ────────────────────────────────────────────────────


class TestExceptionCatchability:
    """Verify exceptions can be caught by parent type."""

    def test_quota_exceeded_caught_as_crawler_error(self) -> None:
        with pytest.raises(CrawlerError):
            raise APIQuotaExceededError("quota exceeded")

    def test_quota_exceeded_caught_as_app_error(self) -> None:
        with pytest.raises(AppError):
            raise APIQuotaExceededError("quota exceeded")

    def test_validation_error_caught_as_etl_error(self) -> None:
        with pytest.raises(ETLError):
            raise DataValidationError("field", None, "reason")

    def test_validation_error_caught_as_app_error(self) -> None:
        with pytest.raises(AppError):
            raise DataValidationError("field", None, "reason")

    def test_database_error_caught_as_app_error(self) -> None:
        with pytest.raises(AppError):
            raise DuplicateRecordError("vid_001")

    def test_analysis_error_caught_as_app_error(self) -> None:
        with pytest.raises(AppError):
            raise InsufficientDataError(required=10, actual=0)


# ─── Concrete Raise Tests ─────────────────────────────────────────────────────


class TestExceptionRaising:
    """Verify exceptions can be raised and caught correctly."""

    def test_app_error_is_an_exception(self) -> None:
        with pytest.raises(Exception):
            raise AppError("base error")

    def test_crawler_config_error_is_crawler_error(self) -> None:
        with pytest.raises(CrawlerError):
            raise CrawlerConfigError("invalid config")
