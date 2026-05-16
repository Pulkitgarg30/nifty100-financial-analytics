"""Compare Companies page — side-by-side P&L and balance sheet."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.db import load_companies, load_compare_bs, load_compare_pl


def render():
    st.title("⚖️ Compare Companies")

    companies = load_companies()
    options   = companies["symbol"].tolist()
    labels    = {r.symbol: f"{r.symbol} — {r.company_name}" for r in companies.itertuples()}

    selected = st.multiselect(
        "Select 2–5 companies to compare",
        options,
        default=options[:3],
        format_func=lambda s: labels[s],
        max_selections=5,
    )

    if len(selected) < 2:
        st.info("Please select at least 2 companies.")
        return

    syms = tuple(selected)
    pl = load_compare_pl(syms)
    bs = load_compare_bs(syms)

    if pl.empty:
        st.warning("No P&L data found for the selected companies.")
        return

    pl_hist = pl[pl["year_label"] != "TTM"]
    bs_hist = bs[bs["year_label"] != "TTM"] if not bs.empty else bs

    st.markdown("---")

    # ── Revenue comparison ─────────────────────────────────────────────────────
    st.subheader("Revenue (Sales) Comparison (₹ Cr)")
    fig1 = px.line(pl_hist, x="year_label", y="sales", color="company_id",
                   markers=True,
                   labels={"year_label": "Year", "sales": "Sales (₹ Cr)",
                           "company_id": "Company"})
    fig1.update_layout(height=360, margin=dict(t=10, b=10))
    st.plotly_chart(fig1, use_container_width=True)

    # ── Net Profit comparison ──────────────────────────────────────────────────
    st.subheader("Net Profit Comparison (₹ Cr)")
    fig2 = px.line(pl_hist, x="year_label", y="net_profit", color="company_id",
                   markers=True,
                   labels={"year_label": "Year", "net_profit": "Net Profit (₹ Cr)",
                           "company_id": "Company"})
    fig2.update_layout(height=360, margin=dict(t=10, b=10))
    st.plotly_chart(fig2, use_container_width=True)

    # ── Net Profit Margin comparison ───────────────────────────────────────────
    st.subheader("Net Profit Margin % Comparison")
    fig3 = px.line(pl_hist, x="year_label", y="net_profit_margin_pct", color="company_id",
                   markers=True,
                   labels={"year_label": "Year", "net_profit_margin_pct": "NPM %",
                           "company_id": "Company"})
    fig3.update_layout(height=340, margin=dict(t=10, b=10))
    st.plotly_chart(fig3, use_container_width=True)

    # ── EPS comparison ─────────────────────────────────────────────────────────
    st.subheader("EPS (₹) Comparison")
    fig4 = px.line(pl_hist, x="year_label", y="eps", color="company_id",
                   markers=True,
                   labels={"year_label": "Year", "eps": "EPS (₹)",
                           "company_id": "Company"})
    fig4.update_layout(height=340, margin=dict(t=10, b=10))
    st.plotly_chart(fig4, use_container_width=True)

    st.markdown("---")

    # ── Debt-to-Equity comparison ──────────────────────────────────────────────
    if not bs_hist.empty:
        st.subheader("Debt-to-Equity Ratio Comparison")
        fig5 = px.line(bs_hist, x="year_label", y="debt_to_equity", color="company_id",
                       markers=True,
                       labels={"year_label": "Year", "debt_to_equity": "D/E Ratio",
                               "company_id": "Company"})
        fig5.add_hline(y=1.0, line_dash="dash", line_color="gray",
                       annotation_text="D/E = 1")
        fig5.update_layout(height=340, margin=dict(t=10, b=10))
        st.plotly_chart(fig5, use_container_width=True)

    st.markdown("---")

    # ── Latest-year snapshot table ─────────────────────────────────────────────
    st.subheader("Latest Year Snapshot")
    latest = (
        pl_hist.sort_values("sort_order")
               .groupby("company_id")
               .last()
               .reset_index()
    )[["company_id", "year_label", "sales", "net_profit", "net_profit_margin_pct", "eps"]]

    if not bs_hist.empty:
        latest_bs = (
            bs_hist.sort_values("sort_order")
                   .groupby("company_id")
                   .last()
                   .reset_index()
        )[["company_id", "debt_to_equity"]]
        latest = latest.merge(latest_bs, on="company_id", how="left")

    latest = latest.rename(columns={
        "company_id": "Company",
        "year_label": "Year",
        "sales": "Sales (₹ Cr)",
        "net_profit": "Net Profit (₹ Cr)",
        "net_profit_margin_pct": "NPM %",
        "eps": "EPS (₹)",
        "debt_to_equity": "D/E Ratio",
    })
    st.dataframe(
        latest.set_index("Company"),
        use_container_width=True,
    )
