"""Reusable Streamlit filter widgets for the dashboard.

All functions return the selected value(s) so pages can use them
to filter DataFrames independently.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st


def date_range_filter(
    key: str = "date_range",
    default_days: int = 30,
    label: str = "📅 Date Range",
) -> tuple[date, date]:
    """Sidebar date range picker.

    Args:
        key: Unique widget key.
        default_days: Default lookback window in days.
        label: Section header label.

    Returns:
        (start_date, end_date) as date objects.
    """
    st.sidebar.subheader(label)
    today = date.today()
    start = st.sidebar.date_input(
        "From",
        value=today - timedelta(days=default_days),
        key=f"{key}_start",
    )
    end = st.sidebar.date_input(
        "To",
        value=today,
        key=f"{key}_end",
    )
    return start, end  # type: ignore[return-value]


def top_n_slider(
    key: str = "top_n",
    label: str = "🔢 Top N",
    min_value: int = 5,
    max_value: int = 50,
    default: int = 15,
) -> int:
    """Sidebar slider for selecting top-N results.

    Returns:
        Selected integer value.
    """
    return st.sidebar.slider(
        label, min_value=min_value, max_value=max_value, value=default, key=key
    )


def channel_multiselect(
    channels: pd.DataFrame,
    key: str = "channels",
    label: str = "🎤 Filter by Artist",
) -> list[str]:
    """Sidebar multi-select for channel/artist filtering.

    Args:
        channels: DataFrame with at least ``channel_id`` and ``title`` columns.
        key: Unique widget key.
        label: Section header label.

    Returns:
        List of selected channel_ids (empty = all).
    """
    st.sidebar.subheader(label)
    if channels.empty:
        st.sidebar.caption("No channels loaded.")
        return []

    options = channels.set_index("channel_id")["title"].to_dict()
    selected_titles = st.sidebar.multiselect(
        "Artists",
        options=list(options.values()),
        default=[],
        key=key,
    )
    # Map back to channel_ids
    reverse = {v: k for k, v in options.items()}
    return [reverse[t] for t in selected_titles if t in reverse]


def sentiment_filter(key: str = "sentiment") -> list[str]:
    """Sidebar multi-select for sentiment labels.

    Returns:
        List of selected sentiment strings (empty = all).
    """
    st.sidebar.subheader("💬 Sentiment")
    return st.sidebar.multiselect(
        "Labels",
        options=["positive", "negative", "neutral"],
        default=["positive", "negative", "neutral"],
        key=key,
    )


def metric_selector(
    key: str = "metric",
    label: str = "📊 Sort By",
    options: list[str] | None = None,
) -> str:
    """Sidebar selectbox for choosing a ranking metric.

    Returns:
        Selected metric name string.
    """
    if options is None:
        options = ["subscriber_count", "total_view_count", "video_count"]
    return st.sidebar.selectbox(label, options=options, key=key)  # type: ignore[return-value]


def apply_date_filter(
    df: pd.DataFrame,
    date_col: str,
    start: date,
    end: date,
) -> pd.DataFrame:
    """Filter a DataFrame by a date column.

    Args:
        df: Input DataFrame.
        date_col: Column name containing datetime values.
        start: Inclusive start date.
        end: Inclusive end date.

    Returns:
        Filtered DataFrame.
    """
    if date_col not in df.columns or df.empty:
        return df

    col = pd.to_datetime(df[date_col], errors="coerce", utc=True)
    mask = (col.dt.date >= start) & (col.dt.date <= end)
    return df[mask].copy()


def apply_channel_filter(
    df: pd.DataFrame,
    selected_channel_ids: list[str],
    channel_col: str = "channel_id",
) -> pd.DataFrame:
    """Filter a DataFrame to only rows matching selected channels.

    Returns the full DataFrame if no channels selected.
    """
    if not selected_channel_ids or df.empty:
        return df
    return df[df[channel_col].isin(selected_channel_ids)].copy()
