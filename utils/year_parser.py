"""
Fiscal-year string normaliser for the Nifty 100 ETL pipeline.

Supported input formats and their outputs:

    Standard annual periods:
        "Mar 2024"      ->  (2024, "FY2024",    False)
        "Mar-24"        ->  (2024, "FY2024",    False)
        "Dec 2012"      ->  (2012, "FY2012",    False)
        "Mar-13"        ->  (2013, "FY2013",    False)
        "2024"          ->  (2024, "FY2024",    False)

    Trailing twelve months:
        "TTM"           ->  (None, "TTM",        True)

    Stub / non-standard periods (kept for completeness):
        "Mar 2016 9m"   ->  (2016, "FY2016-9M", False)  # 9-month fiscal year
        "2024.5"        ->  (2024, "FY2024-H1", False)  # half-year in Excel float

All formats convert to the triple (fiscal_year, year_label, is_ttm).
"""

import re
from datetime import datetime
from typing import Optional

import pandas as pd

# 2-digit years up to (current year % 100) + 5 are treated as 2000s.
_CUTOFF: int = (datetime.now().year % 100) + 5


def _resolve_two_digit_year(yy: int) -> int:
    """Map a 2-digit suffix to a 4-digit year, assuming the 21st century."""
    return 2000 + yy if yy <= _CUTOFF else 1900 + yy


# Compiled patterns (order matters — most specific first).
_PATTERN_LONG_NM = re.compile(r"^[A-Za-z]{3}\s+(\d{4})\s+(\d+)m$", re.I)  # "Mar 2016 9m"
_PATTERN_LONG    = re.compile(r"^[A-Za-z]{3}\s+(\d{4})$")                  # "Mar 2024"
_PATTERN_SHORT   = re.compile(r"^[A-Za-z]{3}-(\d{2})$")                    # "Mar-24"
_PATTERN_FLOAT   = re.compile(r"^(\d{4})\.(\d+)$")                         # "2024.5"
_PATTERN_YEAR4   = re.compile(r"^(\d{4})$")                                 # "2024"


def parse_year_string(raw: str) -> tuple[Optional[int], str, bool]:
    """
    Parse a single raw year string into structured components.

    Args:
        raw: The year string as it appears in the source file.

    Returns:
        fiscal_year: The 4-digit year, or None for TTM.
        year_label:  Human-readable label ("FY2024", "TTM", "FY2016-9M", …).
        is_ttm:      True when the period is Trailing Twelve Months.

    Raises:
        ValueError: When the input does not match any known format.
    """
    if not isinstance(raw, str):
        raw = str(raw)

    raw = raw.strip()

    if raw.upper() == "TTM":
        return (None, "TTM", True)

    # "Mar 2016 9m" — stub fiscal year with explicit month count
    m = _PATTERN_LONG_NM.match(raw)
    if m:
        year, months = int(m.group(1)), int(m.group(2))
        return (year, f"FY{year}-{months}M", False)

    # "Mar 2024"
    m = _PATTERN_LONG.match(raw)
    if m:
        year = int(m.group(1))
        return (year, f"FY{year}", False)

    # "Mar-24"
    m = _PATTERN_SHORT.match(raw)
    if m:
        year = _resolve_two_digit_year(int(m.group(1)))
        return (year, f"FY{year}", False)

    # "2024.5"  — Excel stores half-year dates as year + 0.5
    m = _PATTERN_FLOAT.match(raw)
    if m:
        year = int(m.group(1))
        half = "H1" if int(m.group(2)) < 7 else "H2"
        return (year, f"FY{year}-{half}", False)

    # "2024"
    m = _PATTERN_YEAR4.match(raw)
    if m:
        year = int(m.group(1))
        return (year, f"FY{year}", False)

    raise ValueError(f"Unrecognised year format: {raw!r}")


def parse_year_series(series: pd.Series) -> pd.DataFrame:
    """
    Vectorised wrapper: apply parse_year_string to a whole Series.

    Unrecognised values produce (None, <original>, False) instead of raising,
    so a single bad cell cannot abort the entire dataset.

    Args:
        series: A pandas Series of raw year strings.

    Returns:
        A DataFrame with columns [fiscal_year, year_label, is_ttm],
        aligned to the input index.
    """
    records = []
    for raw in series:
        try:
            fy, label, is_ttm = parse_year_string(raw)
        except ValueError:
            fy, label, is_ttm = None, str(raw).strip(), False
        records.append({"fiscal_year": fy, "year_label": label, "is_ttm": is_ttm})

    return pd.DataFrame(records, index=series.index)
