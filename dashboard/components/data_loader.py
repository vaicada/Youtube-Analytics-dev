"""Shared data loading utilities for all dashboard pages.

Centralises DB connection and caching so every page uses
the same cached DataFrames (avoids repeated DB reads).
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text

_DB_PATH = _ROOT / "data" / "music_analytics.db"


@st.cache_resource(show_spinner=False)
def get_engine():
    """Return a cached SQLAlchemy engine (shared across pages)."""
    return create_engine(f"sqlite:///{_DB_PATH}")


@st.cache_data(ttl=300, show_spinner="Loading data…")
def load_videos() -> pd.DataFrame:
    engine = get_engine()
    with engine.connect() as conn:
        return pd.read_sql(
            "SELECT * FROM videos ORDER BY crawled_at DESC",
            conn,
            parse_dates=["published_at", "crawled_at", "updated_at"],
        )


@st.cache_data(ttl=300, show_spinner=False)
def load_channels() -> pd.DataFrame:
    engine = get_engine()
    with engine.connect() as conn:
        return pd.read_sql(
            "SELECT * FROM channels ORDER BY subscriber_count DESC",
            conn,
            parse_dates=["crawled_at"],
        )


@st.cache_data(ttl=300, show_spinner=False)
def load_comments() -> pd.DataFrame:
    engine = get_engine()
    with engine.connect() as conn:
        return pd.read_sql(
            "SELECT * FROM comments ORDER BY published_at DESC",
            conn,
            parse_dates=["published_at", "crawled_at"],
        )


@st.cache_data(ttl=300, show_spinner=False)
def load_snapshots() -> pd.DataFrame:
    engine = get_engine()
    with engine.connect() as conn:
        return pd.read_sql(
            "SELECT * FROM video_snapshots ORDER BY snapshot_at ASC",
            conn,
            parse_dates=["snapshot_at"],
        )


@st.cache_data(ttl=60, show_spinner=False)
def load_crawl_jobs() -> pd.DataFrame:
    engine = get_engine()
    with engine.connect() as conn:
        return pd.read_sql(
            "SELECT * FROM crawl_jobs ORDER BY started_at DESC LIMIT 100",
            conn,
            parse_dates=["started_at", "completed_at"],
        )


def db_exists() -> bool:
    return _DB_PATH.exists()
