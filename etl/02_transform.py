"""
Transform stage — ETL step 2.

Reads the raw CSVs produced by 01_extract.py, applies cleaning and
normalisation, computes derived financial metrics, and writes clean CSVs
to data/clean/ ready for database loading.

Output tables (written to data/clean/):
    dim_company       — company master dimension with sector/sub_sector
    dim_year          — fiscal-year dimension with surrogate keys
    dim_sector        — sector dimension
    fact_profit_loss  — P&L fact table with computed margin + return metrics
    fact_balance_sheet— balance-sheet fact table with leverage + equity metrics
    fact_cash_flow    — cash-flow fact table with FCF + cash conversion
    fact_analysis     — CAGR / ROE analysis in long format
    fact_pros_cons    — pros & cons in long format
    fact_documents    — annual report document links

Run:
    python etl/02_transform.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import numpy as np

from config.settings import (
    CLEAN_DATA_DIR, CLEAN_FILES, RAW_CSV_FILES, SECTOR_MAPPING_FILE
)
from utils.cleaners import (
    clean_dataframe,
    coerce_numeric_columns,
    melt_and_parse_analysis,
    melt_pros_cons,
    safe_divide,
)
from utils.logger import get_logger
from utils.year_parser import parse_year_series

logger = get_logger(__name__)

CLEAN_DATA_DIR.mkdir(parents=True, exist_ok=True)

# ── Column lists for numeric coercion ─────────────────────────────────────────
_PL_NUMERIC: list[str] = [
    "sales", "expenses", "operating_profit", "opm_percentage",
    "other_income", "interest", "depreciation",
    "profit_before_tax", "tax_percentage", "net_profit",
    "eps", "dividend_payout",
]
_BS_NUMERIC: list[str] = [
    "equity_capital", "reserves", "borrowings", "other_liabilities",
    "total_liabilities", "fixed_assets", "cwip",
    "investments", "other_asset", "total_assets",
]
_CF_NUMERIC: list[str] = [
    "operating_activity", "investing_activity",
    "financing_activity", "net_cash_flow",
]


# ── Internal helpers ──────────────────────────────────────────────────────────

def _read_raw_csv(name: str) -> pd.DataFrame:
    path = RAW_CSV_FILES[name]
    if not path.exists():
        raise FileNotFoundError(
            f"Raw CSV not found: {path}\n"
            "Run 01_extract.py before 02_transform.py."
        )
    return pd.read_csv(path, dtype=str)


def _attach_year_columns(df: pd.DataFrame, year_col: str = "year") -> pd.DataFrame:
    parsed = parse_year_series(df[year_col])
    df = df.drop(columns=[year_col])
    return pd.concat([df, parsed], axis=1)


def _save_clean(name: str, df: pd.DataFrame) -> None:
    path = CLEAN_FILES[name]
    df.to_csv(path, index=False, encoding="utf-8-sig")
    logger.info("  saved  -> %-35s (%d rows)", path.name, len(df))


# ── Dimension transforms ──────────────────────────────────────────────────────

def build_dim_sector(sector_map: pd.DataFrame) -> pd.DataFrame:
    """Build dim_sector from unique sector names in the mapping file."""
    sectors = (
        sector_map[["sector"]]
        .drop_duplicates()
        .sort_values("sector")
        .reset_index(drop=True)
    )
    sectors.insert(0, "sector_id", range(1, len(sectors) + 1))
    sectors = sectors.rename(columns={"sector": "sector_name"})
    sectors["sector_code"] = sectors["sector_name"].str.upper().str.replace(
        r"[^A-Z0-9]", "", regex=True
    ).str[:20]
    sectors["description"] = None
    logger.info("dim_sector: %d sectors", len(sectors))
    return sectors


def transform_companies(raw: pd.DataFrame, sector_map: pd.DataFrame) -> pd.DataFrame:
    """
    Build dim_company from the raw companies dataset, enriched with sector data.
    """
    df = clean_dataframe(raw.copy())
    df = df.rename(columns={"id": "symbol"})

    numeric_cols = ["face_value", "book_value", "roce_percentage", "roe_percentage"]
    df = coerce_numeric_columns(df, numeric_cols)
    df = df.rename(columns={
        "roce_percentage": "roce_pct",
        "roe_percentage":  "roe_pct",
    })

    drop_cols = [c for c in ("company_logo", "chart_link") if c in df.columns]
    df = df.drop(columns=drop_cols)

    # Attach sector/sub_sector from mapping file
    df = df.merge(sector_map[["symbol", "sector", "sub_sector"]], on="symbol", how="left")

    df = df.drop_duplicates(subset=["symbol"]).reset_index(drop=True)
    logger.info("dim_company: %d companies (%d with sector)",
                len(df), df["sector"].notna().sum())
    return df


def build_dim_year(all_year_rows: pd.DataFrame) -> pd.DataFrame:
    """Construct dim_year from the union of all year rows seen across fact tables."""
    dim = (
        all_year_rows
        .drop_duplicates(subset=["year_label"])
        .sort_values(["is_ttm", "fiscal_year"], ascending=[True, True], na_position="last")
        .reset_index(drop=True)
    )
    dim.insert(0, "year_id", range(1, len(dim) + 1))
    dim["sort_order"] = range(1, len(dim) + 1)
    dim["is_half_year"] = False
    dim["quarter"] = None
    # Indian fiscal year ends March 31. Used by Power BI DATEADD functions.
    dim["year_date"] = dim["fiscal_year"].apply(
        lambda y: f"{int(y)}-03-31" if pd.notna(y) else None
    )
    logger.info("dim_year: %d periods", len(dim))
    return dim


# ── Fact transforms ───────────────────────────────────────────────────────────

def transform_profit_loss(raw: pd.DataFrame, bs_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """
    Clean P&L data and compute derived margin and return metrics.

    Computed columns:
        net_profit_margin_pct = (net_profit / sales) * 100
        expense_ratio_pct     = (expenses   / sales) * 100
        interest_coverage     = operating_profit / interest
        asset_turnover        = sales / total_assets  (requires balance sheet)
        return_on_assets      = (net_profit / total_assets) * 100
    """
    df = clean_dataframe(raw.copy())
    df = _attach_year_columns(df)
    df = coerce_numeric_columns(df, _PL_NUMERIC)

    df["net_profit_margin_pct"] = safe_divide(df["net_profit"],       df["sales"]) * 100
    df["expense_ratio_pct"]     = safe_divide(df["expenses"],         df["sales"]) * 100
    df["interest_coverage"]     = safe_divide(df["operating_profit"], df["interest"])

    # asset_turnover and return_on_assets need total_assets from balance sheet
    if bs_df is not None:
        merge_key = ["company_id", "year_label"]
        bs_sub = bs_df[merge_key + ["total_assets"]].copy()
        df = df.merge(bs_sub, on=merge_key, how="left", suffixes=("", "_bs"))
        df["asset_turnover"]  = safe_divide(df["sales"],       df["total_assets"])
        df["return_on_assets"] = safe_divide(df["net_profit"], df["total_assets"]) * 100
        df = df.drop(columns=["total_assets"], errors="ignore")
    else:
        df["asset_turnover"]   = np.nan
        df["return_on_assets"] = np.nan

    df = df.drop(columns=["id"], errors="ignore")
    logger.info("fact_profit_loss: %d rows", len(df))
    return df


def transform_balance_sheet(raw: pd.DataFrame) -> pd.DataFrame:
    """
    Clean balance-sheet data and compute leverage and equity metrics.

    Computed columns:
        debt_to_equity       = borrowings / (equity_capital + reserves)
        equity_ratio         = (equity_capital + reserves) / total_assets
        book_value_per_share = (equity_capital + reserves) / (equity_capital / face_value)
                               — approximated as (equity + reserves) / shares outstanding
                               where shares_outstanding ≈ equity_capital * 10^7 / face_value
                               (equity_capital in Crores, face_value in ₹)
    """
    df = clean_dataframe(raw.copy())
    df = _attach_year_columns(df)
    df = coerce_numeric_columns(df, _BS_NUMERIC)

    equity = df["equity_capital"].add(df["reserves"].fillna(0), fill_value=0)
    df["debt_to_equity"] = safe_divide(df["borrowings"], equity)
    df["equity_ratio"]   = safe_divide(equity, df["total_assets"])

    # shares_outstanding (in Crores) = equity_capital_crores * 1e7 / face_value
    # book value per share = (equity + reserves) * 1e7 / shares_outstanding
    # Simplifies to: (equity + reserves) * face_value / equity_capital
    # We don't have face_value here, so BVPS is left as equity_per_crore_of_capital
    # A more practical proxy: (equity_capital + reserves) / equity_capital * face_value
    # Since face_value isn't in the balance sheet table, we store equity per unit
    df["book_value_per_share"] = np.nan  # Populated by ML scorer using dim_company.face_value

    df = df.drop(columns=["id"], errors="ignore")
    logger.info("fact_balance_sheet: %d rows", len(df))
    return df


def transform_cash_flow(raw: pd.DataFrame, pl_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """
    Clean cash-flow data and compute free cash flow and cash conversion.

    Computed columns:
        free_cash_flow        = operating_activity + investing_activity
        cash_conversion_ratio = operating_activity / net_profit
    """
    df = clean_dataframe(raw.copy())
    df = _attach_year_columns(df)
    df = coerce_numeric_columns(df, _CF_NUMERIC)

    df["free_cash_flow"] = df["operating_activity"].add(
        df["investing_activity"].fillna(0), fill_value=0
    )

    # cash_conversion_ratio = operating_activity / net_profit
    if pl_df is not None:
        merge_key = ["company_id", "year_label"]
        pl_sub = pl_df[merge_key + ["net_profit"]].copy()
        df = df.merge(pl_sub, on=merge_key, how="left", suffixes=("", "_pl"))
        df["cash_conversion_ratio"] = safe_divide(df["operating_activity"], df["net_profit"])
        df = df.drop(columns=["net_profit"], errors="ignore")
    else:
        df["cash_conversion_ratio"] = np.nan

    df = df.drop(columns=["id"], errors="ignore")
    logger.info("fact_cash_flow: %d rows", len(df))
    return df


def transform_analysis(raw: pd.DataFrame) -> pd.DataFrame:
    """Convert the wide-format analysis table into a tidy long-format fact table."""
    df = clean_dataframe(raw.copy())
    df = df.drop(columns=["id"], errors="ignore")
    result = melt_and_parse_analysis(df)
    logger.info("fact_analysis: %d rows", len(result))
    return result


def transform_pros_cons(raw: pd.DataFrame) -> pd.DataFrame:
    """Convert the wide pros/cons table into a long-format fact table."""
    df = clean_dataframe(raw.copy())
    df = df.drop(columns=["id"], errors="ignore")
    result = melt_pros_cons(df)
    logger.info("fact_pros_cons: %d rows", len(result))
    return result


def transform_documents(raw: pd.DataFrame) -> pd.DataFrame:
    """Clean the annual-report documents table."""
    df = clean_dataframe(raw.copy())
    df = df.drop(columns=["id"], errors="ignore")
    df = df.rename(columns={
        "Year":          "fiscal_year",
        "Annual_Report": "annual_report_url",
    })
    df["fiscal_year"] = pd.to_numeric(df["fiscal_year"], errors="coerce").astype("Int64")
    df = df.dropna(subset=["company_id"])
    logger.info("fact_documents: %d rows", len(df))
    return df


# ── Surrogate-key attachment ──────────────────────────────────────────────────

def _attach_year_id(df: pd.DataFrame, year_key: pd.DataFrame) -> pd.DataFrame:
    return df.merge(year_key[["year_id", "year_label"]], on="year_label", how="left")


# ── Orchestrator ──────────────────────────────────────────────────────────────

def transform_all() -> dict[str, pd.DataFrame]:
    """
    Run all transform steps in dependency order and save clean CSVs.

    Execution order:
        1.  Load sector mapping.
        2.  Transform each raw dataset independently.
        3.  Cross-join P&L + balance sheet for asset-based ratios.
        4.  Build dim_year and dim_sector from collected data.
        5.  Attach year_id surrogate key to each temporal fact table.
        6.  Save all clean DataFrames to data/clean/.
    """
    logger.info("=== TRANSFORM START ===")

    # ── Step 1: load sector mapping ───────────────────────────────────────────
    if SECTOR_MAPPING_FILE.exists():
        sector_map = pd.read_csv(SECTOR_MAPPING_FILE, dtype=str)
        logger.info("Sector mapping: %d entries", len(sector_map))
    else:
        logger.warning("Sector mapping file not found — companies will have no sector.")
        sector_map = pd.DataFrame(columns=["symbol", "sector", "sub_sector"])

    # ── Step 2: raw transforms (order matters for cross-joins) ────────────────
    bs  = transform_balance_sheet(_read_raw_csv("balance_sheet"))
    pl  = transform_profit_loss(_read_raw_csv("profit_loss"), bs_df=bs)
    cf  = transform_cash_flow(_read_raw_csv("cash_flow"), pl_df=pl)
    comp = transform_companies(_read_raw_csv("companies"), sector_map)
    ana  = transform_analysis(_read_raw_csv("analysis"))
    pc   = transform_pros_cons(_read_raw_csv("pros_cons"))
    docs = transform_documents(_read_raw_csv("documents"))

    # ── Step 3: build dim_year ────────────────────────────────────────────────
    year_col_frames = [
        df[["fiscal_year", "year_label", "is_ttm"]]
        for df in (pl, bs, cf)
    ]
    dim_yr = build_dim_year(pd.concat(year_col_frames, ignore_index=True))

    # ── Step 4: build dim_sector ──────────────────────────────────────────────
    dim_sec = build_dim_sector(sector_map)

    # ── Step 5: attach year_id surrogate key ──────────────────────────────────
    pl  = _attach_year_id(pl,  dim_yr)
    bs  = _attach_year_id(bs,  dim_yr)
    cf  = _attach_year_id(cf,  dim_yr)

    # ── Step 6: persist clean CSVs ────────────────────────────────────────────
    clean: dict[str, pd.DataFrame] = {
        "dim_company":        comp,
        "dim_year":           dim_yr,
        "dim_sector":         dim_sec,
        "fact_profit_loss":   pl,
        "fact_balance_sheet": bs,
        "fact_cash_flow":     cf,
        "fact_analysis":      ana,
        "fact_pros_cons":     pc,
        "fact_documents":     docs,
    }

    logger.info("--- Saving clean datasets ---")
    for name, df in clean.items():
        _save_clean(name, df)

    logger.info(
        "=== TRANSFORM COMPLETE — %d datasets written to data/clean/ ===",
        len(clean),
    )
    return clean


if __name__ == "__main__":
    transform_all()
