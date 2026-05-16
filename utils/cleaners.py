"""
Data-cleaning helpers shared across all transform steps.

Functions here are intentionally stateless so they can be composed freely
inside any transform function without side effects.
"""

import re
from typing import Optional

import numpy as np
import pandas as pd

# ── Null normalisation ─────────────────────────────────────────────────────────

# Every variant of "no value" found in the Bluestock Fintech exports.
_NULL_STRINGS: frozenset[str] = frozenset({
    "null", "Null", "NULL",
    "none", "None", "NONE",
    "na", "NA", "N/A", "n/a",
    "-", "--", "nan", "NaN",
    "",
})


def normalize_nulls(df: pd.DataFrame) -> pd.DataFrame:
    """Replace all known null-string representations with pd.NA."""
    return df.replace(to_replace=list(_NULL_STRINGS), value=pd.NA)


def strip_whitespace(df: pd.DataFrame) -> pd.DataFrame:
    """Strip leading/trailing whitespace from every string column."""
    str_cols = df.select_dtypes(include="object").columns
    df[str_cols] = df[str_cols].apply(lambda s: s.str.strip())
    return df


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply the standard cleaning sequence to a raw DataFrame:
      1. Strip whitespace from all string columns.
      2. Normalise null representations to pd.NA.

    This is the first operation every transform function should call.
    """
    df = strip_whitespace(df)
    df = normalize_nulls(df)
    return df


# ── Numeric coercion ───────────────────────────────────────────────────────────

def coerce_numeric_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """
    Coerce the specified columns to float64.

    Non-numeric strings become NaN (errors="coerce").  Only columns that
    actually exist in the DataFrame are processed — missing column names
    are silently skipped so the function is safe even when the schema
    changes between data refreshes.
    """
    for col in columns:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def safe_divide(
    numerator: pd.Series,
    denominator: pd.Series,
) -> pd.Series:
    """
    Element-wise division that returns NaN wherever the denominator is
    zero or NaN, rather than raising ZeroDivisionError or returning inf.
    """
    return numerator.div(denominator.replace(0, np.nan))


# ── Analysis field parser ──────────────────────────────────────────────────────

# Handles all observed variants in the Bluestock export:
#   "10 Years: 21%"       standard
#   "5 Years:       24%"  extra spaces after colon
#   "5 Years          14%" no colon, multiple spaces
#   "TTM: 8%"             TTM
#   "TTM        7%"       TTM without colon
_YEARS_RE = re.compile(
    r"(\d+)\s+[Yy]ears?\s*:?\s*(-?\d+(?:\.\d+)?)\s*%", re.IGNORECASE
)
_TTM_RE = re.compile(
    r"TTM\s*:?\s*(-?\d+(?:\.\d+)?)\s*%", re.IGNORECASE
)

_PERIOD_LABEL_MAP: dict[str, str] = {
    "1": "1Y",
    "3": "3Y",
    "5": "5Y",
    "10": "10Y",
}


def parse_analysis_cell(raw: str) -> dict[str, Optional[object]]:
    """
    Parse one combined analysis cell into a structured dict.

    Args:
        raw: The raw cell string, e.g. "10 Years: 21%" or "TTM: 8%".

    Returns:
        {"period_label": str | None, "value_pct": float | None}
    """
    empty: dict[str, Optional[object]] = {"period_label": None, "value_pct": None}

    if not isinstance(raw, str) or not raw.strip():
        return empty

    m = _YEARS_RE.search(raw)
    if m:
        years_str = m.group(1)
        label = _PERIOD_LABEL_MAP.get(years_str, f"{years_str}Y")
        return {"period_label": label, "value_pct": float(m.group(2))}

    m = _TTM_RE.search(raw)
    if m:
        return {"period_label": "TTM", "value_pct": float(m.group(1))}

    return empty


def melt_and_parse_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """
    Transform the wide-format analysis table into a tidy long-format table.

    Input columns: company_id + one column per metric
    (e.g. compounded_sales_growth, compounded_profit_growth, …),
    where each cell contains a combined string like "10 Years: 21%".

    Output columns: company_id, metric_name, period_label, value_pct
    """
    metric_cols = [c for c in df.columns if c not in ("id", "company_id")]

    melted = df.melt(
        id_vars=["company_id"],
        value_vars=metric_cols,
        var_name="metric_name",
        value_name="_raw_value",
    )

    parsed = melted["_raw_value"].apply(parse_analysis_cell).apply(pd.Series)
    result = pd.concat(
        [melted[["company_id", "metric_name"]], parsed], axis=1
    )
    result = result.dropna(subset=["period_label", "value_pct"])
    result["value_pct"] = result["value_pct"].astype(float)
    return result.reset_index(drop=True)


def melt_pros_cons(df: pd.DataFrame) -> pd.DataFrame:
    """
    Pivot the wide pros/cons table into a tidy long-format table.

    Input columns: id, company_id, pros, cons
    Output columns: company_id, entry_type ("pros" | "cons"), description
    """
    melted = df.melt(
        id_vars=["company_id"],
        value_vars=["pros", "cons"],
        var_name="entry_type",
        value_name="description",
    )
    melted = melted.dropna(subset=["description"])
    melted["entry_type"] = melted["entry_type"].str.lower()
    return melted.reset_index(drop=True)
