"""Page 01 — System Overview.

Answers: "Hệ thống khỏe không? Có bao nhiêu data?"

KPIs:
- Total videos / channels / comments crawled
- API quota usage today
- Data freshness (last crawl time)
- Distribution of view counts
- Recent crawl job history
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from datetime import UTC, datetime

import pandas as pd
import streamlit as st

from dashboard.components.charts import (
    correlation_heatmap,
    view_count_histogram,
)
from dashboard.components.data_loader import (
    db_exists,
    load_channels,
    load_comments,
    load_crawl_jobs,
    load_snapshots,
    load_videos,
)

# ─── Page config ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Overview · Music Analytics", page_icon="📊", layout="wide"
)

st.markdown(
    """
<style>
.stApp { background: #0a0a1a; color: #e0e0e0; }
h1, h2, h3 { color: #7EB6FF !important; }
[data-testid="stMetric"] {
    background: linear-gradient(135deg,#1e1e3a,#2a2a50);
    border: 1px solid #3a3a6a; border-radius: 12px; padding: 16px;
}
[data-testid="stMetricValue"] { color: #7EB6FF !important; font-size: 1.8rem !important; }
</style>
""",
    unsafe_allow_html=True,
)

st.title("📊 System Overview")
st.caption("Hệ thống khỏe không? Có bao nhiêu data được thu thập?")
st.divider()

# ─── Guard: no DB yet ────────────────────────────────────────────────────────
if not db_exists():
    st.warning(
        "⚠️ Database not found. Run `make crawl` to start collecting data.", icon="⚠️"
    )
    st.code("make crawl", language="bash")
    st.stop()

# ─── Load data ────────────────────────────────────────────────────────────────
with st.spinner("Loading data…"):
    df_videos = load_videos()
    df_channels = load_channels()
    df_comments = load_comments()
    df_snaps = load_snapshots()
    df_jobs = load_crawl_jobs()

# ─── KPI Row ─────────────────────────────────────────────────────────────────
api_units_today = 0
if not df_jobs.empty and "api_units_used" in df_jobs.columns:
    today = datetime.now(tz=UTC).date()
    today_jobs = df_jobs[
        pd.to_datetime(df_jobs["started_at"], utc=True).dt.date == today
    ]
    api_units_today = int(today_jobs["api_units_used"].sum())

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("📹 Videos", f"{len(df_videos):,}")
c2.metric("📺 Channels", f"{len(df_channels):,}")
c3.metric("💬 Comments", f"{len(df_comments):,}")
c4.metric("📸 Snapshots", f"{len(df_snaps):,}")
c5.metric(
    "⚡ API Units Today",
    f"{api_units_today:,} / 10,000",
    delta=f"{10_000 - api_units_today:,} remaining",
    delta_color="inverse" if api_units_today > 8000 else "normal",
)

st.divider()

# ─── Data freshness ───────────────────────────────────────────────────────────
col_fresh, col_jobs = st.columns([1, 2])

with col_fresh:
    st.subheader("🕐 Data Freshness")
    if not df_videos.empty and "crawled_at" in df_videos.columns:
        last_crawl = pd.to_datetime(df_videos["crawled_at"]).max()
        if pd.notna(last_crawl):
            age_hours = (
                datetime.now(tz=UTC) - last_crawl.tz_localize("UTC")
                if last_crawl.tzinfo is None
                else datetime.now(tz=UTC) - last_crawl
            ).total_seconds() / 3600
            freshness = (
                "🟢 Fresh"
                if age_hours < 6
                else "🟡 Stale" if age_hours < 24 else "🔴 Outdated"
            )
            st.metric("Last Crawl", last_crawl.strftime("%Y-%m-%d %H:%M UTC"))
            st.markdown(f"**Status**: {freshness} ({age_hours:.1f}h ago)")
        else:
            st.info("No crawl timestamp available.")
    else:
        st.info("No data yet.")

    # Total views across all videos
    if not df_videos.empty and "view_count" in df_videos.columns:
        total_views = int(df_videos["view_count"].sum())
        st.metric("🎯 Total Views Tracked", f"{total_views:,}")

with col_jobs:
    st.subheader("🔧 Recent Crawl Jobs")
    if df_jobs.empty:
        st.info("No crawl jobs found.")
    else:
        display_cols = [
            "job_type",
            "status",
            "items_found",
            "items_new",
            "api_units_used",
            "started_at",
        ]
        available = [c for c in display_cols if c in df_jobs.columns]
        st.dataframe(
            df_jobs[available].head(10),
            use_container_width=True,
            hide_index=True,
        )

st.divider()

# ─── Charts ───────────────────────────────────────────────────────────────────
col_dist, col_corr = st.columns(2)

with col_dist:
    if not df_videos.empty:
        st.plotly_chart(view_count_histogram(df_videos), use_container_width=True)
    else:
        st.info("No video data to display.")

with col_corr:
    if not df_videos.empty and len(df_videos) > 1:
        st.plotly_chart(correlation_heatmap(df_videos), use_container_width=True)
    else:
        st.info("Need more data for correlation analysis.")

# ─── Crawl job status breakdown ───────────────────────────────────────────────
if not df_jobs.empty and "status" in df_jobs.columns:
    st.subheader("📈 Crawl Job Status Breakdown")
    status_counts = df_jobs["status"].value_counts().reset_index()
    status_counts.columns = ["Status", "Count"]
    col_pie, col_tbl = st.columns([1, 2])
    with col_pie:
        import plotly.express as px

        fig = px.pie(
            status_counts,
            values="Count",
            names="Status",
            color="Status",
            color_discrete_map={
                "completed": "#00CC96",
                "failed": "#EF553B",
                "running": "#636EFA",
                "pending": "#FFA15A",
            },
            hole=0.4,
        )
        fig.update_layout(height=280, margin=dict(t=20, b=0, l=0, r=0))
        st.plotly_chart(fig, use_container_width=True)
    with col_tbl:
        st.dataframe(status_counts, use_container_width=True, hide_index=True)
