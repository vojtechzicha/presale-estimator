"""Main Streamlit application – Presale Estimate Assistant."""

import streamlit as st
from src import db

# ── Page config ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Presale Estimate Assistant",
    page_icon="//",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────────────────────

st.markdown("""
<style>
    /* Global typography */
    .block-container { padding-top: 2rem; }

    /* Metric cards */
    div[data-testid="stMetric"] {
        background: linear-gradient(135deg, rgba(99,102,241,0.08), rgba(99,102,241,0.02));
        border: 1px solid rgba(99,102,241,0.15);
        border-radius: 12px;
        padding: 1rem 1.25rem;
    }
    div[data-testid="stMetric"] label {
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        opacity: 0.7;
    }
    div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
        font-size: 1.8rem;
        font-weight: 700;
    }

    /* Tabs styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0;
        border-bottom: 2px solid rgba(99,102,241,0.1);
    }
    .stTabs [data-baseweb="tab"] {
        padding: 0.75rem 1.5rem;
        font-weight: 500;
    }
    .stTabs [aria-selected="true"] {
        border-bottom: 2px solid rgb(99,102,241);
    }

    /* Cards / containers */
    .risk-card {
        background: rgba(99,102,241,0.04);
        border: 1px solid rgba(99,102,241,0.12);
        border-radius: 10px;
        padding: 1rem 1.25rem;
        margin-bottom: 0.75rem;
    }
    .risk-card h4 { margin: 0 0 0.25rem 0; font-size: 0.95rem; }
    .risk-card p { margin: 0; font-size: 0.85rem; opacity: 0.8; }

    .warning-box {
        background: rgba(245,158,11,0.08);
        border-left: 3px solid rgb(245,158,11);
        border-radius: 0 8px 8px 0;
        padding: 0.75rem 1rem;
        margin-bottom: 0.5rem;
        font-size: 0.85rem;
    }

    .success-box {
        background: rgba(16,185,129,0.08);
        border-left: 3px solid rgb(16,185,129);
        border-radius: 0 8px 8px 0;
        padding: 0.75rem 1rem;
        margin-bottom: 0.5rem;
        font-size: 0.85rem;
    }

    .info-box {
        background: rgba(99,102,241,0.06);
        border-left: 3px solid rgb(99,102,241);
        border-radius: 0 8px 8px 0;
        padding: 0.75rem 1rem;
        margin-bottom: 0.5rem;
        font-size: 0.85rem;
    }

    /* Score badges */
    .score-low { color: #10b981; font-weight: 700; }
    .score-mid { color: #f59e0b; font-weight: 700; }
    .score-high { color: #ef4444; font-weight: 700; }

    /* Sidebar branding */
    [data-testid="stSidebar"] > div:first-child {
        padding-top: 1.5rem;
    }

    /* Expander styling */
    .streamlit-expanderHeader {
        font-weight: 600;
        font-size: 0.9rem;
    }

    /* Dividers */
    hr {
        border: none;
        height: 1px;
        background: linear-gradient(to right, transparent, rgba(99,102,241,0.2), transparent);
        margin: 1.5rem 0;
    }
</style>
""", unsafe_allow_html=True)

# ── Initialize database ─────────────────────────────────────────────────────

db.init_db()

# ── Navigation ───────────────────────────────────────────────────────────────

corpus_page = st.Page("pages/1_corpus_setup.py", title="Corpus Setup", icon=":material/folder_open:")
rfq_page = st.Page("pages/2_new_rfq.py", title="New RFQ", icon=":material/edit_note:")
review_page = st.Page("pages/3_review_result.py", title="Review Result", icon=":material/rate_review:")
export_page = st.Page("pages/4_export.py", title="Export", icon=":material/download:")

pg = st.navigation([corpus_page, rfq_page, review_page, export_page])
pg.run()
