"""Reusable Plotly chart components for the Streamlit dashboard.

All functions accept plain DataFrames and return go.Figure objects.
No Streamlit calls inside — keeps charts testable and reusable.
"""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd

# ─── Colour palette ──────────────────────────────────────────────────────────
_PALETTE = {
    "primary":  "#636EFA",
    "positive": "#00CC96",
    "negative": "#EF553B",
    "neutral":  "#FFA15A",
    "gold":     "#FFD700",
    "purple":   "#AB63FA",
}
_GRADIENT_HOT     = "Hot"
_GRADIENT_VIRIDIS = "Viridis"
_GRADIENT_GREENS  = "Greens"
_GRADIENT_RDBU    = "RdBu_r"


# ─── Overview charts ─────────────────────────────────────────────────────────


def kpi_cards(
    total_videos: int,
    total_channels: int,
    total_comments: int,
    api_units_today: int,
) -> go.Figure:
    """Indicator (KPI card) figure with four metrics."""
    fig = go.Figure()
    kpis = [
        ("📹 Videos",    total_videos,     ""),
        ("📺 Channels",  total_channels,   ""),
        ("💬 Comments",  total_comments,   ""),
        ("⚡ API Units", api_units_today,  " / 10k"),
    ]
    for i, (label, value, suffix) in enumerate(kpis):
        fig.add_trace(
            go.Indicator(
                mode="number",
                value=value,
                number={"suffix": suffix, "font": {"size": 36}},
                title={"text": label, "font": {"size": 14}},
                domain={"row": 0, "column": i},
            )
        )
    fig.update_layout(
        grid={"rows": 1, "columns": 4, "pattern": "independent"},
        height=140,
        margin=dict(t=20, b=10, l=10, r=10),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def view_count_histogram(df: pd.DataFrame) -> go.Figure:
    """Log-scale histogram of view counts."""
    import numpy as np

    fig = px.histogram(
        df,
        x=df["view_count"].clip(lower=1).apply(lambda v: round(float(v ** 0.3), 3)),
        nbins=40,
        title="View Count Distribution (cube-root scale)",
        labels={"x": "Views^0.3", "y": "Count"},
        color_discrete_sequence=[_PALETTE["primary"]],
    )
    fig.update_layout(bargap=0.05, height=320)
    return fig


# ─── Trending charts ──────────────────────────────────────────────────────────


def top_trending_bar(df: pd.DataFrame, top_n: int = 15) -> go.Figure:
    """Horizontal bar — top N videos by virality score."""
    data = df.nlargest(top_n, "virality_score")
    fig = px.bar(
        data,
        x="virality_score",
        y="title",
        orientation="h",
        title=f"🔥 Top {top_n} Trending Videos",
        labels={"virality_score": "Virality Score (0–100)", "title": ""},
        color="virality_score",
        color_continuous_scale=_GRADIENT_HOT,
        hover_data=["view_count", "like_count"],
    )
    fig.update_layout(
        yaxis={"categoryorder": "total ascending"},
        coloraxis_showscale=False,
        height=max(350, top_n * 28),
    )
    return fig


def virality_scatter(df: pd.DataFrame) -> go.Figure:
    """Scatter: log(views) vs virality score, coloured by days_old."""
    import numpy as np

    fig = px.scatter(
        df,
        x=df["view_count"].clip(lower=1).apply(lambda v: round(float(v) ** 0.5, 1)),
        y="virality_score",
        hover_name="title",
        color="days_old",
        color_continuous_scale="Plasma_r",
        title="Virality Score vs. √Views (colour = age in days)",
        labels={"x": "√Views", "y": "Virality Score", "days_old": "Days Old"},
        opacity=0.7,
    )
    fig.update_layout(height=380)
    return fig


def view_growth_timeline(df_snaps: pd.DataFrame, video_ids: list[str], titles: dict[str, str]) -> go.Figure:
    """Multi-line chart: view count over time for given video_ids."""
    fig = go.Figure()
    for vid in video_ids:
        snap = df_snaps[df_snaps["video_id"] == vid].sort_values("snapshot_at")
        if snap.empty:
            continue
        label = titles.get(vid, vid)[:40]
        fig.add_trace(go.Scatter(
            x=snap["snapshot_at"],
            y=snap["view_count"],
            mode="lines+markers",
            name=label,
        ))
    fig.update_layout(
        title="📈 View Count Over Time",
        xaxis_title="Date",
        yaxis_title="View Count",
        height=380,
        hovermode="x unified",
    )
    return fig


# ─── Artist charts ────────────────────────────────────────────────────────────


def artist_ranking_bar(df: pd.DataFrame, metric: str = "subscriber_count", top_n: int = 15) -> go.Figure:
    """Horizontal bar — top N channels by chosen metric."""
    label_map = {
        "subscriber_count": "Subscribers",
        "total_view_count": "Total Views",
        "video_count": "Videos",
    }
    data = df.nlargest(top_n, metric)
    fig = px.bar(
        data,
        x=metric,
        y="title",
        orientation="h",
        title=f"🏆 Top {top_n} Artists by {label_map.get(metric, metric)}",
        labels={metric: label_map.get(metric, metric), "title": ""},
        color=metric,
        color_continuous_scale=_GRADIENT_VIRIDIS,
    )
    fig.update_layout(
        yaxis={"categoryorder": "total ascending"},
        coloraxis_showscale=False,
        height=max(350, top_n * 28),
    )
    return fig


def engagement_heatmap(df: pd.DataFrame) -> go.Figure:
    """Heatmap of avg engagement rate by channel × metric."""
    pivot = (
        df.groupby("channel_id")[["view_count", "like_count", "comment_count"]]
        .mean()
        .round(0)
    )
    fig = px.imshow(
        pivot.T,
        title="Avg Metrics per Channel",
        color_continuous_scale="Blues",
        aspect="auto",
    )
    fig.update_layout(height=300)
    return fig


# ─── Sentiment charts ─────────────────────────────────────────────────────────


def sentiment_donut(df: pd.DataFrame) -> go.Figure:
    """Donut chart: sentiment label distribution."""
    counts = df["sentiment_label"].value_counts().reset_index()
    counts.columns = ["Sentiment", "Count"]
    color_map = {
        "positive": _PALETTE["positive"],
        "negative": _PALETTE["negative"],
        "neutral":  _PALETTE["neutral"],
    }
    fig = px.pie(
        counts,
        values="Count",
        names="Sentiment",
        title="💬 Comment Sentiment Distribution",
        color="Sentiment",
        color_discrete_map=color_map,
        hole=0.45,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    fig.update_layout(height=360)
    return fig


def sentiment_trend_line(df: pd.DataFrame) -> go.Figure:
    """Monthly sentiment trend: positive / negative / neutral counts."""
    df = df.copy()
    df["month"] = pd.to_datetime(df["published_at"]).dt.to_period("M").astype(str)
    monthly = df.groupby(["month", "sentiment_label"]).size().reset_index(name="count")

    fig = px.line(
        monthly,
        x="month",
        y="count",
        color="sentiment_label",
        title="📅 Monthly Sentiment Trend",
        labels={"month": "Month", "count": "Comments", "sentiment_label": "Sentiment"},
        color_discrete_map={
            "positive": _PALETTE["positive"],
            "negative": _PALETTE["negative"],
            "neutral":  _PALETTE["neutral"],
        },
        markers=True,
    )
    fig.update_layout(height=360, hovermode="x unified")
    return fig


def correlation_heatmap(df: pd.DataFrame, cols: list[str] | None = None) -> go.Figure:
    """Correlation heatmap for numeric columns."""
    if cols is None:
        cols = ["view_count", "like_count", "comment_count", "duration_seconds"]
    available = [c for c in cols if c in df.columns]
    corr = df[available].corr().round(3)
    fig = px.imshow(
        corr,
        text_auto=True,
        color_continuous_scale=_GRADIENT_RDBU,
        aspect="auto",
        title="📊 Metric Correlation Matrix",
    )
    fig.update_layout(height=380)
    return fig
