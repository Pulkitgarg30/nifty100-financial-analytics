"""Balance Sheet & Cash Flow page."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.db import load_balance_sheet, load_cash_flow, load_companies


def render():
    st.title("🏦 Balance Sheet & Cash Flow")

    companies = load_companies()
    options   = companies["symbol"].tolist()
    labels    = {r.symbol: f"{r.symbol} — {r.company_name}" for r in companies.itertuples()}

    selected = st.selectbox("Select a company", options, format_func=lambda s: labels[s])

    bs = load_balance_sheet(selected)
    cf = load_cash_flow(selected)

    if bs.empty and cf.empty:
        st.warning("No data found for this company.")
        return

    bs_hist = bs[bs["year_label"] != "TTM"]
    cf_hist = cf[cf["year_label"] != "TTM"]

    st.markdown("---")

    # ── Assets vs Liabilities ──────────────────────────────────────────────────
    if not bs_hist.empty:
        st.subheader("Total Assets vs Total Liabilities (₹ Cr)")
        fig1 = go.Figure()
        fig1.add_trace(go.Bar(x=bs_hist["year_label"], y=bs_hist["total_assets"],
                              name="Total Assets", marker_color="#636EFA"))
        fig1.add_trace(go.Bar(x=bs_hist["year_label"], y=bs_hist["total_liabilities"],
                              name="Total Liabilities", marker_color="#EF553B"))
        fig1.update_layout(barmode="group", height=360, margin=dict(t=10, b=10),
                           xaxis_title="Year", yaxis_title="₹ Crores")
        st.plotly_chart(fig1, use_container_width=True)

        # ── Funding mix ────────────────────────────────────────────────────────
        st.subheader("Funding Mix (₹ Cr)")
        fig2 = go.Figure()
        fig2.add_trace(go.Bar(x=bs_hist["year_label"], y=bs_hist["equity_capital"],
                              name="Equity Capital", marker_color="#00CC96"))
        fig2.add_trace(go.Bar(x=bs_hist["year_label"], y=bs_hist["reserves"],
                              name="Reserves", marker_color="#AB63FA"))
        fig2.add_trace(go.Bar(x=bs_hist["year_label"], y=bs_hist["borrowings"],
                              name="Borrowings", marker_color="#EF553B"))
        fig2.update_layout(barmode="stack", height=360, margin=dict(t=10, b=10),
                           xaxis_title="Year", yaxis_title="₹ Crores")
        st.plotly_chart(fig2, use_container_width=True)

        # ── Debt to Equity ─────────────────────────────────────────────────────
        st.subheader("Debt-to-Equity Ratio")
        fig3 = px.line(bs_hist, x="year_label", y="debt_to_equity", markers=True,
                       labels={"year_label": "Year", "debt_to_equity": "D/E Ratio"})
        fig3.update_traces(line_color="#FFA15A")
        fig3.add_hline(y=1.0, line_dash="dash", line_color="red",
                       annotation_text="D/E = 1 (equal debt & equity)",
                       annotation_position="top left")
        fig3.update_layout(height=300, margin=dict(t=10, b=10))
        st.plotly_chart(fig3, use_container_width=True)

    st.markdown("---")

    # ── Cash Flow ──────────────────────────────────────────────────────────────
    if not cf_hist.empty:
        st.subheader("Cash Flow Breakdown (₹ Cr)")
        fig4 = go.Figure()
        fig4.add_trace(go.Bar(x=cf_hist["year_label"], y=cf_hist["operating_activity"],
                              name="Operating", marker_color="#00CC96"))
        fig4.add_trace(go.Bar(x=cf_hist["year_label"], y=cf_hist["investing_activity"],
                              name="Investing", marker_color="#EF553B"))
        fig4.add_trace(go.Bar(x=cf_hist["year_label"], y=cf_hist["financing_activity"],
                              name="Financing", marker_color="#636EFA"))
        fig4.add_trace(go.Scatter(x=cf_hist["year_label"], y=cf_hist["net_cash_flow"],
                                  name="Net Cash Flow", mode="lines+markers",
                                  line=dict(color="white", width=2, dash="dot")))
        fig4.update_layout(barmode="group", height=380, margin=dict(t=10, b=10),
                           xaxis_title="Year", yaxis_title="₹ Crores")
        st.plotly_chart(fig4, use_container_width=True)

        st.subheader("Free Cash Flow (₹ Cr)")
        colors = ["#00CC96" if v >= 0 else "#EF553B" for v in cf_hist["free_cash_flow"].fillna(0)]
        fig5 = go.Figure(go.Bar(
            x=cf_hist["year_label"],
            y=cf_hist["free_cash_flow"],
            marker_color=colors,
        ))
        fig5.add_hline(y=0, line_color="white", line_width=1)
        fig5.update_layout(height=300, margin=dict(t=10, b=10),
                           xaxis_title="Year", yaxis_title="₹ Crores")
        st.plotly_chart(fig5, use_container_width=True)

    st.markdown("---")

    # ── Raw tables ─────────────────────────────────────────────────────────────
    col1, col2 = st.columns(2)
    with col1:
        with st.expander("View raw Balance Sheet data"):
            if not bs.empty:
                st.dataframe(
                    bs.drop(columns=["sort_order"]).set_index("year_label"),
                    use_container_width=True,
                )
    with col2:
        with st.expander("View raw Cash Flow data"):
            if not cf.empty:
                st.dataframe(
                    cf.drop(columns=["sort_order"]).set_index("year_label"),
                    use_container_width=True,
                )
