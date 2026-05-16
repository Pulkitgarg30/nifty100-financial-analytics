"""
Auto Pros & Cons Rule Engine — ETL step 5.

Reads clean CSVs from data/clean/, applies deterministic financial rules to
generate human-readable pros and cons for every company, and writes
fact_pros_cons.csv to data/clean/.

Rules (section 7.2 of spec):

PROS:
  P1  D/E < 0.1                             → "Company is almost debt free."
  P2  3Y ROE > 20%                          → "Company has a good return on equity..."
  P3  Avg dividend payout > 30% for 5 yrs  → "Company has been maintaining a healthy dividend..."
  P4  10Y sales CAGR > 15%                 → "Strong long-term revenue growth..."
  P5  OPM improving for 3 consecutive yrs  → "Improving operating margins consistently..."
  P6  OCF > net_profit for 3 consec. yrs   → "Strong cash conversion..."
  P7  3Y profit CAGR > 15%                 → "Profit growth accelerated..."

CONS:
  C1  5Y sales CAGR < 10%                  → "Below-average sales growth..."
  C2  Latest borrowings > prev × 1.5       → "Borrowings have increased significantly..."
  C3  OPM declining for 3 consecutive yrs  → "Operating margins have been declining..."
  C4  D/E > 1.5                            → "Stock carries high debt..."
  C5  Net profit − OCF > 0.3 × net profit  → "Earnings quality concern..."
  C6  Interest coverage < 2               → "Low interest coverage ratio..."

Run:
    python etl/05_pros_cons.py
    python etl/05_pros_cons.py --load   # also loads into PostgreSQL
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import numpy as np

from config.settings import CLEAN_FILES, DATABASE_URL
from utils.logger import get_logger

logger = get_logger(__name__)

_RECENT_YEARS = 5   # years considered for dividend consistency
_CONSEC_YEARS = 3   # consecutive years required for trend rules


# ── Data helpers ──────────────────────────────────────────────────────────────

def _load(name: str) -> pd.DataFrame:
    path = CLEAN_FILES[name]
    if not path.exists():
        logger.warning("  %s not found — returning empty frame.", path.name)
        return pd.DataFrame()
    return pd.read_csv(path)


def _non_ttm(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "is_ttm" not in df.columns:
        return df
    return df[df["is_ttm"].astype(str).str.lower() != "true"].copy()


def _latest_n_years(df: pd.DataFrame, n: int, id_col: str = "company_id") -> pd.DataFrame:
    """Return the most recent n non-TTM rows per company, sorted by fiscal_year desc."""
    df = _non_ttm(df).copy()
    df["fiscal_year"] = pd.to_numeric(df.get("fiscal_year", pd.Series()), errors="coerce")
    return (
        df.sort_values("fiscal_year", ascending=False)
        .groupby(id_col)
        .head(n)
        .reset_index(drop=True)
    )


# ── Individual rule evaluators ────────────────────────────────────────────────

def _rule_debt_free(bs_latest: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """P1: D/E < 0.1 → debt-free prose."""
    result: dict[str, list[tuple[str, str]]] = {}
    if bs_latest.empty or "debt_to_equity" not in bs_latest.columns:
        return result
    for _, row in bs_latest.iterrows():
        de = row.get("debt_to_equity")
        if pd.notna(de) and de < 0.1:
            result.setdefault(row["company_id"], []).append(
                ("pros", "Company is almost debt free.")
            )
    return result


def _rule_roe_track_record(ana: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """P2: 3Y ROE > 20%."""
    result: dict[str, list[tuple[str, str]]] = {}
    if ana.empty:
        return result
    sub = ana[
        (ana["metric_name"] == "roe") &
        (ana["period_label"].isin(["3Y", "TTM"]))
    ]
    for company_id, grp in sub.groupby("company_id"):
        val = grp["value_pct"].mean()
        if pd.notna(val) and val > 20:
            result.setdefault(company_id, []).append((
                "pros",
                f"Company has a good return on equity (ROE) track record: "
                f"3 Years ROE {val:.1f}%"
            ))
    return result


def _rule_dividend_consistency(pl: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """P3: Avg dividend payout > 30% over last 5 non-TTM years."""
    result: dict[str, list[tuple[str, str]]] = {}
    if pl.empty or "dividend_payout" not in pl.columns:
        return result
    recent = _latest_n_years(pl, _RECENT_YEARS)
    for company_id, grp in recent.groupby("company_id"):
        if len(grp) < _RECENT_YEARS:
            continue
        avg = grp["dividend_payout"].mean()
        if pd.notna(avg) and avg > 30:
            result.setdefault(company_id, []).append((
                "pros",
                f"Company has been maintaining a healthy dividend payout of {avg:.1f}%"
            ))
    return result


def _rule_sales_cagr_10y(ana: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """P4: 10Y sales CAGR > 15%."""
    result: dict[str, list[tuple[str, str]]] = {}
    if ana.empty:
        return result
    sub = ana[
        (ana["metric_name"] == "compounded_sales_growth") &
        (ana["period_label"] == "10Y")
    ]
    for _, row in sub.iterrows():
        val = row.get("value_pct")
        if pd.notna(val) and val > 15:
            result.setdefault(row["company_id"], []).append((
                "pros",
                f"Strong long-term revenue growth of {val:.1f}% CAGR over 10 years"
            ))
    return result


def _rule_opm_improving(pl: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """P5: OPM improved every year for 3 consecutive recent years."""
    result: dict[str, list[tuple[str, str]]] = {}
    if pl.empty or "opm_percentage" not in pl.columns:
        return result
    recent = _latest_n_years(pl, _CONSEC_YEARS + 1)
    for company_id, grp in recent.groupby("company_id"):
        grp = grp.sort_values("fiscal_year")
        opms = grp["opm_percentage"].dropna().tolist()
        if len(opms) >= _CONSEC_YEARS and all(
            opms[i] < opms[i + 1] for i in range(len(opms) - _CONSEC_YEARS, len(opms) - 1)
        ):
            result.setdefault(company_id, []).append((
                "pros",
                "Improving operating margins consistently for 3 years"
            ))
    return result


def _rule_cash_conversion(cf: pd.DataFrame, pl: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """P6: OCF > net_profit for 3 consecutive years."""
    result: dict[str, list[tuple[str, str]]] = {}
    if cf.empty or pl.empty:
        return result
    if "operating_activity" not in cf.columns or "net_profit" not in pl.columns:
        return result

    cf_r = _latest_n_years(cf, _CONSEC_YEARS)
    pl_r = _latest_n_years(pl, _CONSEC_YEARS)

    merged = cf_r.merge(
        pl_r[["company_id", "fiscal_year", "net_profit"]],
        on=["company_id", "fiscal_year"], how="inner"
    )
    for company_id, grp in merged.groupby("company_id"):
        if len(grp) < _CONSEC_YEARS:
            continue
        if all(grp["operating_activity"] > grp["net_profit"]):
            result.setdefault(company_id, []).append((
                "pros",
                "Strong cash conversion — OCF exceeds reported profits"
            ))
    return result


def _rule_profit_cagr_3y(ana: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """P7: 3Y profit CAGR > 15%."""
    result: dict[str, list[tuple[str, str]]] = {}
    if ana.empty:
        return result
    sub = ana[
        (ana["metric_name"] == "compounded_profit_growth") &
        (ana["period_label"] == "3Y")
    ]
    for _, row in sub.iterrows():
        val = row.get("value_pct")
        if pd.notna(val) and val > 15:
            result.setdefault(row["company_id"], []).append((
                "pros",
                f"Profit growth accelerated significantly at {val:.1f}% CAGR"
            ))
    return result


def _rule_low_sales_growth(ana: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """C1: 5Y sales CAGR < 10%."""
    result: dict[str, list[tuple[str, str]]] = {}
    if ana.empty:
        return result
    sub = ana[
        (ana["metric_name"] == "compounded_sales_growth") &
        (ana["period_label"] == "5Y")
    ]
    for _, row in sub.iterrows():
        val = row.get("value_pct")
        if pd.notna(val) and val < 10:
            result.setdefault(row["company_id"], []).append((
                "cons",
                "Below-average sales growth over past five years"
            ))
    return result


def _rule_borrowings_spike(bs: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """C2: Latest borrowings > previous year × 1.5."""
    result: dict[str, list[tuple[str, str]]] = {}
    if bs.empty or "borrowings" not in bs.columns:
        return result
    recent = _latest_n_years(bs, 2)
    for company_id, grp in recent.groupby("company_id"):
        if len(grp) < 2:
            continue
        grp = grp.sort_values("fiscal_year")
        prev_b, curr_b = grp["borrowings"].iloc[0], grp["borrowings"].iloc[1]
        if pd.notna(prev_b) and pd.notna(curr_b) and prev_b > 0 and curr_b > prev_b * 1.5:
            result.setdefault(company_id, []).append((
                "cons",
                "Borrowings have increased significantly in the recent year"
            ))
    return result


def _rule_opm_declining(pl: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """C3: OPM declining for 3 consecutive years."""
    result: dict[str, list[tuple[str, str]]] = {}
    if pl.empty or "opm_percentage" not in pl.columns:
        return result
    recent = _latest_n_years(pl, _CONSEC_YEARS + 1)
    for company_id, grp in recent.groupby("company_id"):
        grp = grp.sort_values("fiscal_year")
        opms = grp["opm_percentage"].dropna().tolist()
        if len(opms) >= _CONSEC_YEARS and all(
            opms[i] > opms[i + 1] for i in range(len(opms) - _CONSEC_YEARS, len(opms) - 1)
        ):
            result.setdefault(company_id, []).append((
                "cons",
                "Operating margins have been declining for three consecutive years"
            ))
    return result


def _rule_high_debt(bs_latest: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """C4: D/E > 1.5."""
    result: dict[str, list[tuple[str, str]]] = {}
    if bs_latest.empty or "debt_to_equity" not in bs_latest.columns:
        return result
    for _, row in bs_latest.iterrows():
        de = row.get("debt_to_equity")
        if pd.notna(de) and de > 1.5:
            result.setdefault(row["company_id"], []).append((
                "cons",
                "Stock carries high debt — leverage levels require monitoring"
            ))
    return result


def _rule_earnings_quality(cf: pd.DataFrame, pl: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """C5: net_profit − OCF > 0.3 × net_profit (earnings ahead of cash)."""
    result: dict[str, list[tuple[str, str]]] = {}
    if cf.empty or pl.empty:
        return result
    cf_l = _latest_n_years(cf, 1)
    pl_l = _latest_n_years(pl, 1)
    merged = cf_l.merge(
        pl_l[["company_id", "fiscal_year", "net_profit"]],
        on=["company_id", "fiscal_year"], how="inner"
    )
    for _, row in merged.iterrows():
        np_ = row.get("net_profit")
        ocf = row.get("operating_activity")
        if pd.notna(np_) and pd.notna(ocf) and np_ > 0:
            if (np_ - ocf) > 0.3 * np_:
                result.setdefault(row["company_id"], []).append((
                    "cons",
                    "Earnings quality concern — reported profits exceed actual cash generation"
                ))
    return result


def _rule_interest_coverage(pl: pd.DataFrame) -> dict[str, list[tuple[str, str]]]:
    """C6: Interest coverage < 2."""
    result: dict[str, list[tuple[str, str]]] = {}
    if pl.empty:
        return result
    if "interest_coverage" not in pl.columns and not (
        "operating_profit" in pl.columns and "interest" in pl.columns
    ):
        return result
    recent = _latest_n_years(pl, 1)
    for _, row in recent.iterrows():
        if "interest_coverage" in recent.columns:
            ic = row.get("interest_coverage")
        else:
            op = row.get("operating_profit", np.nan)
            interest = row.get("interest", np.nan)
            ic = op / interest if (pd.notna(interest) and interest > 0) else np.nan
        if pd.notna(ic) and 0 < ic < 2:
            result.setdefault(row["company_id"], []).append((
                "cons",
                "Low interest coverage ratio — debt repayment risk"
            ))
    return result


# ── Merge helper ──────────────────────────────────────────────────────────────

def _merge_results(results: list[dict]) -> pd.DataFrame:
    rows = []
    for rule_result in results:
        for company_id, entries in rule_result.items():
            for entry_type, description in entries:
                rows.append({
                    "company_id":  company_id,
                    "entry_type":  entry_type,
                    "description": description,
                })
    if not rows:
        return pd.DataFrame(columns=["company_id", "entry_type", "description"])
    df = pd.DataFrame(rows).drop_duplicates(subset=["company_id", "description"])
    return df.sort_values(["company_id", "entry_type"]).reset_index(drop=True)


# ── Orchestrator ──────────────────────────────────────────────────────────────

def compute_pros_cons() -> pd.DataFrame:
    logger.info("=== PROS/CONS GENERATION START ===")

    pl  = _load("fact_profit_loss")
    bs  = _load("fact_balance_sheet")
    cf  = _load("fact_cash_flow")
    ana = _load("fact_analysis")

    bs_latest = (
        _non_ttm(bs)
        .sort_values("fiscal_year")
        .groupby("company_id")
        .last()
        .reset_index()
        if not bs.empty else pd.DataFrame()
    )

    rules = [
        _rule_debt_free(bs_latest),
        _rule_roe_track_record(ana),
        _rule_dividend_consistency(pl),
        _rule_sales_cagr_10y(ana),
        _rule_opm_improving(pl),
        _rule_cash_conversion(cf, pl),
        _rule_profit_cagr_3y(ana),
        _rule_low_sales_growth(ana),
        _rule_borrowings_spike(bs),
        _rule_opm_declining(pl),
        _rule_high_debt(bs_latest),
        _rule_earnings_quality(cf, pl),
        _rule_interest_coverage(pl),
    ]

    result = _merge_results(rules)
    pros = (result["entry_type"] == "pros").sum()
    cons = (result["entry_type"] == "cons").sum()
    logger.info(
        "Generated %d entries (%d pros, %d cons) for %d companies.",
        len(result), pros, cons, result["company_id"].nunique()
    )
    logger.info("=== PROS/CONS GENERATION COMPLETE ===")
    return result


def save_pros_cons(df: pd.DataFrame) -> None:
    out_path = CLEAN_FILES["fact_pros_cons"]
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    logger.info("Pros/cons saved → %s (%d rows)", out_path.name, len(df))


def load_pros_cons_to_db(df: pd.DataFrame) -> None:
    from sqlalchemy import create_engine, MetaData, text
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)

    meta = MetaData()
    meta.reflect(bind=engine, only=["fact_pros_cons"])
    table = meta.tables["fact_pros_cons"]

    db_cols = {c.name for c in table.columns}
    df_to_load = df[[c for c in df.columns if c in db_cols]].copy()
    records = df_to_load.replace({np.nan: None}).to_dict(orient="records")
    company_ids = df["company_id"].dropna().unique().tolist()

    with engine.begin() as conn:
        if company_ids:
            conn.execute(table.delete().where(table.c["company_id"].in_(company_ids)))
        for i in range(0, len(records), 500):
            chunk = records[i : i + 500]
            if chunk:
                conn.execute(table.insert().values(chunk))

    logger.info("Pros/cons loaded into PostgreSQL (%d rows).", len(records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate auto pros/cons for all Nifty 100 companies."
    )
    parser.add_argument(
        "--load",
        action="store_true",
        help="Load generated pros/cons into PostgreSQL after scoring.",
    )
    args = parser.parse_args()

    result = compute_pros_cons()
    save_pros_cons(result)

    if args.load:
        load_pros_cons_to_db(result)
        logger.info("Pros/cons loaded into PostgreSQL.")
