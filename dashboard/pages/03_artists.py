"""Page 03 — Artists / Channels.

Answers: "Nghệ sĩ nào phát triển nhanh nhất? So sánh performance?"

Features:
- Top channel ranking (subscribers / views / video count)
- Per-artist engagement rate comparison
- Artist comparison tool (side-by-side metrics)
- Channel search
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import artist_ranking_bar
from dashboard.components.data_loader import db_exists, load_channels, load_videos
from dashboard.components.filters import metric_selector

# ─── Page config ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Artists · Music Analytics", page_icon="🏆", layout="wide"
)
st.markdown(
    """
<style>
.stApp { background: #0a0a1a; color: #e0e0e0; }
h1, h2, h3 { color: #AB63FA !important; }
[data-testid="stMetric"] {
    background: linear-gradient(135deg,#1a0a2a,#2a1040);
    border: 1px solid #5a3a7a; border-radius: 12px; padding: 16px;
}
[data-testid="stMetricValue"] { color: #AB63FA !important; font-size: 1.8rem !important; }
</style>
""",
    unsafe_allow_html=True,
)

st.title("🏆 Artist Rankings")
st.caption("Nghệ sĩ nào phát triển nhanh nhất? Engagement rate ra sao?")
st.divider()

if not db_exists():
    st.warning("⚠️ Database not found. Run `make crawl` first.")
    st.stop()

# ─── Sidebar filters ─────────────────────────────────────────────────────────
sort_metric = metric_selector(
    key="artist_metric",
    label="📊 Rank By",
    options=["subscriber_count", "total_view_count", "video_count"],
)
top_n = st.sidebar.slider("🔢 Top N", 5, 30, 15, key="artist_top_n")

# ─── Load data ────────────────────────────────────────────────────────────────
df_channels = load_channels()
df_videos = load_videos()

if df_channels.empty:
    st.info("No channel data. Run `make crawl` to collect channels.")
    st.stop()

# ─── KPIs ────────────────────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric("🎤 Total Artists", f"{len(df_channels):,}")
if "subscriber_count" in df_channels.columns:
    c2.metric("👥 Total Subscribers", f"{df_channels['subscriber_count'].sum():,}")
if "total_view_count" in df_channels.columns:
    c3.metric("👁️ Combined Views", f"{df_channels['total_view_count'].sum():,}")
if "video_count" in df_channels.columns:
    c4.metric("🎬 Total Videos", f"{df_channels['video_count'].sum():,}")

st.divider()

# ─── Tabs ────────────────────────────────────────────────────────────────────
tab1, tab2, tab3 = st.tabs(["📊 Rankings", "🆚 Compare Artists", "📋 Full Table"])

with tab1:
    st.plotly_chart(
        artist_ranking_bar(df_channels, metric=sort_metric, top_n=top_n),
        use_container_width=True,
    )

    # Bubble chart: subscribers vs total_view_count
    if all(
        c in df_channels.columns
        for c in ["subscriber_count", "total_view_count", "video_count"]
    ):
        st.subheader("📈 Subscribers vs. Total Views")
        fig = px.scatter(
            df_channels.head(50),
            x="subscriber_count",
            y="total_view_count",
            size="video_count",
            hover_name="title",
            color="subscriber_count",
            color_continuous_scale="Purples",
            title="Artist Overview — Bubble = Video Count",
            labels={
                "subscriber_count": "Subscribers",
                "total_view_count": "Total Views",
            },
            log_x=True,
            log_y=True,
        )
        fig.update_layout(height=420, coloraxis_showscale=False)
        st.plotly_chart(fig, use_container_width=True)

with tab2:
    st.subheader("🆚 Compare Two Artists")
    if "title" in df_channels.columns:
        options = df_channels["title"].tolist()
        col_a, col_b = st.columns(2)
        with col_a:
            artist_a = st.selectbox("Artist A", options, index=0, key="cmp_a")
        with col_b:
            default_b = min(1, len(options) - 1)
            artist_b = st.selectbox("Artist B", options, index=default_b, key="cmp_b")

        row_a = df_channels[df_channels["title"] == artist_a].iloc[0]
        row_b = df_channels[df_channels["title"] == artist_b].iloc[0]

        metrics = ["subscriber_count", "total_view_count", "video_count"]
        available = [m for m in metrics if m in df_channels.columns]
        labels = [m.replace("_", " ").title() for m in available]

        fig = go.Figure()
        fig.add_trace(
            go.Bar(
                name=artist_a,
                x=labels,
                y=[row_a.get(m, 0) for m in available],
                marker_color="#AB63FA",
                opacity=0.85,
            )
        )
        fig.add_trace(
            go.Bar(
                name=artist_b,
                x=labels,
                y=[row_b.get(m, 0) for m in available],
                marker_color="#00CC96",
                opacity=0.85,
            )
        )
        fig.update_layout(
            barmode="group",
            title=f"Side-by-Side: {artist_a} vs {artist_b}",
            height=400,
            legend=dict(bgcolor="rgba(0,0,0,0)"),
        )
        st.plotly_chart(fig, use_container_width=True)

        # Per-video engagement from videos table
        if not df_videos.empty and "channel_id" in df_videos.columns:
            st.subheader("🎬 Video Performance Comparison")
            id_a = row_a.get("channel_id")
            id_b = row_b.get("channel_id")
            vids_a = df_videos[df_videos["channel_id"] == id_a].copy()
            vids_b = df_videos[df_videos["channel_id"] == id_b].copy()

            col_va, col_vb = st.columns(2)
            with col_va:
                st.markdown(f"**{artist_a}** — {len(vids_a)} videos")
                if not vids_a.empty:
                    st.dataframe(
                        vids_a[["title", "view_count", "like_count"]].nlargest(
                            5, "view_count"
                        ),
                        use_container_width=True,
                        hide_index=True,
                    )
            with col_vb:
                st.markdown(f"**{artist_b}** — {len(vids_b)} videos")
                if not vids_b.empty:
                    st.dataframe(
                        vids_b[["title", "view_count", "like_count"]].nlargest(
                            5, "view_count"
                        ),
                        use_container_width=True,
                        hide_index=True,
                    )

with tab3:
    st.subheader("📋 All Channels")
    display_cols = [
        "title",
        "subscriber_count",
        "total_view_count",
        "video_count",
        "country",
    ]
    available = [c for c in display_cols if c in df_channels.columns]
    search = st.text_input("🔍 Search channel name", key="ch_search")
    df_display = df_channels.copy()
    if search:
        df_display = df_display[
            df_display["title"].str.contains(search, case=False, na=False)
        ]
    st.dataframe(
        df_display[available].reset_index(drop=True),
        use_container_width=True,
        hide_index=True,
    )
