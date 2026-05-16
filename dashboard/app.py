"""
Nifty 100 Financial Analytics — Streamlit Dashboard
Run: streamlit run dashboard/app.py
"""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

st.set_page_config(
    page_title="Nifty 100 Financial Analytics",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Sidebar navigation ─────────────────────────────────────────────────────────
st.sidebar.title("📈 Nifty 100 Analytics")
st.sidebar.markdown("---")

page = st.sidebar.radio(
    "Navigate",
    ["🏠 Overview", "📊 P&L Trends", "🏦 Balance Sheet & Cash Flow", "⚖️ Compare Companies"],
)

st.sidebar.markdown("---")
st.sidebar.caption("Data sourced from Screener.in via ETL pipeline.")

# ── Page routing ───────────────────────────────────────────────────────────────
if page == "🏠 Overview":
    from dashboard.pages.overview import render
    render()
elif page == "📊 P&L Trends":
    from dashboard.pages.profit_loss import render
    render()
elif page == "🏦 Balance Sheet & Cash Flow":
    from dashboard.pages.balance_sheet import render
    render()
elif page == "⚖️ Compare Companies":
    from dashboard.pages.compare import render
    render()
