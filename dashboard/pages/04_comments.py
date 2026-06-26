"""Page 04 — Comments & Sentiment.

Answers: "Fan đang nói gì? Sentiment ra sao?"

Features:
- Sentiment distribution donut
- Monthly sentiment trend line
- Top positive / negative comments
- Word frequency by sentiment
- Per-video sentiment breakdown
- Filter: sentiment label, date range
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import re
from collections import Counter

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.charts import sentiment_donut, sentiment_trend_line
from dashboard.components.data_loader import db_exists, load_comments, load_videos
from dashboard.components.filters import (
    apply_date_filter,
    date_range_filter,
    sentiment_filter,
)

# ─── Page config ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Comments · Music Analytics", page_icon="💬", layout="wide"
)
st.markdown(
    """
<style>
.stApp { background: #0a0a1a; color: #e0e0e0; }
h1, h2, h3 { color: #00CC96 !important; }
[data-testid="stMetric"] {
    background: linear-gradient(135deg,#0a1a12,#102a1a);
    border: 1px solid #2a6a3a; border-radius: 12px; padding: 16px;
}
[data-testid="stMetricValue"] { color: #00CC96 !important; font-size: 1.8rem !important; }
</style>
""",
    unsafe_allow_html=True,
)

st.title("💬 Comments & Sentiment")
st.caption("Fan đang nói gì? Cảm xúc tổng quan ra sao?")
st.divider()

if not db_exists():
    st.warning("⚠️ Database not found. Run `make crawl` first.")
    st.stop()

# ─── Sidebar filters ─────────────────────────────────────────────────────────
start_date, end_date = date_range_filter(key="comment_dates", default_days=90)
selected_sentiments = sentiment_filter(key="comment_sentiment")

# ─── Load data ────────────────────────────────────────────────────────────────
df_comments = load_comments()
df_videos = load_videos()

if df_comments.empty:
    st.info("No comment data. Run `make crawl` to collect comments.")
    st.stop()

# Fill missing sentiment with 'unknown'
if "sentiment_label" not in df_comments.columns:
    st.info(
        "Sentiment data not available. Run `notebooks/02_sentiment_model.ipynb` first."
    )
    df_comments["sentiment_label"] = "neutral"
    df_comments["sentiment_score"] = 0.5

df_comments["sentiment_label"] = df_comments["sentiment_label"].fillna("neutral")

# Apply filters
df_filtered = apply_date_filter(df_comments, "published_at", start_date, end_date)
if selected_sentiments:
    df_filtered = df_filtered[df_filtered["sentiment_label"].isin(selected_sentiments)]

# ─── KPIs ────────────────────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric("💬 Comments in Range", f"{len(df_filtered):,}")
pos_pct = (
    (df_filtered["sentiment_label"] == "positive").mean() * 100
    if not df_filtered.empty
    else 0
)
neg_pct = (
    (df_filtered["sentiment_label"] == "negative").mean() * 100
    if not df_filtered.empty
    else 0
)
c2.metric("✅ Positive", f"{pos_pct:.1f}%")
c3.metric("❌ Negative", f"{neg_pct:.1f}%")
c4.metric("⚪ Neutral", f"{100 - pos_pct - neg_pct:.1f}%")

st.divider()

# ─── Tabs ────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs(
    ["🍩 Distribution", "📅 Trend", "🔤 Word Analysis", "💬 Top Comments"]
)

with tab1:
    col_donut, col_video = st.columns([1, 2])
    with col_donut:
        if not df_filtered.empty:
            st.plotly_chart(sentiment_donut(df_filtered), use_container_width=True)

    with col_video:
        # Per-video sentiment breakdown
        st.subheader("📊 Per-Video Sentiment")
        if not df_filtered.empty and not df_videos.empty:
            sent_by_vid = (
                df_filtered.groupby(["video_id", "sentiment_label"])
                .size()
                .reset_index(name="count")
            )
            sent_pct = sent_by_vid.copy()
            totals = sent_by_vid.groupby("video_id")["count"].transform("sum")
            sent_pct["pct"] = (sent_by_vid["count"] / totals * 100).round(1)

            top_vids = (
                df_filtered[df_filtered["sentiment_label"] == "positive"]
                .groupby("video_id")
                .size()
                .nlargest(8)
                .reset_index(name="positive_count")
                .merge(df_videos[["video_id", "title"]], on="video_id", how="left")
            )
            if not top_vids.empty:
                fig = px.bar(
                    top_vids,
                    x="positive_count",
                    y="title",
                    orientation="h",
                    title="Top Videos by Positive Comments",
                    color="positive_count",
                    color_continuous_scale="Greens",
                )
                fig.update_layout(
                    yaxis={"categoryorder": "total ascending"},
                    coloraxis_showscale=False,
                    height=350,
                )
                st.plotly_chart(fig, use_container_width=True)

with tab2:
    if not df_filtered.empty and "published_at" in df_filtered.columns:
        st.plotly_chart(sentiment_trend_line(df_filtered), use_container_width=True)
    else:
        st.info("Not enough data to show trend.")

with tab3:
    st.subheader("🔤 Most Frequent Words by Sentiment")
    STOPWORDS = {
        "the",
        "a",
        "an",
        "is",
        "are",
        "was",
        "và",
        "của",
        "trong",
        "với",
        "này",
        "đó",
        "có",
        "là",
        "được",
        "cho",
        "bài",
        "hát",
        "video",
        "i",
        "to",
        "this",
        "that",
        "it",
        "of",
        "in",
        "on",
        "at",
        "be",
        "do",
        "go",
        "me",
        "my",
        "lắm",
        "quá",
        "too",
        "so",
        "not",
        "but",
        "song",
        "music",
    }

    def get_top_words(texts: pd.Series, n: int = 20) -> list[tuple[str, int]]:
        words: list[str] = []
        for t in texts.dropna():
            words.extend(
                [w for w in re.findall(r"\b\w{3,}\b", t.lower()) if w not in STOPWORDS]
            )
        return Counter(words).most_common(n)

    col_pos, col_neg = st.columns(2)
    for col, label, color_scale in [
        (col_pos, "positive", "Greens"),
        (col_neg, "negative", "Reds"),
    ]:
        with col:
            subset = df_filtered[df_filtered["sentiment_label"] == label]["text"]
            words = get_top_words(subset, 15)
            if words:
                wdf = pd.DataFrame(words, columns=["Word", "Count"])
                fig = px.bar(
                    wdf,
                    x="Count",
                    y="Word",
                    orientation="h",
                    title=f"Top {label.capitalize()} Words",
                    color="Count",
                    color_continuous_scale=color_scale,
                )
                fig.update_layout(
                    yaxis={"categoryorder": "total ascending"},
                    coloraxis_showscale=False,
                    height=380,
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info(f"No {label} comments in range.")

with tab4:
    st.subheader("💬 Top Comments by Engagement")
    for label, emoji, _col_bg in [
        ("positive", "✅", "#0a2a12"),
        ("negative", "❌", "#2a0a0a"),
    ]:
        st.markdown(f"**{emoji} {label.capitalize()} Comments**")
        top_subset = (
            df_filtered[df_filtered["sentiment_label"] == label].nlargest(
                5, "like_count"
            )[["author", "text", "like_count", "sentiment_score"]]
            if "like_count" in df_filtered.columns
            else df_filtered[df_filtered["sentiment_label"] == label].head(5)[
                ["text", "sentiment_score"]
            ]
        )
        if top_subset.empty:
            st.caption(f"No {label} comments in selected range.")
        else:
            st.dataframe(
                top_subset.reset_index(drop=True),
                use_container_width=True,
                hide_index=True,
            )
        st.markdown("")
