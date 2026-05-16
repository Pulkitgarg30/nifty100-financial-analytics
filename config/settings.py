"""
Central configuration for the Nifty 100 financial analytics ETL pipeline.

All environment-specific values (DB credentials, log level) are read from a
.env file at the project root so that this file never contains secrets.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ── Directory layout ───────────────────────────────────────────────────────────
BASE_DIR       = Path(__file__).resolve().parent.parent
RAW_DATA_DIR   = BASE_DIR / "data" / "raw"
CLEAN_DATA_DIR = BASE_DIR / "data" / "clean"
LOG_DIR        = BASE_DIR / "logs"

# ── Source Excel files ─────────────────────────────────────────────────────────
SOURCE_FILES: dict[str, Path] = {
    "companies":     RAW_DATA_DIR / "companies.xlsx",
    "profit_loss":   RAW_DATA_DIR / "profitandloss.xlsx",
    "balance_sheet": RAW_DATA_DIR / "balancesheet.xlsx",
    "cash_flow":     RAW_DATA_DIR / "cashflow.xlsx",
    "analysis":      RAW_DATA_DIR / "analysis.xlsx",
    "pros_cons":     RAW_DATA_DIR / "prosandcons.xlsx",
    "documents":     RAW_DATA_DIR / "documents.xlsx",
}

# ── Intermediate raw CSVs written by 01_extract, read by 02_transform ─────────
RAW_CSV_FILES: dict[str, Path] = {
    name: RAW_DATA_DIR / f"{name}_raw.csv"
    for name in SOURCE_FILES
}

# ── Clean CSVs written by 02_transform, read by 03_load ───────────────────────
CLEAN_FILES: dict[str, Path] = {
    "dim_company":        CLEAN_DATA_DIR / "dim_company.csv",
    "dim_year":           CLEAN_DATA_DIR / "dim_year.csv",
    "dim_sector":         CLEAN_DATA_DIR / "dim_sector.csv",
    "fact_profit_loss":   CLEAN_DATA_DIR / "fact_profit_loss.csv",
    "fact_balance_sheet": CLEAN_DATA_DIR / "fact_balance_sheet.csv",
    "fact_cash_flow":     CLEAN_DATA_DIR / "fact_cash_flow.csv",
    "fact_analysis":      CLEAN_DATA_DIR / "fact_analysis.csv",
    "fact_pros_cons":     CLEAN_DATA_DIR / "fact_pros_cons.csv",
    "fact_documents":     CLEAN_DATA_DIR / "fact_documents.csv",
    "fact_ml_scores":     CLEAN_DATA_DIR / "fact_ml_scores.csv",
}

# ── Supporting data files ──────────────────────────────────────────────────────
SECTOR_MAPPING_FILE: Path = BASE_DIR / "data" / "sector_mapping.csv"

# ── PostgreSQL connection ──────────────────────────────────────────────────────
DB_CONFIG: dict[str, object] = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME", "nifty100_dw"),
    "user":     os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", ""),
}

DATABASE_URL: str = (
    "postgresql+psycopg2://{user}:{password}@{host}:{port}/{database}".format(
        **DB_CONFIG
    )
)

# ── ETL behaviour ──────────────────────────────────────────────────────────────
BATCH_SIZE: int = 500
LOG_LEVEL:  str = os.getenv("LOG_LEVEL", "INFO")

# Row 0 in every source Excel is a tool-metadata title; row 1 holds real headers.
EXCEL_HEADER_ROW: int = 1
