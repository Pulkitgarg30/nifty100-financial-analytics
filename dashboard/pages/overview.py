"""Overview page — company selector, key metric cards, about + pros/cons."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.db import load_analysis, load_companies, load_pros_cons


def _metric_card(label: str, value, suffix: str = "", delta=None):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        st.metric(label, "N/A")
    else:
        formatted = f"{value:,.2f}{suffix}" if isinstance(value, float) else f"{value}{suffix}"
        st.metric(label, formatted, delta=delta)


def render():
    st.title("🏠 Company Overview")

    companies = load_companies()
    options = companies["symbol"].tolist()
    labels  = {row.symbol: f"{row.symbol} — {row.company_name}" for row in companies.itertuples()}

    selected = st.selectbox(
        "Select a company",
        options,
        format_func=lambda s: labels[s],
    )

    row = companies[companies["symbol"] == selected].iloc[0]

    st.markdown("---")

    # ── Company header ─────────────────────────────────────────────────────────
    col_name, col_link = st.columns([3, 1])
    with col_name:
        st.subheader(row["company_name"])
    with col_link:
        if pd.notna(row.get("website")) and row["website"]:
            st.link_button("🌐 Website", row["website"])

    # ── About ──────────────────────────────────────────────────────────────────
    if pd.notna(row.get("about_company")) and row["about_company"]:
        with st.expander("About the company", expanded=True):
            st.write(row["about_company"])

    st.markdown("---")

    # ── Key metric cards ───────────────────────────────────────────────────────
    st.subheader("Key Metrics")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        _metric_card("Face Value (₹)", row.get("face_value"))
    with c2:
        _metric_card("Book Value (₹)", row.get("book_value"))
    with c3:
        _metric_card("ROCE", row.get("roce_pct"), suffix=" %")
    with c4:
        _metric_card("ROE", row.get("roe_pct"), suffix=" %")

    st.markdown("---")

    # ── CAGR / growth analysis ─────────────────────────────────────────────────
    analysis = load_analysis(selected)
    if not analysis.empty:
        st.subheader("Growth Metrics (CAGR)")

        pivot = analysis.pivot(index="period_label", columns="metric_name", values="value_pct")
        period_order = ["10Y", "5Y", "3Y", "1Y", "TTM"]
        pivot = pivot.reindex([p for p in period_order if p in pivot.index])

        fig = go.Figure()
        colors = ["#636EFA", "#EF553B", "#00CC96", "#AB63FA", "#FFA15A"]
        for i, col in enumerate(pivot.columns):
            fig.add_trace(go.Bar(
                name=col.replace("_", " ").title(),
                x=pivot.index,
                y=pivot[col],
                marker_color=colors[i % len(colors)],
            ))

        fig.update_layout(
            barmode="group",
            xaxis_title="Period",
            yaxis_title="% Growth",
            legend_title="Metric",
            height=380,
            margin=dict(t=20, b=20),
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Growth data was not scraped for this company. Available for: HDFCBANK, INFY, SBILIFE, TCS, WIPRO.")

    st.markdown("---")

    # ── Pros & Cons ────────────────────────────────────────────────────────────
    pc = load_pros_cons(selected)
    if not pc.empty:
        st.subheader("Pros & Cons")
        pros = pc[pc["entry_type"] == "pros"]["description"].tolist()
        cons = pc[pc["entry_type"] == "cons"]["description"].tolist()

        col_pros, col_cons = st.columns(2)
        with col_pros:
            st.markdown("**✅ Pros**")
            for p in pros:
                st.markdown(f"- {p}")
        with col_cons:
            st.markdown("**❌ Cons**")
            for c in cons:
                st.markdown(f"- {c}")
    else:
        st.info("Pros/cons data was not scraped for this company. Available for: HDFCBANK, INFY, SBILIFE, TCS, WIPRO.")
