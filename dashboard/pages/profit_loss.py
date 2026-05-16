"""P&L Trends page — revenue, profit, margins, EPS over years."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.db import load_companies, load_profit_loss


def render():
    st.title("📊 Profit & Loss Trends")

    companies = load_companies()
    options   = companies["symbol"].tolist()
    labels    = {r.symbol: f"{r.symbol} — {r.company_name}" for r in companies.itertuples()}

    selected = st.selectbox("Select a company", options, format_func=lambda s: labels[s])

    df = load_profit_loss(selected)
    if df.empty:
        st.warning("No P&L data found for this company.")
        return

    # Exclude TTM from trend lines to keep axes clean; show it separately
    df_hist = df[df["year_label"] != "TTM"].copy()
    df_ttm  = df[df["year_label"] == "TTM"]

    st.markdown("---")

    # ── Revenue vs Expenses ────────────────────────────────────────────────────
    st.subheader("Revenue vs Expenses (₹ Cr)")
    fig1 = go.Figure()
    fig1.add_trace(go.Bar(x=df_hist["year_label"], y=df_hist["sales"],
                          name="Sales", marker_color="#636EFA"))
    fig1.add_trace(go.Bar(x=df_hist["year_label"], y=df_hist["expenses"],
                          name="Expenses", marker_color="#EF553B"))
    fig1.add_trace(go.Scatter(x=df_hist["year_label"], y=df_hist["net_profit"],
                              name="Net Profit", mode="lines+markers",
                              line=dict(color="#00CC96", width=2)))
    fig1.update_layout(barmode="group", height=380, margin=dict(t=10, b=10),
                       xaxis_title="Year", yaxis_title="₹ Crores")
    st.plotly_chart(fig1, use_container_width=True)

    # ── Margin trends ──────────────────────────────────────────────────────────
    st.subheader("Margin Trends (%)")
    col1, col2 = st.columns(2)

    with col1:
        fig2 = px.line(df_hist, x="year_label", y="opm_percentage",
                       markers=True, title="Operating Profit Margin %",
                       labels={"year_label": "Year", "opm_percentage": "OPM %"})
        fig2.update_traces(line_color="#AB63FA")
        fig2.update_layout(height=300, margin=dict(t=40, b=10))
        st.plotly_chart(fig2, use_container_width=True)

    with col2:
        fig3 = px.line(df_hist, x="year_label", y="net_profit_margin_pct",
                       markers=True, title="Net Profit Margin %",
                       labels={"year_label": "Year", "net_profit_margin_pct": "NPM %"})
        fig3.update_traces(line_color="#00CC96")
        fig3.update_layout(height=300, margin=dict(t=40, b=10))
        st.plotly_chart(fig3, use_container_width=True)

    # ── EPS trend ─────────────────────────────────────────────────────────────
    st.subheader("Earnings Per Share (EPS ₹)")
    fig4 = px.bar(df_hist, x="year_label", y="eps",
                  labels={"year_label": "Year", "eps": "EPS (₹)"},
                  color="eps", color_continuous_scale="Blues")
    fig4.update_layout(height=320, margin=dict(t=10, b=10), coloraxis_showscale=False)
    st.plotly_chart(fig4, use_container_width=True)

    # ── Interest coverage ──────────────────────────────────────────────────────
    st.subheader("Interest Coverage Ratio")
    fig5 = px.line(df_hist, x="year_label", y="interest_coverage",
                   markers=True,
                   labels={"year_label": "Year", "interest_coverage": "Coverage Ratio"})
    fig5.update_traces(line_color="#FFA15A")
    fig5.add_hline(y=1.5, line_dash="dash", line_color="red",
                   annotation_text="Danger zone (<1.5)", annotation_position="top left")
    fig5.update_layout(height=300, margin=dict(t=10, b=10))
    st.plotly_chart(fig5, use_container_width=True)

    st.markdown("---")

    # ── Raw data table ─────────────────────────────────────────────────────────
    with st.expander("View raw P&L data"):
        display_cols = ["year_label", "sales", "expenses", "operating_profit",
                        "net_profit", "eps", "opm_percentage", "net_profit_margin_pct",
                        "tax_percentage", "dividend_payout"]
        st.dataframe(
            df[display_cols].set_index("year_label"),
            use_container_width=True,
        )
