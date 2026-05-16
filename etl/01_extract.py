"""
Extract stage — ETL step 1.

Reads every source Excel file from data/raw/, validates that the minimum
required columns are present, logs shape metrics, and writes a raw CSV
mirror of each sheet to data/raw/<name>_raw.csv.

The raw CSVs are read by 02_transform.py so each ETL stage is independently
re-runnable without re-reading the Excel files from scratch.

Run:
    python etl/01_extract.py
"""

import sys
from pathlib import Path

# Allow imports from the project root regardless of where the script is run from.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from config.settings import EXCEL_HEADER_ROW, RAW_CSV_FILES, SOURCE_FILES
from utils.logger import get_logger

logger = get_logger(__name__)

# ── Column contracts ───────────────────────────────────────────────────────────
# These are the minimum columns that must exist after reading with header=1.
# A missing column here means the source schema changed and the pipeline
# should halt rather than silently produce wrong output.
REQUIRED_COLUMNS: dict[str, list[str]] = {
    "companies":     ["id", "company_name"],
    "profit_loss":   ["company_id", "year", "sales", "net_profit"],
    "balance_sheet": ["company_id", "year", "equity_capital", "reserves", "borrowings"],
    "cash_flow":     ["company_id", "year", "operating_activity", "investing_activity"],
    "analysis":      ["company_id"],
    "pros_cons":     ["company_id", "pros", "cons"],
    "documents":     ["company_id", "Year", "Annual_Report"],
}


# ── Per-file helpers ───────────────────────────────────────────────────────────

def read_excel(name: str, path: Path) -> pd.DataFrame:
    """
    Read one Excel file into a DataFrame.

    All columns are loaded as strings (dtype=str) so that the transform
    stage is fully in control of type coercion.  The first row (index 0)
    is the Bluestock Fintech metadata title; EXCEL_HEADER_ROW=1 skips it
    and uses the second row as column headers.

    Args:
        name: Dataset key (used in log messages).
        path: Absolute path to the .xlsx file.

    Returns:
        Raw DataFrame exactly as stored in the Excel sheet.

    Raises:
        FileNotFoundError: When the Excel file does not exist at *path*.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"[{name}] Source file not found: {path}\n"
            "Place the original Excel files in data/raw/ before running extract."
        )

    logger.info("Reading %-14s  %s", name, path.name)
    df = pd.read_excel(path, header=EXCEL_HEADER_ROW, dtype=str)
    logger.info("  shape : %d rows × %d cols", *df.shape)
    logger.debug("  cols  : %s", df.columns.tolist())
    return df


def validate_columns(name: str, df: pd.DataFrame) -> None:
    """
    Assert that every required column is present in *df*.

    Args:
        name: Dataset key (used in error messages).
        df:   DataFrame to validate.

    Raises:
        ValueError: When one or more required columns are missing.
    """
    required = REQUIRED_COLUMNS.get(name, [])
    missing  = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(
            f"[{name}] Required column(s) missing: {missing}\n"
            f"  Columns found: {df.columns.tolist()}"
        )
    logger.debug("[%s] column contract satisfied.", name)


def save_raw_csv(name: str, df: pd.DataFrame) -> None:
    """
    Persist *df* as a UTF-8 CSV in data/raw/ for downstream transform steps.

    Args:
        name: Dataset key used to look up the output path in RAW_CSV_FILES.
        df:   The raw DataFrame (unchanged from Excel).
    """
    out_path = RAW_CSV_FILES[name]
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    logger.info("  saved  -> %s", out_path.name)


# ── Orchestrator ───────────────────────────────────────────────────────────────

def extract_all() -> dict[str, pd.DataFrame]:
    """
    Load all source Excel files, validate them, and write raw CSV mirrors.

    Processing stops immediately on the first validation failure so that
    downstream transform steps never receive silently corrupt data.

    Returns:
        Mapping of dataset name → raw DataFrame (all columns as strings).
    """
    frames: dict[str, pd.DataFrame] = {}

    for name, path in SOURCE_FILES.items():
        logger.info("--- Extracting: %s ---", name)
        df = read_excel(name, path)
        validate_columns(name, df)
        save_raw_csv(name, df)
        frames[name] = df

    logger.info(
        "Extract complete — %d datasets written to data/raw/", len(frames)
    )
    return frames


if __name__ == "__main__":
    extract_all()
