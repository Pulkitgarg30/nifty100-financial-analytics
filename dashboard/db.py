"""
Shared database helpers for the Streamlit dashboard.
All queries return DataFrames; results are cached so each query runs once per session.
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import DATABASE_URL

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)
    return _engine


@st.cache_data(ttl=300)
def load_companies() -> pd.DataFrame:
    q = """
        SELECT symbol, company_name, about_company, website,
               face_value, book_value, roce_pct, roe_pct
        FROM dim_company
        ORDER BY company_name
    """
    return pd.read_sql(text(q), get_engine())


@st.cache_data(ttl=300)
def load_profit_loss(symbol: str) -> pd.DataFrame:
    q = """
        SELECT dy.year_label, dy.sort_order,
               pl.sales, pl.expenses, pl.operating_profit, pl.opm_percentage,
               pl.other_income, pl.interest, pl.depreciation,
               pl.profit_before_tax, pl.tax_percentage, pl.net_profit,
               pl.eps, pl.dividend_payout,
               pl.net_profit_margin_pct, pl.expense_ratio_pct, pl.interest_coverage
        FROM fact_profit_loss pl
        JOIN dim_year dy ON pl.year_id = dy.year_id
        WHERE pl.company_id = :sym
        ORDER BY dy.sort_order
    """
    return pd.read_sql(text(q), get_engine(), params={"sym": symbol})


@st.cache_data(ttl=300)
def load_balance_sheet(symbol: str) -> pd.DataFrame:
    q = """
        SELECT dy.year_label, dy.sort_order,
               bs.equity_capital, bs.reserves, bs.borrowings,
               bs.other_liabilities, bs.total_liabilities,
               bs.fixed_assets, bs.cwip, bs.investments,
               bs.other_asset, bs.total_assets, bs.debt_to_equity
        FROM fact_balance_sheet bs
        JOIN dim_year dy ON bs.year_id = dy.year_id
        WHERE bs.company_id = :sym
        ORDER BY dy.sort_order
    """
    return pd.read_sql(text(q), get_engine(), params={"sym": symbol})


@st.cache_data(ttl=300)
def load_cash_flow(symbol: str) -> pd.DataFrame:
    q = """
        SELECT dy.year_label, dy.sort_order,
               cf.operating_activity, cf.investing_activity,
               cf.financing_activity, cf.net_cash_flow, cf.free_cash_flow
        FROM fact_cash_flow cf
        JOIN dim_year dy ON cf.year_id = dy.year_id
        WHERE cf.company_id = :sym
        ORDER BY dy.sort_order
    """
    return pd.read_sql(text(q), get_engine(), params={"sym": symbol})


@st.cache_data(ttl=300)
def load_analysis(symbol: str) -> pd.DataFrame:
    q = """
        SELECT metric_name, period_label, value_pct
        FROM fact_analysis
        WHERE company_id = :sym
        ORDER BY metric_name, period_label
    """
    return pd.read_sql(text(q), get_engine(), params={"sym": symbol})


@st.cache_data(ttl=300)
def load_pros_cons(symbol: str) -> pd.DataFrame:
    q = """
        SELECT entry_type, description
        FROM fact_pros_cons
        WHERE company_id = :sym
        ORDER BY entry_type
    """
    return pd.read_sql(text(q), get_engine(), params={"sym": symbol})


@st.cache_data(ttl=300)
def load_compare_pl(symbols: tuple) -> pd.DataFrame:
    q = """
        SELECT pl.company_id, dy.year_label, dy.sort_order,
               pl.sales, pl.net_profit, pl.net_profit_margin_pct,
               pl.opm_percentage, pl.eps
        FROM fact_profit_loss pl
        JOIN dim_year dy ON pl.year_id = dy.year_id
        WHERE pl.company_id = ANY(:syms)
        ORDER BY pl.company_id, dy.sort_order
    """
    return pd.read_sql(text(q), get_engine(), params={"syms": list(symbols)})


@st.cache_data(ttl=300)
def load_compare_bs(symbols: tuple) -> pd.DataFrame:
    q = """
        SELECT bs.company_id, dy.year_label, dy.sort_order,
               bs.total_assets, bs.borrowings, bs.debt_to_equity
        FROM fact_balance_sheet bs
        JOIN dim_year dy ON bs.year_id = dy.year_id
        WHERE bs.company_id = ANY(:syms)
        ORDER BY bs.company_id, dy.sort_order
    """
    return pd.read_sql(text(q), get_engine(), params={"syms": list(symbols)})
