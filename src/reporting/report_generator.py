"""Report generator — exports dashboard data to Excel and PDF.

Supports:
- Excel (.xlsx): Full data export with multiple sheets
- PDF (.pdf):    Summary report using reportlab

Usage:
    from src.reporting.report_generator import ReportGenerator, ReportConfig

    config = ReportConfig(output_dir=Path("data/reports"))
    gen    = ReportGenerator(config)

    excel_path = gen.export_excel(videos=df_videos, channels=df_channels)
    pdf_path   = gen.export_pdf(summary=summary_dict)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

_DEFAULT_OUTPUT_DIR = Path("data/reports")
_REPORT_TITLE = "YouTube Music Analytics Report"


@dataclass(frozen=True)
class ReportConfig:
    """Immutable configuration for the ReportGenerator.

    Attributes:
        output_dir: Directory where generated reports are saved.
        excel_sheet_limit: Max rows per sheet (for large datasets).
        pdf_page_size: 'A4' or 'Letter'.
        include_charts: Whether to embed charts in the Excel file.
    """

    output_dir: Path = _DEFAULT_OUTPUT_DIR
    excel_sheet_limit: int = 10_000
    pdf_page_size: str = "A4"
    include_charts: bool = False


class ReportGenerator:
    """Generates Excel and PDF reports from analytics data.

    Args:
        config: Immutable ReportConfig with output settings.
    """

    def __init__(self, config: ReportConfig | None = None) -> None:
        self._config = config or ReportConfig()
        self._config.output_dir.mkdir(parents=True, exist_ok=True)

    # ─── Public API ────────────────────────────────────────────────────────────

    def export_excel(
        self,
        videos: pd.DataFrame | None = None,
        channels: pd.DataFrame | None = None,
        comments: pd.DataFrame | None = None,
        snapshots: pd.DataFrame | None = None,
        filename: str | None = None,
    ) -> Path:
        """Export analytics data to a multi-sheet Excel workbook.

        Args:
            videos:    DataFrame of video records.
            channels:  DataFrame of channel records.
            comments:  DataFrame of comment records.
            snapshots: DataFrame of video snapshot records.
            filename:  Override output filename (without extension).

        Returns:
            Path to the generated .xlsx file.

        Raises:
            ImportError: If openpyxl is not installed.
        """
        try:
            import openpyxl  # noqa: F401 — trigger ImportError early
        except ImportError as exc:
            raise ImportError(
                "openpyxl is required for Excel export. Run: pip install openpyxl"
            ) from exc

        fname = filename or self._timestamped_name("analytics_report")
        output_path = self._config.output_dir / f"{fname}.xlsx"

        limit = self._config.excel_sheet_limit
        with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
            # Summary sheet
            summary_df = self._build_summary_df(videos, channels, comments)
            summary_df.to_excel(writer, sheet_name="Summary", index=False)

            # Data sheets
            if videos is not None and not videos.empty:
                videos.head(limit).to_excel(writer, sheet_name="Videos", index=False)
            if channels is not None and not channels.empty:
                channels.head(limit).to_excel(
                    writer, sheet_name="Channels", index=False
                )
            if comments is not None and not comments.empty:
                comments.head(limit).to_excel(
                    writer, sheet_name="Comments", index=False
                )
            if snapshots is not None and not snapshots.empty:
                snapshots.head(limit).to_excel(
                    writer, sheet_name="Snapshots", index=False
                )

        logger.info("Excel report saved: %s", output_path)
        return output_path

    def export_pdf(
        self,
        summary: dict[str, Any],
        top_videos: list[dict[str, Any]] | None = None,
        filename: str | None = None,
    ) -> Path:
        """Export a summary PDF report.

        Args:
            summary:    Dict of summary stats (total_videos, avg_virality, etc.).
            top_videos: Optional list of top trending videos to include.
            filename:   Override output filename (without extension).

        Returns:
            Path to the generated .pdf file.

        Raises:
            ImportError: If reportlab is not installed.
        """
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, letter
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib.units import cm
            from reportlab.platypus import (
                Paragraph,
                SimpleDocTemplate,
                Spacer,
                Table,
                TableStyle,
            )
        except ImportError as exc:
            raise ImportError(
                "reportlab is required for PDF export. Run: pip install reportlab"
            ) from exc

        fname = filename or self._timestamped_name("analytics_report")
        output_path = self._config.output_dir / f"{fname}.pdf"

        page_size = A4 if self._config.pdf_page_size == "A4" else letter
        doc = SimpleDocTemplate(str(output_path), pagesize=page_size)
        styles = getSampleStyleSheet()
        story = []

        # Title
        story.append(Paragraph(_REPORT_TITLE, styles["Title"]))
        story.append(Spacer(1, 0.5 * cm))

        # Generated timestamp
        ts = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M UTC")
        story.append(Paragraph(f"Generated: {ts}", styles["Normal"]))
        story.append(Spacer(1, 0.8 * cm))

        # Summary table
        story.append(Paragraph("Summary Statistics", styles["Heading2"]))
        story.append(Spacer(1, 0.3 * cm))
        summary_data = [["Metric", "Value"]] + [
            [str(k).replace("_", " ").title(), str(v)] for k, v in summary.items()
        ]
        tbl = Table(summary_data, colWidths=[8 * cm, 6 * cm])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4A90D9")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),  # noqa: E501
                        [colors.white, colors.HexColor("#F0F4FF")],
                    ),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(tbl)

        # Top videos table
        if top_videos:
            story.append(Spacer(1, 1 * cm))
            story.append(Paragraph("Top Trending Videos", styles["Heading2"]))
            story.append(Spacer(1, 0.3 * cm))
            header = ["#", "Title", "Views", "Virality"]
            rows = [header] + [
                [
                    str(i + 1),
                    v.get("title", "")[:50],
                    f"{v.get('view_count', 0):,}",
                    f"{v.get('virality_score', 0):.1f}",
                ]
                for i, v in enumerate(top_videos[:10])
            ]
            vid_tbl = Table(rows, colWidths=[1 * cm, 10 * cm, 3.5 * cm, 2.5 * cm])
            vid_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#FF6B35")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),  # noqa: E501
                            [colors.white, colors.HexColor("#FFF5F0")],
                        ),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("TOPPADDING", (0, 0), (-1, -1), 3),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )
            story.append(vid_tbl)

        doc.build(story)
        logger.info("PDF report saved: %s", output_path)
        return output_path

    def list_reports(self) -> list[Path]:
        """Return all report files in the output directory, newest first."""
        reports = list(self._config.output_dir.glob("*.xlsx")) + list(
            self._config.output_dir.glob("*.pdf")
        )
        return sorted(reports, key=lambda p: p.stat().st_mtime, reverse=True)

    # ─── Private helpers ───────────────────────────────────────────────────────

    def _timestamped_name(self, prefix: str) -> str:
        ts = datetime.now(tz=UTC).strftime("%Y%m%d_%H%M%S")
        return f"{prefix}_{ts}"

    @staticmethod
    def _build_summary_df(
        videos: pd.DataFrame | None,
        channels: pd.DataFrame | None,
        comments: pd.DataFrame | None,
    ) -> pd.DataFrame:
        """Build a summary DataFrame for the Excel Summary sheet."""
        rows: list[dict[str, Any]] = []
        ts = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M UTC")

        rows.append({"Metric": "Report Generated At", "Value": ts})

        if videos is not None:
            rows.append({"Metric": "Total Videos", "Value": len(videos)})
            if "view_count" in videos.columns:
                rows.append(
                    {
                        "Metric": "Total Views",
                        "Value": f"{videos['view_count'].sum():,}",
                    }
                )
                rows.append(
                    {
                        "Metric": "Avg Views per Video",
                        "Value": f"{videos['view_count'].mean():,.0f}",
                    }
                )
            if "virality_score" in videos.columns:
                rows.append(
                    {
                        "Metric": "Avg Virality Score",
                        "Value": f"{videos['virality_score'].mean():.2f}",
                    }
                )

        if channels is not None:
            rows.append({"Metric": "Total Channels", "Value": len(channels)})
            if "subscriber_count" in channels.columns:
                rows.append(
                    {
                        "Metric": "Total Subscribers",
                        "Value": f"{channels['subscriber_count'].sum():,}",
                    }
                )

        if comments is not None:
            rows.append({"Metric": "Total Comments", "Value": len(comments)})
            if "sentiment_label" in comments.columns:
                pos = (comments["sentiment_label"] == "positive").sum()
                pct = pos / len(comments) * 100
                rows.append(
                    {"Metric": "Positive Comments", "Value": f"{pos} ({pct:.1f})"}
                )

        return pd.DataFrame(rows)
