"""Page 05 — Reports & Data Export.

Answers: "Cần export data gì? Cho ai?"

Features:
- Excel export (multi-sheet workbook)
- PDF summary report
- Filter by date range / artists
- Download buttons for generated files
- List of previously generated reports
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import pandas as pd
import streamlit as st
from datetime import datetime, timezone

from dashboard.components.data_loader import (
    db_exists, load_channels, load_comments,
    load_snapshots, load_videos,
)
from dashboard.components.filters import (
    apply_channel_filter, apply_date_filter,
    channel_multiselect, date_range_filter,
)
from src.analysis.trend_analyzer import TrendAnalyzer
from src.analysis.virality import ViralityScorer
from src.reporting.report_generator import ReportConfig, ReportGenerator

# ─── Page config ─────────────────────────────────────────────────────────────
st.set_page_config(page_title="Reports · Music Analytics", page_icon="📄", layout="wide")
st.markdown("""
<style>
.stApp { background: #0a0a1a; color: #e0e0e0; }
h1, h2, h3 { color: #FFA15A !important; }
[data-testid="stMetric"] {
    background: linear-gradient(135deg,#1a120a,#2a1e10);
    border: 1px solid #6a4a20; border-radius: 12px; padding: 16px;
}
[data-testid="stMetricValue"] { color: #FFA15A !important; font-size: 1.8rem !important; }
.stDownloadButton > button {
    background: linear-gradient(135deg, #FFA15A, #FF6B35);
    color: white; border: none; border-radius: 8px;
    padding: 0.5rem 1.5rem; font-weight: 600; width: 100%;
}
</style>
""", unsafe_allow_html=True)

st.title("📄 Reports & Export")
st.caption("Export dữ liệu phân tích ra Excel hoặc PDF để chia sẻ.")
st.divider()

if not db_exists():
    st.warning("⚠️ Database not found. Run `make crawl` first.")
    st.stop()

# ─── Sidebar filters ─────────────────────────────────────────────────────────
start_date, end_date = date_range_filter(key="report_dates", default_days=30)

# ─── Load data ────────────────────────────────────────────────────────────────
with st.spinner("Loading data…"):
    df_videos   = load_videos()
    df_channels = load_channels()
    df_comments = load_comments()
    df_snaps    = load_snapshots()

selected_channels = channel_multiselect(df_channels, key="report_channels")

# Apply filters
df_vf = apply_date_filter(df_videos,   "published_at", start_date, end_date)
df_vf = apply_channel_filter(df_vf, selected_channels)
df_cf = apply_date_filter(df_comments, "published_at", start_date, end_date)

# ─── KPIs ────────────────────────────────────────────────────────────────────
c1, c2, c3 = st.columns(3)
c1.metric("📹 Videos in range",   f"{len(df_vf):,}")
c2.metric("💬 Comments in range", f"{len(df_cf):,}")
c3.metric("📺 Channels selected", f"{len(selected_channels) or len(df_channels):,}")
st.divider()

# ─── Compute virality for summary ────────────────────────────────────────────
if not df_vf.empty:
    scorer = ViralityScorer()
    now    = datetime.now(tz=timezone.utc)

    def _days_old(ts) -> int:
        if pd.isna(ts):
            return 365
        ts = ts if ts.tzinfo else ts.tz_localize("UTC")
        return max(0, (now - ts).days)

    df_vf = df_vf.copy()
    df_vf["days_old"] = df_vf["published_at"].apply(_days_old)
    df_vf["virality_score"] = df_vf.apply(
        lambda r: scorer.score(
            int(r.get("view_count") or 0),
            int(r.get("like_count") or 0),
            int(r.get("comment_count") or 0),
            days_old=int(r["days_old"]),
        ), axis=1,
    )

# ─── Generator setup ─────────────────────────────────────────────────────────
_OUTPUT_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "reports"
gen_config  = ReportConfig(output_dir=_OUTPUT_DIR)
generator   = ReportGenerator(gen_config)

# ─── Export tabs ─────────────────────────────────────────────────────────────
tab_xl, tab_pdf, tab_hist = st.tabs(["📊 Excel Export", "📋 PDF Report", "🗂️ Report History"])

with tab_xl:
    st.subheader("📊 Export to Excel")
    st.markdown("""
    Generates a multi-sheet `.xlsx` workbook:
    - **Summary** — Key statistics overview
    - **Videos** — Full video table with virality scores
    - **Channels** — Channel metadata
    - **Comments** — Comment data with sentiment labels
    """)

    col_opt1, col_opt2 = st.columns(2)
    with col_opt1:
        include_comments = st.checkbox("Include Comments sheet", value=True)
        include_channels = st.checkbox("Include Channels sheet", value=True)
    with col_opt2:
        include_snaps    = st.checkbox("Include Snapshots sheet", value=False)
        xl_filename      = st.text_input("Filename (no extension)", value="analytics_export")

    if st.button("⬇️ Generate Excel Report", key="gen_excel"):
        if df_vf.empty:
            st.warning("No data in selected range.")
        else:
            try:
                with st.spinner("Generating Excel file…"):
                    path = generator.export_excel(
                        videos    = df_vf,
                        channels  = df_channels if include_channels else None,
                        comments  = df_cf       if include_comments else None,
                        snapshots = df_snaps    if include_snaps    else None,
                        filename  = xl_filename or None,
                    )
                with open(path, "rb") as f:
                    st.download_button(
                        label    = f"⬇️ Download {path.name}",
                        data     = f.read(),
                        file_name= path.name,
                        mime     = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key      = "dl_excel",
                    )
                st.success(f"✅ Excel report saved: `{path.name}`")
            except ImportError as e:
                st.error(f"❌ {e}")
            except Exception as e:
                st.error(f"❌ Export failed: {e}")

with tab_pdf:
    st.subheader("📋 Export Summary PDF")
    st.markdown("Generates a formatted PDF report with summary stats and top trending videos.")

    pdf_filename = st.text_input("Filename (no extension)", value="analytics_report", key="pdf_fname")
    include_top  = st.checkbox("Include top trending videos", value=True)

    if st.button("⬇️ Generate PDF Report", key="gen_pdf"):
        try:
            # Build summary dict
            summary = {
                "Report Period":    f"{start_date} → {end_date}",
                "Total Videos":     len(df_vf),
                "Total Channels":   len(df_channels),
                "Total Comments":   len(df_cf),
                "Avg Virality Score": f"{df_vf['virality_score'].mean():.2f}" if not df_vf.empty and "virality_score" in df_vf.columns else "N/A",
                "Total Views":      f"{int(df_vf['view_count'].sum()):,}" if not df_vf.empty else "N/A",
            }
            top_videos = None
            if include_top and not df_vf.empty:
                top_videos = df_vf.nlargest(10, "virality_score").to_dict("records")

            with st.spinner("Generating PDF…"):
                path = generator.export_pdf(
                    summary    = summary,
                    top_videos = top_videos,
                    filename   = pdf_filename or None,
                )
            with open(path, "rb") as f:
                st.download_button(
                    label     = f"⬇️ Download {path.name}",
                    data      = f.read(),
                    file_name = path.name,
                    mime      = "application/pdf",
                    key       = "dl_pdf",
                )
            st.success(f"✅ PDF report saved: `{path.name}`")
        except ImportError as e:
            st.error(f"❌ {e}")
        except Exception as e:
            st.error(f"❌ Export failed: {e}")

with tab_hist:
    st.subheader("🗂️ Previously Generated Reports")
    reports = generator.list_reports()
    if not reports:
        st.info("No reports generated yet.")
    else:
        for rpt in reports:
            stat = rpt.stat()
            size_kb = stat.st_size / 1024
            mtime   = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            col_name, col_size, col_dl = st.columns([3, 1, 1])
            with col_name:
                icon = "📊" if rpt.suffix == ".xlsx" else "📋"
                st.markdown(f"{icon} **{rpt.name}**  \n🕐 {mtime}")
            with col_size:
                st.markdown(f"`{size_kb:.1f} KB`")
            with col_dl:
                with open(rpt, "rb") as f:
                    mime = (
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        if rpt.suffix == ".xlsx"
                        else "application/pdf"
                    )
                    st.download_button(
                        "⬇️",
                        data=f.read(),
                        file_name=rpt.name,
                        mime=mime,
                        key=f"dl_{rpt.name}",
                    )
            st.divider()
