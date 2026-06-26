"""Streamlit Dashboard — Main App Entry Point.

Run with:
    streamlit run dashboard/app.py
    # or
    make dashboard

Multi-page structure:
    01_overview.py  — System health & KPI summary
    02_trending.py  — Top trending videos & virality
    03_artists.py   — Artist/channel rankings
    04_comments.py  — Sentiment analysis & fan insights
    05_reports.py   — Data export (Excel / PDF)
"""

from __future__ import annotations

import sys
from pathlib import Path

# Add project root so imports work regardless of launch directory
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st  # noqa: E402 — intentional: sys.path must be set first

# ─── Page config (must be first Streamlit call) ──────────────────────────────
st.set_page_config(
    page_title="🎵 YouTube Music Analytics",
    page_icon="🎵",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": None,
        "Report a bug": None,
        "About": "YouTube Music Analytics Dashboard — Built with Streamlit + Plotly",
    },
)

# ─── Global CSS ───────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    /* Sidebar gradient */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f0c29, #302b63, #24243e);
    }
    [data-testid="stSidebar"] * { color: #e0e0e0 !important; }

    /* Main background */
    .stApp { background: #0a0a1a; color: #e0e0e0; }

    /* Metric cards */
    [data-testid="stMetric"] {
        background: linear-gradient(135deg, #1e1e3a, #2a2a50);
        border: 1px solid #3a3a6a;
        border-radius: 12px;
        padding: 16px;
    }
    [data-testid="stMetricValue"] { color: #7EB6FF !important; font-size: 2rem !important; }
    [data-testid="stMetricLabel"] { color: #a0a0c0 !important; }

    /* Headers */
    h1, h2, h3 { color: #7EB6FF !important; }

    /* DataFrames */
    .stDataFrame { border-radius: 8px; overflow: hidden; }

    /* Buttons */
    .stButton > button {
        background: linear-gradient(135deg, #636EFA, #AB63FA);
        color: white;
        border: none;
        border-radius: 8px;
        padding: 0.5rem 1.5rem;
        font-weight: 600;
    }
    .stButton > button:hover {
        background: linear-gradient(135deg, #4b56f5, #9040f5);
        transform: translateY(-1px);
        box-shadow: 0 4px 15px rgba(100,110,250,0.4);
    }

    /* Tabs */
    .stTabs [data-baseweb="tab"] { color: #a0a0c0; }
    .stTabs [data-baseweb="tab"][aria-selected="true"] { color: #7EB6FF; border-bottom: 2px solid #7EB6FF; }

    /* Dividers */
    hr { border-color: #3a3a6a; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ─── Sidebar branding ─────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        """
        <div style="text-align:center; padding: 1rem 0;">
            <div style="font-size: 2.5rem;">🎵</div>
            <div style="font-size: 1.1rem; font-weight: 700; color: #7EB6FF;">
                Music Analytics
            </div>
            <div style="font-size: 0.75rem; color: #808080; margin-top: 4px;">
                YouTube Data Platform
            </div>
        </div>
        <hr style="border-color: #3a3a6a; margin: 0.5rem 0 1rem;">
        """,
        unsafe_allow_html=True,
    )
    st.markdown("**📂 Navigation**")
    st.markdown(
        """
        Use the **Pages** menu above to switch between:
        - 📊 **Overview** — System health
        - 🔥 **Trending** — Viral videos
        - 🏆 **Artists** — Channel rankings
        - 💬 **Comments** — Sentiment insights
        - 📄 **Reports** — Export data
        """,
    )

# ─── Home page content ────────────────────────────────────────────────────────
st.title("🎵 YouTube Music Analytics")
st.markdown("""
    **End-to-end analytics platform** for Vietnamese music on YouTube.

    Track trends, analyze sentiment, discover emerging artists, and export reports — all in one place.

    ---
    """)

col1, col2, col3 = st.columns(3)
with col1:
    st.markdown(
        """
        <div style="background: linear-gradient(135deg,#1e3a5f,#2a5080);
                    border-radius:12px; padding:1.5rem; text-align:center;">
            <div style="font-size:2rem;">🔥</div>
            <div style="font-weight:700; color:#7EB6FF; margin: 8px 0;">Trending</div>
            <div style="color:#a0a0c0; font-size:0.85rem;">
                Real-time virality scores & top video rankings
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col2:
    st.markdown(
        """
        <div style="background: linear-gradient(135deg,#3a1e5f,#502a80);
                    border-radius:12px; padding:1.5rem; text-align:center;">
            <div style="font-size:2rem;">💬</div>
            <div style="font-weight:700; color:#AB63FA; margin: 8px 0;">Sentiment</div>
            <div style="color:#a0a0c0; font-size:0.85rem;">
                AI-powered comment analysis in Vietnamese & English
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col3:
    st.markdown(
        """
        <div style="background: linear-gradient(135deg,#1e5f3a,#2a8050);
                    border-radius:12px; padding:1.5rem; text-align:center;">
            <div style="font-size:2rem;">📊</div>
            <div style="font-weight:700; color:#00CC96; margin: 8px 0;">Analytics</div>
            <div style="color:#a0a0c0; font-size:0.85rem;">
                Artist growth, engagement rates & export tools
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown(
    """
    <br>
    <div style="color:#606080; font-size:0.8rem; text-align:center;">
        Data powered by YouTube Data API v3 · Sentiment by underthesea + HuggingFace Transformers
    </div>
    """,
    unsafe_allow_html=True,
)
