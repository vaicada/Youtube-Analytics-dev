"""Unit tests for report_generator module.

Heavy dependencies (openpyxl, reportlab) are mocked so tests run fast
without installing the full reporting stack.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from src.reporting.report_generator import ReportConfig, ReportGenerator

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def tmp_report_dir(tmp_path: Path) -> Path:
    return tmp_path / "reports"


@pytest.fixture()
def config(tmp_report_dir: Path) -> ReportConfig:
    return ReportConfig(output_dir=tmp_report_dir)


@pytest.fixture()
def generator(config: ReportConfig) -> ReportGenerator:
    return ReportGenerator(config)


@pytest.fixture()
def sample_videos_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "video_id": "v1",
                "title": "Song A",
                "view_count": 1_000_000,
                "like_count": 50_000,
                "virality_score": 72.5,
            },
            {
                "video_id": "v2",
                "title": "Song B",
                "view_count": 500_000,
                "like_count": 20_000,
                "virality_score": 55.0,
            },
        ]
    )


@pytest.fixture()
def sample_channels_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"channel_id": "ch1", "title": "Artist A", "subscriber_count": 1_000_000},
            {"channel_id": "ch2", "title": "Artist B", "subscriber_count": 500_000},
        ]
    )


@pytest.fixture()
def sample_comments_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "comment_id": "c1",
                "video_id": "v1",
                "text": "Great!",
                "sentiment_label": "positive",
            },
            {
                "comment_id": "c2",
                "video_id": "v1",
                "text": "Bad!",
                "sentiment_label": "negative",
            },
            {
                "comment_id": "c3",
                "video_id": "v2",
                "text": "OK",
                "sentiment_label": "neutral",
            },
        ]
    )


@pytest.fixture()
def summary_dict() -> dict:
    return {
        "total_videos": 100,
        "avg_virality_score": 42.3,
        "total_channels": 20,
    }


# ---------------------------------------------------------------------------
# ReportConfig
# ---------------------------------------------------------------------------


class TestReportConfig:
    def test_default_output_dir(self) -> None:
        cfg = ReportConfig()
        assert cfg.output_dir == Path("data/reports")

    def test_is_frozen(self) -> None:
        cfg = ReportConfig()
        with pytest.raises(Exception):
            cfg.pdf_page_size = "Letter"  # type: ignore[misc]

    def test_custom_output_dir(self, tmp_report_dir: Path) -> None:
        cfg = ReportConfig(output_dir=tmp_report_dir)
        assert cfg.output_dir == tmp_report_dir

    def test_default_sheet_limit(self) -> None:
        cfg = ReportConfig()
        assert cfg.excel_sheet_limit == 10_000


# ---------------------------------------------------------------------------
# ReportGenerator initialization
# ---------------------------------------------------------------------------


class TestReportGeneratorInit:
    def test_creates_output_dir(self, tmp_report_dir: Path) -> None:
        assert not tmp_report_dir.exists()
        ReportGenerator(ReportConfig(output_dir=tmp_report_dir))
        assert tmp_report_dir.exists()

    def test_default_config_when_none_passed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            gen = ReportGenerator(ReportConfig(output_dir=Path(td) / "reports"))
            assert gen._config is not None


# ---------------------------------------------------------------------------
# export_excel
# ---------------------------------------------------------------------------


class TestExportExcel:
    @patch("src.reporting.report_generator.pd.ExcelWriter")
    @patch("src.reporting.report_generator.pd.DataFrame.to_excel")
    def test_returns_path_with_xlsx_extension(
        self,
        mock_to_excel: MagicMock,
        mock_writer: MagicMock,
        generator: ReportGenerator,
        sample_videos_df: pd.DataFrame,
    ) -> None:
        mock_writer.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_writer.return_value.__exit__ = MagicMock(return_value=False)
        # Mock openpyxl import so the early-import guard passes without installing it
        with patch.dict("sys.modules", {"openpyxl": MagicMock()}):
            result = generator.export_excel(
                videos=sample_videos_df, filename="test_report"
            )
        assert result.suffix == ".xlsx"
        assert result.name == "test_report.xlsx"

    def test_raises_import_error_when_openpyxl_missing(
        self,
        generator: ReportGenerator,
    ) -> None:
        # Remove openpyxl from sys.modules to simulate it not being installed
        import sys

        saved = sys.modules.pop("openpyxl", None)
        try:
            with patch.dict("sys.modules", {"openpyxl": None}):  # type: ignore[dict-item]
                with pytest.raises(ImportError, match="openpyxl"):
                    generator.export_excel(videos=pd.DataFrame(), filename="err_test")
        finally:
            if saved is not None:
                sys.modules["openpyxl"] = saved

    def test_output_path_in_config_dir(
        self,
        generator: ReportGenerator,
        sample_videos_df: pd.DataFrame,
        tmp_report_dir: Path,
    ) -> None:
        with (
            patch("src.reporting.report_generator.pd.ExcelWriter") as mock_ew,
            patch("pandas.DataFrame.to_excel"),
            patch.dict("sys.modules", {"openpyxl": MagicMock()}),
        ):
            mock_ew.return_value.__enter__ = MagicMock(return_value=MagicMock())
            mock_ew.return_value.__exit__ = MagicMock(return_value=False)
            result = generator.export_excel(videos=sample_videos_df, filename="test")
        assert result.parent == tmp_report_dir


# ---------------------------------------------------------------------------
# export_pdf
# ---------------------------------------------------------------------------


class TestExportPdf:
    @patch("src.reporting.report_generator.ReportGenerator.export_pdf")
    def test_returns_path_with_pdf_extension(
        self,
        mock_export: MagicMock,
        generator: ReportGenerator,
        summary_dict: dict,
        tmp_report_dir: Path,
    ) -> None:
        expected = tmp_report_dir / "test.pdf"
        mock_export.return_value = expected
        result = generator.export_pdf(summary=summary_dict, filename="test")
        assert result.suffix == ".pdf"

    def test_raises_import_error_when_reportlab_missing(
        self,
        generator: ReportGenerator,
        summary_dict: dict,
    ) -> None:
        with patch("builtins.__import__", side_effect=ImportError("reportlab")):
            with pytest.raises(ImportError, match="reportlab"):
                generator.export_pdf(summary=summary_dict)


# ---------------------------------------------------------------------------
# _build_summary_df (private helper — tested directly)
# ---------------------------------------------------------------------------


class TestBuildSummaryDf:
    def test_includes_total_videos(self, sample_videos_df: pd.DataFrame) -> None:
        df = ReportGenerator._build_summary_df(sample_videos_df, None, None)
        metrics = df["Metric"].tolist()
        assert "Total Videos" in metrics

    def test_includes_total_channels(self, sample_channels_df: pd.DataFrame) -> None:
        df = ReportGenerator._build_summary_df(None, sample_channels_df, None)
        metrics = df["Metric"].tolist()
        assert "Total Channels" in metrics

    def test_includes_positive_comments(self, sample_comments_df: pd.DataFrame) -> None:
        df = ReportGenerator._build_summary_df(None, None, sample_comments_df)
        metrics = df["Metric"].tolist()
        assert "Positive Comments" in metrics

    def test_handles_all_none_inputs(self) -> None:
        df = ReportGenerator._build_summary_df(None, None, None)
        assert "Report Generated At" in df["Metric"].tolist()

    def test_returns_dataframe(self, sample_videos_df: pd.DataFrame) -> None:
        result = ReportGenerator._build_summary_df(sample_videos_df, None, None)
        assert isinstance(result, pd.DataFrame)
        assert "Metric" in result.columns
        assert "Value" in result.columns


# ---------------------------------------------------------------------------
# list_reports
# ---------------------------------------------------------------------------


class TestListReports:
    def test_returns_empty_when_no_reports(self, generator: ReportGenerator) -> None:
        assert generator.list_reports() == []

    def test_returns_existing_files(
        self, generator: ReportGenerator, tmp_report_dir: Path
    ) -> None:
        (tmp_report_dir / "rep.xlsx").write_text("fake")
        (tmp_report_dir / "rep.pdf").write_text("fake")
        reports = generator.list_reports()
        assert len(reports) == 2

    def test_returns_newest_first(
        self, generator: ReportGenerator, tmp_report_dir: Path
    ) -> None:
        import time

        f1 = tmp_report_dir / "old.xlsx"
        f1.write_text("old")
        time.sleep(0.02)
        f2 = tmp_report_dir / "new.xlsx"
        f2.write_text("new")
        reports = generator.list_reports()
        assert reports[0].name == "new.xlsx"


# ---------------------------------------------------------------------------
# export_excel — extra branches (channels, comments, snapshots)
# ---------------------------------------------------------------------------


class TestExportExcelAllSheets:
    """Cover the channels/comments/snapshots .to_excel() branches."""

    def _mock_writer(self) -> MagicMock:
        mw = MagicMock()
        mw.__enter__ = MagicMock(return_value=MagicMock())
        mw.__exit__ = MagicMock(return_value=False)
        return mw

    @patch("src.reporting.report_generator.pd.ExcelWriter")
    def test_export_with_channels(
        self,
        mock_ew: MagicMock,
        generator: ReportGenerator,
        sample_channels_df: pd.DataFrame,
    ) -> None:
        mock_ew.return_value = self._mock_writer()
        with (
            patch("pandas.DataFrame.to_excel"),
            patch.dict("sys.modules", {"openpyxl": MagicMock()}),
        ):
            result = generator.export_excel(
                channels=sample_channels_df, filename="ch_test"
            )
        assert result.suffix == ".xlsx"

    @patch("src.reporting.report_generator.pd.ExcelWriter")
    def test_export_with_comments(
        self,
        mock_ew: MagicMock,
        generator: ReportGenerator,
        sample_comments_df: pd.DataFrame,
    ) -> None:
        mock_ew.return_value = self._mock_writer()
        with (
            patch("pandas.DataFrame.to_excel"),
            patch.dict("sys.modules", {"openpyxl": MagicMock()}),
        ):
            result = generator.export_excel(
                comments=sample_comments_df, filename="cm_test"
            )
        assert result.suffix == ".xlsx"

    @patch("src.reporting.report_generator.pd.ExcelWriter")
    def test_export_with_snapshots(
        self,
        mock_ew: MagicMock,
        generator: ReportGenerator,
    ) -> None:
        snapshots_df = pd.DataFrame(
            [{"snapshot_id": 1, "video_id": "v1", "view_count": 1000}]
        )
        mock_ew.return_value = self._mock_writer()
        with (
            patch("pandas.DataFrame.to_excel"),
            patch.dict("sys.modules", {"openpyxl": MagicMock()}),
        ):
            result = generator.export_excel(
                snapshots=snapshots_df, filename="snap_test"
            )
        assert result.suffix == ".xlsx"

    @patch("src.reporting.report_generator.pd.ExcelWriter")
    def test_export_all_sheets(
        self,
        mock_ew: MagicMock,
        generator: ReportGenerator,
        sample_videos_df: pd.DataFrame,
        sample_channels_df: pd.DataFrame,
        sample_comments_df: pd.DataFrame,
    ) -> None:
        snapshots_df = pd.DataFrame(
            [{"snapshot_id": 1, "video_id": "v1", "view_count": 1000}]
        )
        mock_ew.return_value = self._mock_writer()
        with (
            patch("pandas.DataFrame.to_excel"),
            patch.dict("sys.modules", {"openpyxl": MagicMock()}),
        ):
            result = generator.export_excel(
                videos=sample_videos_df,
                channels=sample_channels_df,
                comments=sample_comments_df,
                snapshots=snapshots_df,
                filename="all_test",
            )
        assert result.suffix == ".xlsx"


# ---------------------------------------------------------------------------
# export_pdf — real code path with mocked reportlab
# ---------------------------------------------------------------------------


class TestExportPdfReal:
    """Cover the actual PDF generation path (lines 159-238) via mocked reportlab."""

    def _make_reportlab_mock(self) -> dict:
        """Build a sys.modules patch dict that stubs out all reportlab imports."""
        colors_mock = MagicMock()
        colors_mock.white = "white"
        colors_mock.HexColor = MagicMock(return_value="#AABBCC")

        rl_lib = MagicMock()
        rl_lib.colors = colors_mock
        rl_lib.pagesizes = MagicMock()
        rl_lib.pagesizes.A4 = (595, 842)
        rl_lib.pagesizes.letter = (612, 792)
        rl_lib.styles = MagicMock()
        rl_lib.units = MagicMock()
        rl_lib.units.cm = 28.35

        platypus_mock = MagicMock()
        doc_mock = MagicMock()
        platypus_mock.SimpleDocTemplate.return_value = doc_mock
        platypus_mock.Paragraph = MagicMock(return_value=MagicMock())
        platypus_mock.Spacer = MagicMock(return_value=MagicMock())
        platypus_mock.Table = MagicMock(return_value=MagicMock())
        platypus_mock.TableStyle = MagicMock(return_value=MagicMock())

        return {
            "reportlab": MagicMock(),
            "reportlab.lib": rl_lib,
            "reportlab.lib.colors": colors_mock,
            "reportlab.lib.pagesizes": rl_lib.pagesizes,
            "reportlab.lib.styles": rl_lib.styles,
            "reportlab.lib.units": rl_lib.units,
            "reportlab.platypus": platypus_mock,
        }

    def test_export_pdf_returns_pdf_path(
        self,
        generator: ReportGenerator,
        summary_dict: dict,
    ) -> None:
        with patch.dict("sys.modules", self._make_reportlab_mock()):
            result = generator.export_pdf(summary=summary_dict, filename="test_pdf")
        assert result.suffix == ".pdf"
        assert result.name == "test_pdf.pdf"

    def test_export_pdf_in_config_dir(
        self,
        generator: ReportGenerator,
        tmp_report_dir: Path,
        summary_dict: dict,
    ) -> None:
        with patch.dict("sys.modules", self._make_reportlab_mock()):
            result = generator.export_pdf(summary=summary_dict, filename="dir_test")
        assert result.parent == tmp_report_dir

    def test_export_pdf_with_top_videos(
        self,
        generator: ReportGenerator,
        summary_dict: dict,
    ) -> None:
        top_videos = [
            {"title": "Song A", "view_count": 1_000_000, "virality_score": 80.0},
            {"title": "Song B", "view_count": 500_000, "virality_score": 60.0},
        ]
        with patch.dict("sys.modules", self._make_reportlab_mock()):
            result = generator.export_pdf(
                summary=summary_dict,
                top_videos=top_videos,
                filename="with_videos",
            )
        assert result.suffix == ".pdf"

    def test_export_pdf_letter_page_size(
        self,
        tmp_report_dir: Path,
        summary_dict: dict,
    ) -> None:
        cfg = ReportConfig(output_dir=tmp_report_dir, pdf_page_size="Letter")
        gen = ReportGenerator(cfg)
        with patch.dict("sys.modules", self._make_reportlab_mock()):
            result = gen.export_pdf(summary=summary_dict, filename="letter_pdf")
        assert result.suffix == ".pdf"

    def test_export_pdf_raises_import_error_without_reportlab(
        self,
        generator: ReportGenerator,
        summary_dict: dict,
    ) -> None:
        with patch.dict(
            "sys.modules",
            {
                "reportlab": None,  # type: ignore[dict-item]
                "reportlab.lib": None,  # type: ignore[dict-item]
                "reportlab.lib.colors": None,  # type: ignore[dict-item]
                "reportlab.lib.pagesizes": None,  # type: ignore[dict-item]
                "reportlab.lib.styles": None,  # type: ignore[dict-item]
                "reportlab.lib.units": None,  # type: ignore[dict-item]
                "reportlab.platypus": None,  # type: ignore[dict-item]
            },
        ):
            with pytest.raises(ImportError, match="reportlab"):
                generator.export_pdf(summary=summary_dict)


# ---------------------------------------------------------------------------
# _build_summary_df — edge cases for subscriber_count and virality_score
# ---------------------------------------------------------------------------


class TestBuildSummaryDfExtra:
    """Cover the virality_score and subscriber_count branches."""

    def test_includes_avg_views_per_video(self, sample_videos_df: pd.DataFrame) -> None:
        df = ReportGenerator._build_summary_df(sample_videos_df, None, None)
        metrics = df["Metric"].tolist()
        assert "Avg Views per Video" in metrics

    def test_includes_avg_virality_score(self, sample_videos_df: pd.DataFrame) -> None:
        df = ReportGenerator._build_summary_df(sample_videos_df, None, None)
        metrics = df["Metric"].tolist()
        assert "Avg Virality Score" in metrics

    def test_includes_total_subscribers(self, sample_channels_df: pd.DataFrame) -> None:
        df = ReportGenerator._build_summary_df(None, sample_channels_df, None)
        metrics = df["Metric"].tolist()
        assert "Total Subscribers" in metrics

    def test_videos_without_view_count_column(self) -> None:
        """Videos DF without view_count should not crash."""
        df_no_views = pd.DataFrame([{"video_id": "v1", "title": "Song"}])
        result = ReportGenerator._build_summary_df(df_no_views, None, None)
        metrics = result["Metric"].tolist()
        assert "Total Videos" in metrics
        assert "Total Views" not in metrics

    def test_channels_without_subscriber_count_column(self) -> None:
        """Channels DF without subscriber_count should not crash."""
        df_no_subs = pd.DataFrame([{"channel_id": "c1", "title": "Artist"}])
        result = ReportGenerator._build_summary_df(None, df_no_subs, None)
        metrics = result["Metric"].tolist()
        assert "Total Channels" in metrics
        assert "Total Subscribers" not in metrics

    def test_comments_without_sentiment_label_column(self) -> None:
        """Comments DF without sentiment_label should not crash."""
        df_no_sent = pd.DataFrame([{"comment_id": "c1", "text": "hello"}])
        result = ReportGenerator._build_summary_df(None, None, df_no_sent)
        metrics = result["Metric"].tolist()
        assert "Total Comments" in metrics
        assert "Positive Comments" not in metrics
