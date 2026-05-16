"""
ML Scoring pipeline — ETL step 4.

Reads the clean CSVs from data/clean/, computes a multi-dimensional health
score for every company using rule-based scoring with percentile normalisation,
and writes fact_ml_scores.csv to data/clean/.

Scoring dimensions (each 0–100, higher is better):
    profitability_score — ROCE, ROE, net profit margin         (weight 25%)
    growth_score        — 3Y/5Y compounded sales & profit CAGR (weight 20%)
    leverage_score      — debt-to-equity (lower D/E → higher)  (weight 20%)
    cashflow_score      — FCF consistency and cash conversion   (weight 15%)
    dividend_score      — dividend payout %                     (weight 10%)
    trend_score         — revenue growth trajectory slope       (weight 10%)

overall_score = weighted average of the six dimension scores

Health labels:
    85–100 → EXCELLENT  (#2ECC71)
    70–84  → GOOD       (#82E0AA)
    50–69  → AVERAGE    (#F7DC6F)
    35–49  → WEAK       (#F0A500)
    0–34   → POOR       (#E74C3C)

Run:
    python etl/04_ml_score.py
    python etl/04_ml_score.py --load      # also loads scores into PostgreSQL
"""

import argparse
import sys
from datetime import timezone, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
from scipy import stats

from config.settings import CLEAN_FILES, DATABASE_URL
from utils.logger import get_logger

logger = get_logger(__name__)

# ── Scoring weights (must sum to 1.0) ─────────────────────────────────────────
WEIGHTS = {
    "profitability_score": 0.25,
    "growth_score":        0.20,
    "leverage_score":      0.20,
    "cashflow_score":      0.15,
    "dividend_score":      0.10,
    "trend_score":         0.10,
}

# ── Health label bands ────────────────────────────────────────────────────────
HEALTH_BANDS = [
    (85.0, "EXCELLENT"),
    (70.0, "GOOD"),
    (50.0, "AVERAGE"),
    (35.0, "WEAK"),
    (0.0,  "POOR"),
]


# ── Helper: percentile rank → 0–100 score ────────────────────────────────────

def _percentile_score(series: pd.Series, higher_is_better: bool = True) -> pd.Series:
    """
    Convert a raw metric series to a 0–100 percentile-rank score.
    NaN values stay NaN (scored as 50 during aggregation).
    """
    ranks = series.rank(pct=True, na_option="keep") * 100
    if not higher_is_better:
        ranks = 100 - ranks
    return ranks.clip(0, 100)


def _winsorise(series: pd.Series, lower: float = 1.0, upper: float = 99.0) -> pd.Series:
    """Clip to percentile bounds to reduce outlier distortion."""
    lo = series.quantile(lower / 100)
    hi = series.quantile(upper / 100)
    return series.clip(lo, hi)


# ── Data loaders ──────────────────────────────────────────────────────────────

def _load(name: str) -> pd.DataFrame:
    path = CLEAN_FILES[name]
    if not path.exists():
        logger.warning("  %s not found — returning empty frame.", path.name)
        return pd.DataFrame()
    return pd.read_csv(path)


def _latest_year(df: pd.DataFrame, id_col: str = "company_id") -> pd.DataFrame:
    """Keep only the most recent non-TTM row per company."""
    if df.empty:
        return df
    non_ttm = df[df["is_ttm"].astype(str).str.lower() != "true"].copy()
    if non_ttm.empty:
        return df.sort_values("fiscal_year").groupby(id_col).last().reset_index()
    return non_ttm.sort_values("fiscal_year").groupby(id_col).last().reset_index()


# ── Dimension scorers ─────────────────────────────────────────────────────────

def score_profitability(comp: pd.DataFrame, pl_latest: pd.DataFrame, bs_latest: pd.DataFrame) -> pd.Series:
    """
    Profitability score based on ROCE, ROE (from dim_company) and
    net_profit_margin_pct (from fact_profit_loss).
    """
    base = comp[["symbol"]].copy()
    base = base.merge(
        comp[["symbol", "roce_pct", "roe_pct"]],
        on="symbol", how="left"
    )
    if not pl_latest.empty and "net_profit_margin_pct" in pl_latest.columns:
        base = base.merge(
            pl_latest[["company_id", "net_profit_margin_pct"]].rename(
                columns={"company_id": "symbol"}
            ),
            on="symbol", how="left"
        )
    else:
        base["net_profit_margin_pct"] = np.nan

    # Winsorise to reduce extreme outliers
    for col in ["roce_pct", "roe_pct", "net_profit_margin_pct"]:
        if col in base.columns and base[col].notna().sum() > 5:
            base[col] = _winsorise(base[col])

    score = (
        _percentile_score(base["roce_pct"])             * 0.40 +
        _percentile_score(base["roe_pct"])              * 0.35 +
        _percentile_score(base["net_profit_margin_pct"]) * 0.25
    )
    return score.fillna(50).clip(0, 100).rename("profitability_score").set_axis(base["symbol"])


def score_growth(ana: pd.DataFrame, comp: pd.DataFrame) -> pd.Series:
    """
    Growth score based on 3Y and 5Y compounded sales and profit CAGR.
    Falls back to TTM if 3Y/5Y not available.
    """
    symbols = comp["symbol"].tolist()
    result  = pd.Series(50.0, index=symbols, name="growth_score")

    if ana.empty:
        return result

    def _get_metric(metric: str, periods: list[str]) -> pd.Series:
        sub = ana[ana["metric_name"] == metric].copy()
        sub = sub[sub["period_label"].isin(periods)]
        if sub.empty:
            return pd.Series(dtype=float)
        return sub.groupby("company_id")["value_pct"].mean()

    sales_3y5y  = _get_metric("compounded_sales_growth",  ["3Y", "5Y"])
    profit_3y5y = _get_metric("compounded_profit_growth", ["3Y", "5Y"])
    roe_3y5y    = _get_metric("roe_percentage",            ["3Y", "5Y", "TTM"])

    scores = []
    weights = []

    for series, w in [(sales_3y5y, 0.45), (profit_3y5y, 0.40), (roe_3y5y, 0.15)]:
        if not series.empty:
            s = _percentile_score(_winsorise(series))
            scores.append(s * w)
            weights.append(w)

    if not scores:
        return result

    combined = sum(scores) / sum(weights)
    combined = combined.reindex(symbols).fillna(50).clip(0, 100)
    return combined.rename("growth_score")


def score_leverage(bs_latest: pd.DataFrame, comp: pd.DataFrame) -> pd.Series:
    """
    Leverage score: lower debt-to-equity → better score.
    D/E = 0 scores 100; D/E ≥ 5 scores near 0.
    """
    symbols = comp["symbol"].tolist()
    default  = pd.Series(50.0, index=symbols, name="leverage_score")

    if bs_latest.empty or "debt_to_equity" not in bs_latest.columns:
        return default

    de = bs_latest.set_index("company_id")["debt_to_equity"].reindex(symbols)
    # Special case: financial companies (banks/NBFC/Insurance) with high leverage
    # are scored on a different scale — their D/E is structurally high
    de_ws = _winsorise(de.dropna())
    score = _percentile_score(de_ws, higher_is_better=False)
    return score.reindex(symbols).fillna(50).clip(0, 100).rename("leverage_score")


def score_cashflow(cf: pd.DataFrame, pl: pd.DataFrame, comp: pd.DataFrame) -> pd.Series:
    """
    Cashflow score: consistency of positive free cash flow across years,
    and magnitude of FCF relative to net profit.
    """
    symbols = comp["symbol"].tolist()
    default  = pd.Series(50.0, index=symbols, name="cashflow_score")

    if cf.empty or "free_cash_flow" not in cf.columns:
        return default

    # Metric 1: % of years with positive FCF
    non_ttm = cf[cf["is_ttm"].astype(str).str.lower() != "true"].copy()
    if non_ttm.empty:
        return default

    fcf_positive_pct = (
        non_ttm.groupby("company_id")["free_cash_flow"]
        .apply(lambda x: (x > 0).mean() * 100)
    )

    # Metric 2: average FCF as % of net profit (cash conversion)
    if not pl.empty and "cash_conversion_ratio" in cf.columns:
        avg_ccr = non_ttm.groupby("company_id")["cash_conversion_ratio"].mean()
        avg_ccr = avg_ccr.clip(-2, 3)  # Extreme values are outliers
        score = (
            _percentile_score(fcf_positive_pct) * 0.60 +
            _percentile_score(avg_ccr)          * 0.40
        )
    else:
        score = _percentile_score(fcf_positive_pct)

    return score.reindex(symbols).fillna(50).clip(0, 100).rename("cashflow_score")


def score_dividend(pl: pd.DataFrame, comp: pd.DataFrame) -> pd.Series:
    """
    Dividend score based on average dividend payout % over recent years.
    """
    symbols = comp["symbol"].tolist()
    default  = pd.Series(50.0, index=symbols, name="dividend_score")

    if pl.empty or "dividend_payout" not in pl.columns:
        return default

    non_ttm = pl[pl["is_ttm"].astype(str).str.lower() != "true"].copy()
    avg_div = non_ttm.groupby("company_id")["dividend_payout"].mean()
    score   = _percentile_score(_winsorise(avg_div.clip(lower=0)))
    return score.reindex(symbols).fillna(50).clip(0, 100).rename("dividend_score")


def score_trend(pl: pd.DataFrame, comp: pd.DataFrame) -> pd.Series:
    """
    Trend score: linear regression slope of annual revenue over last 5 years,
    normalised across all companies.
    """
    symbols = comp["symbol"].tolist()
    default  = pd.Series(50.0, index=symbols, name="trend_score")

    if pl.empty or "sales" not in pl.columns or "fiscal_year" not in pl.columns:
        return default

    non_ttm = pl[pl["is_ttm"].astype(str).str.lower() != "true"].copy()
    non_ttm = non_ttm.dropna(subset=["fiscal_year", "sales"])
    non_ttm["fiscal_year"] = pd.to_numeric(non_ttm["fiscal_year"], errors="coerce")

    slopes = {}
    for company_id, grp in non_ttm.groupby("company_id"):
        recent = grp.nlargest(5, "fiscal_year").dropna(subset=["sales"])
        if len(recent) < 3:
            continue
        x = recent["fiscal_year"].values.astype(float)
        y = recent["sales"].values.astype(float)
        if len(set(x)) < 2:
            continue
        slope, _, _, _, _ = stats.linregress(x, y)
        slopes[company_id] = slope

    slope_series = pd.Series(slopes)
    score        = _percentile_score(_winsorise(slope_series))
    return score.reindex(symbols).fillna(50).clip(0, 100).rename("trend_score")


# ── Health label mapper ───────────────────────────────────────────────────────

def assign_health_label(score: float) -> str:
    if pd.isna(score):
        return "AVERAGE"
    for threshold, label in HEALTH_BANDS:
        if score >= threshold:
            return label
    return "POOR"


# ── Orchestrator ──────────────────────────────────────────────────────────────

def compute_scores() -> pd.DataFrame:
    """
    Compute ML scores for all companies and return the fact_ml_scores DataFrame.
    """
    logger.info("=== ML SCORING START ===")

    comp       = _load("dim_company")
    pl         = _load("fact_profit_loss")
    bs         = _load("fact_balance_sheet")
    cf         = _load("fact_cash_flow")
    ana        = _load("fact_analysis")

    if comp.empty:
        raise RuntimeError("dim_company.csv not found — run 02_transform.py first.")

    pl_latest  = _latest_year(pl)  if not pl.empty  else pd.DataFrame()
    bs_latest  = _latest_year(bs)  if not bs.empty  else pd.DataFrame()

    logger.info("Scoring %d companies …", len(comp))

    scores = pd.DataFrame({"company_id": comp["symbol"].values})

    scores["profitability_score"] = score_profitability(comp, pl_latest, bs_latest).values
    scores["growth_score"]        = score_growth(ana, comp).values
    scores["leverage_score"]      = score_leverage(bs_latest, comp).values
    scores["cashflow_score"]      = score_cashflow(cf, pl, comp).values
    scores["dividend_score"]      = score_dividend(pl, comp).values
    scores["trend_score"]         = score_trend(pl, comp).values

    # Weighted overall score
    scores["overall_score"] = sum(
        scores[dim] * weight for dim, weight in WEIGHTS.items()
    ).clip(0, 100)

    scores["health_label"] = scores["overall_score"].apply(assign_health_label)
    scores["computed_at"]  = datetime.now(tz=timezone.utc).isoformat()

    # Round to 2 decimal places for readability
    numeric_cols = [c for c in scores.columns if c.endswith("_score")]
    scores[numeric_cols] = scores[numeric_cols].round(2)

    logger.info("Score distribution:")
    label_counts = scores["health_label"].value_counts()
    for label, count in label_counts.items():
        logger.info("  %-12s : %d companies", label, count)

    logger.info("=== ML SCORING COMPLETE ===")
    return scores


def save_scores(scores: pd.DataFrame) -> None:
    out_path = CLEAN_FILES["fact_ml_scores"]
    scores.to_csv(out_path, index=False, encoding="utf-8-sig")
    logger.info("Scores saved → %s (%d rows)", out_path.name, len(scores))


def load_scores_to_db(scores: pd.DataFrame) -> None:
    """Load ML scores into PostgreSQL."""
    from sqlalchemy import create_engine, MetaData
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)

    meta = MetaData()
    meta.reflect(bind=engine, only=["fact_ml_scores"])
    table = meta.tables["fact_ml_scores"]

    db_cols = {c.name for c in table.columns}
    df_to_load = scores[[c for c in scores.columns if c in db_cols]].copy()
    records = df_to_load.replace({np.nan: None}).to_dict(orient="records")

    with engine.begin() as conn:
        conn.execute(table.delete())
        for i in range(0, len(records), 500):
            chunk = records[i : i + 500]
            if chunk:
                conn.execute(table.insert().values(chunk))

    logger.info("ML scores loaded into PostgreSQL (%d rows).", len(records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compute ML health scores for all Nifty 100 companies.")
    parser.add_argument(
        "--load",
        action="store_true",
        help="Load computed scores directly into PostgreSQL after scoring.",
    )
    args = parser.parse_args()

    scores = compute_scores()
    save_scores(scores)

    if args.load:
        import subprocess
        loader_path = Path(__file__).resolve().parent / "03_load.py"
        result = subprocess.run([sys.executable, str(loader_path)], capture_output=True, text=True, encoding="utf-8")
        if result.stdout:
            logger.info(result.stdout.strip())
        if result.returncode != 0:
            logger.error(result.stderr)
        else:
            logger.info("Scores loaded into PostgreSQL via 03_load.py.")
