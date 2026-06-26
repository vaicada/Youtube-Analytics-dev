"""Page 02 — Trending Videos.

Answers: "Bài nào đang viral? Trend thay đổi thế nào?"

Features:
- Virality score leaderboard (top 20)
- Virality vs. views scatter
- View growth timeline (snapshot-based)
- Filters: date range, top-N slider
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from datetime import UTC, datetime

import pandas as pd
import streamlit as st

from dashboard.components.charts import (
    top_trending_bar,
    view_growth_timeline,
    virality_scatter,
)
from dashboard.components.data_loader import db_exists, load_snapshots, load_videos
from dashboard.components.filters import (
    apply_date_filter,
    date_range_filter,
    top_n_slider,
)
from src.analysis.trend_analyzer import best_posting_hours
from src.analysis.virality import ViralityScorer

# ─── Page config ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Trending · Music Analytics", page_icon="🔥", layout="wide"
)
st.markdown(
    """
<style>
.stApp { background: #0a0a1a; color: #e0e0e0; }
h1, h2, h3 { color: #FF6B35 !important; }
[data-testid="stMetric"] {
    background: linear-gradient(135deg,#2a1a0a,#3a2a10);
    border: 1px solid #6a4a2a; border-radius: 12px; padding: 16px;
}
[data-testid="stMetricValue"] { color: #FF6B35 !important; font-size: 1.8rem !important; }
</style>
""",
    unsafe_allow_html=True,
)

st.title("🔥 Trending Videos")
st.caption("Bài nào đang viral? Virality score và tốc độ tăng views ra sao?")
st.divider()

if not db_exists():
    st.warning("⚠️ Database not found. Run `make crawl` first.")
    st.stop()

# ─── Sidebar filters ─────────────────────────────────────────────────────────
start_date, end_date = date_range_filter(key="trending_dates", default_days=30)
top_n = top_n_slider(key="trending_top_n", default=15)

# ─── Load & enrich data ───────────────────────────────────────────────────────
df_videos = load_videos()
df_snaps = load_snapshots()

if df_videos.empty:
    st.info("No video data yet. Run `make crawl` to populate the database.")
    st.stop()

# Compute virality scores
scorer = ViralityScorer()
now = datetime.now(tz=UTC)


def _days_old(ts) -> int:
    if pd.isna(ts):
        return 365
    ts = ts if ts.tzinfo else ts.tz_localize("UTC")
    return max(0, (now - ts).days)


df_videos = df_videos.copy()
df_videos["days_old"] = df_videos["published_at"].apply(_days_old)
df_videos["virality_score"] = df_videos.apply(
    lambda r: scorer.score(
        int(r.get("view_count") or 0),
        int(r.get("like_count") or 0),
        int(r.get("comment_count") or 0),
        days_old=int(r["days_old"]),
    ),
    axis=1,
)

# Apply date filter
df_filtered = apply_date_filter(df_videos, "published_at", start_date, end_date)

# ─── KPIs ────────────────────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric("🎬 Videos in range", f"{len(df_filtered):,}")
if not df_filtered.empty:
    c2.metric("🔥 Avg Virality", f"{df_filtered['virality_score'].mean():.1f}")
    c3.metric("👁️ Total Views", f"{int(df_filtered['view_count'].sum()):,}")
    c4.metric("👍 Total Likes", f"{int(df_filtered['like_count'].sum()):,}")

st.divider()

# ─── Charts ───────────────────────────────────────────────────────────────────
if df_filtered.empty:
    st.warning("No videos in selected date range. Try expanding the filter.")
    st.stop()

tab1, tab2, tab3, tab4 = st.tabs(
    ["🏆 Leaderboard", "📊 Scatter", "📈 Timeline", "⏰ Best Hours"]
)

with tab1:
    st.plotly_chart(
        top_trending_bar(df_filtered, top_n=top_n), use_container_width=True
    )
    st.subheader(f"Top {top_n} Table")
    display = df_filtered.nlargest(top_n, "virality_score")[
        [
            "title",
            "virality_score",
            "view_count",
            "like_count",
            "comment_count",
            "days_old",
        ]
    ].reset_index(drop=True)
    display.index += 1
    st.dataframe(display, use_container_width=True)

with tab2:
    st.plotly_chart(virality_scatter(df_filtered), use_container_width=True)

with tab3:
    if df_snaps.empty:
        st.info("No snapshots available yet — run periodic snapshots to see timeline.")
    else:
        top_ids = df_filtered.nlargest(5, "virality_score")["video_id"].tolist()
        titles = df_filtered.set_index("video_id")["title"].to_dict()
        st.plotly_chart(
            view_growth_timeline(df_snaps, top_ids, titles),
            use_container_width=True,
        )

with tab4:
    vids_list = df_filtered[["published_at", "view_count"]].dropna().copy()
    vids_list["published_at"] = vids_list["published_at"].dt.strftime(
        "%Y-%m-%dT%H:%M:%S+00:00"
    )
    hours = best_posting_hours(vids_list.to_dict("records"), top_n=24)
    if hours:
        import plotly.express as px

        df_hours = pd.DataFrame(hours).sort_values("hour")
        fig = px.bar(
            df_hours,
            x="hour",
            y="avg_view_count",
            title="⏰ Best Posting Hours (UTC)",
            labels={"hour": "Hour of Day (UTC)", "avg_view_count": "Avg Views"},
            color="avg_view_count",
            color_continuous_scale="YlOrRd",
        )
        fig.update_layout(xaxis=dict(dtick=1), height=380)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Not enough data to compute best posting hours.")
