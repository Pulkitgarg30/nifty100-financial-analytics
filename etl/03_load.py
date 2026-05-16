"""
Load stage — ETL step 3.

Reads the clean CSVs produced by 02_transform.py and loads them into the
PostgreSQL data warehouse using upsert (INSERT … ON CONFLICT DO UPDATE)
so that the pipeline is safely re-runnable without duplicating data.

Load order respects foreign-key constraints:
    dim_sector → dim_company → dim_year → fact_* tables

Run:
    python etl/03_load.py
    python etl/03_load.py --create-schema    # also applies schema.sql
"""

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
from sqlalchemy import MetaData, create_engine, func, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Engine

from config.settings import BATCH_SIZE, CLEAN_FILES, DATABASE_URL
from utils.logger import get_logger

logger = get_logger(__name__)


# ── Engine ────────────────────────────────────────────────────────────────────

def get_engine() -> Engine:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    logger.info("Connected to PostgreSQL at %s", DATABASE_URL.split("@")[-1])
    return engine


# ── Schema creation ───────────────────────────────────────────────────────────

def create_schema(engine: Engine) -> None:
    """Drop all existing tables and recreate from sql/schema.sql."""
    schema_path = Path(__file__).parent.parent / "sql" / "schema.sql"
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema file not found: {schema_path}")

    drop_sql = """
    DROP TABLE IF EXISTS fact_ml_scores, fact_pros_cons, fact_documents,
        fact_analysis, fact_cash_flow, fact_balance_sheet, fact_profit_loss,
        dim_year, dim_company, dim_sector, dim_health_label CASCADE;
    DROP FUNCTION IF EXISTS set_updated_at CASCADE;
    """
    logger.info("Dropping existing tables …")
    with engine.begin() as conn:
        conn.execute(text(drop_sql))
    logger.info("Applying schema from %s …", schema_path.name)
    with engine.begin() as conn:
        conn.execute(text(schema_path.read_text(encoding="utf-8")))
    logger.info("Schema applied successfully.")


# ── Core upsert helper ────────────────────────────────────────────────────────

def _clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert a DataFrame to plain dicts with NaN → None for SQL NULL."""
    df = df.replace({np.nan: None, pd.NaT: None})
    for col in df.select_dtypes(include=["Int64", "Int32"]).columns:
        df[col] = df[col].astype(object).where(df[col].notna(), None)
    return df.to_dict(orient="records")


def upsert_table(
    engine:           Engine,
    table_name:       str,
    df:               pd.DataFrame,
    conflict_cols:    list[str],
    skip_update_cols: list[str] | None = None,
) -> int:
    """Upsert df into table_name using PostgreSQL ON CONFLICT DO UPDATE."""
    if df.empty:
        logger.info("  %-22s → 0 rows (empty DataFrame)", table_name)
        return 0

    skip = set(skip_update_cols or []) | set(conflict_cols)

    meta = MetaData()
    meta.reflect(bind=engine, only=[table_name])
    table = meta.tables[table_name]

    db_cols     = {c.name for c in table.columns}
    common_cols = set(df.columns) & db_cols
    df_to_load  = df[[c for c in df.columns if c in common_cols]].copy()
    df_to_load  = df_to_load.drop_duplicates(subset=conflict_cols, keep="first")

    pk_cols     = {c.name for c in table.primary_key}
    update_cols = [c for c in df_to_load.columns if c not in pk_cols and c not in skip]

    records = _clean_records(df_to_load)
    total   = 0

    with engine.begin() as conn:
        for i in range(0, len(records), BATCH_SIZE):
            chunk = records[i : i + BATCH_SIZE]
            if not chunk:
                continue
            stmt = pg_insert(table).values(chunk)
            stmt = stmt.on_conflict_do_update(
                index_elements=conflict_cols,
                set_={
                    **{col: stmt.excluded[col] for col in update_cols},
                    "updated_at": func.now(),
                },
            )
            conn.execute(stmt)
            total += len(chunk)

    logger.info("  %-22s → %4d rows upserted", table_name, total)
    return total


def insert_replace_table(
    engine:        Engine,
    table_name:    str,
    df:            pd.DataFrame,
    partition_col: str = "company_id",
) -> int:
    """Replace rows for each company with a DELETE + INSERT pattern."""
    if df.empty:
        logger.info("  %-22s → 0 rows (empty DataFrame)", table_name)
        return 0

    meta = MetaData()
    meta.reflect(bind=engine, only=[table_name])
    table = meta.tables[table_name]

    db_cols    = {c.name for c in table.columns}
    df_to_load = df[[c for c in df.columns if c in db_cols]].copy()
    records    = _clean_records(df_to_load)

    company_ids = df[partition_col].dropna().unique().tolist()

    with engine.begin() as conn:
        if company_ids:
            conn.execute(
                table.delete().where(table.c[partition_col].in_(company_ids))
            )
        for i in range(0, len(records), BATCH_SIZE):
            chunk = records[i : i + BATCH_SIZE]
            if chunk:
                conn.execute(table.insert().values(chunk))

    total = len(records)
    logger.info("  %-22s → %4d rows replaced", table_name, total)
    return total


def replace_all_rows(engine: Engine, table_name: str, df: pd.DataFrame) -> int:
    """Delete ALL rows then insert fresh — used for fact_ml_scores."""
    if df.empty:
        logger.info("  %-22s → 0 rows (empty DataFrame)", table_name)
        return 0

    meta = MetaData()
    meta.reflect(bind=engine, only=[table_name])
    table = meta.tables[table_name]

    db_cols    = {c.name for c in table.columns}
    df_to_load = df[[c for c in df.columns if c in db_cols]].copy()
    records    = _clean_records(df_to_load)

    with engine.begin() as conn:
        conn.execute(table.delete())
        for i in range(0, len(records), BATCH_SIZE):
            chunk = records[i : i + BATCH_SIZE]
            if chunk:
                conn.execute(table.insert().values(chunk))

    total = len(records)
    logger.info("  %-22s → %4d rows replaced", table_name, total)
    return total


# ── Per-table loaders ─────────────────────────────────────────────────────────

def load_dim_sector(engine: Engine, df: pd.DataFrame) -> None:
    upsert_table(engine, "dim_sector", df,
                 conflict_cols=["sector_name"], skip_update_cols=["created_at"])


def load_dim_company(engine: Engine, df: pd.DataFrame) -> None:
    upsert_table(engine, "dim_company", df,
                 conflict_cols=["symbol"], skip_update_cols=["created_at"])


def load_dim_year(engine: Engine, df: pd.DataFrame) -> None:
    upsert_table(engine, "dim_year", df,
                 conflict_cols=["year_label"], skip_update_cols=["created_at"])


def load_fact_profit_loss(engine: Engine, df: pd.DataFrame) -> None:
    upsert_table(engine, "fact_profit_loss", df,
                 conflict_cols=["company_id", "year_id"], skip_update_cols=["created_at"])


def load_fact_balance_sheet(engine: Engine, df: pd.DataFrame) -> None:
    upsert_table(engine, "fact_balance_sheet", df,
                 conflict_cols=["company_id", "year_id"], skip_update_cols=["created_at"])


def load_fact_cash_flow(engine: Engine, df: pd.DataFrame) -> None:
    upsert_table(engine, "fact_cash_flow", df,
                 conflict_cols=["company_id", "year_id"], skip_update_cols=["created_at"])


def load_fact_analysis(engine: Engine, df: pd.DataFrame) -> None:
    upsert_table(engine, "fact_analysis", df,
                 conflict_cols=["company_id", "metric_name", "period_label"],
                 skip_update_cols=["created_at"])


def load_fact_pros_cons(engine: Engine, df: pd.DataFrame) -> None:
    insert_replace_table(engine, "fact_pros_cons", df)


def load_fact_documents(engine: Engine, df: pd.DataFrame) -> None:
    insert_replace_table(engine, "fact_documents", df)


def load_fact_ml_scores(engine: Engine, df: pd.DataFrame) -> None:
    replace_all_rows(engine, "fact_ml_scores", df)


# ── CSV reader ────────────────────────────────────────────────────────────────

def _read_clean_csv(name: str) -> pd.DataFrame:
    path = CLEAN_FILES[name]
    if not path.exists():
        logger.warning("Clean CSV not found: %s — skipping.", path.name)
        return pd.DataFrame()
    return pd.read_csv(path)


# ── Data quality checks ───────────────────────────────────────────────────────

def run_quality_checks(engine: Engine) -> None:
    """Run post-load data quality checks and log results."""
    checks = {
        "dim_company rows":       "SELECT COUNT(*) FROM dim_company",
        "dim_year rows":          "SELECT COUNT(*) FROM dim_year",
        "dim_sector rows":        "SELECT COUNT(*) FROM dim_sector",
        "fact_profit_loss rows":  "SELECT COUNT(*) FROM fact_profit_loss",
        "fact_balance_sheet rows":"SELECT COUNT(*) FROM fact_balance_sheet",
        "fact_cash_flow rows":    "SELECT COUNT(*) FROM fact_cash_flow",
        "fact_analysis rows":     "SELECT COUNT(*) FROM fact_analysis",
        "fact_pros_cons rows":    "SELECT COUNT(*) FROM fact_pros_cons",
        "fact_documents rows":    "SELECT COUNT(*) FROM fact_documents",
        "fact_ml_scores rows":    "SELECT COUNT(*) FROM fact_ml_scores",
        "Companies with sector":  "SELECT COUNT(*) FROM dim_company WHERE sector IS NOT NULL",
        "P&L orphan company_ids": (
            "SELECT COUNT(DISTINCT company_id) FROM fact_profit_loss "
            "WHERE company_id NOT IN (SELECT symbol FROM dim_company)"
        ),
        "P&L null year_id":       "SELECT COUNT(*) FROM fact_profit_loss WHERE year_id IS NULL",
        "Negative net profit rows":"SELECT COUNT(*) FROM fact_profit_loss WHERE net_profit < 0",
    }

    logger.info("─── Data Quality Report ───")
    with engine.connect() as conn:
        for check_name, sql in checks.items():
            result = conn.execute(text(sql)).scalar()
            logger.info("  %-35s : %s", check_name, result)
    logger.info("─── End Quality Report ───")


# ── Orchestrator ──────────────────────────────────────────────────────────────

def load_all(apply_schema: bool = False) -> None:
    """Load all clean CSVs into PostgreSQL in foreign-key dependency order."""
    logger.info("═══ LOAD START ═══")

    engine = get_engine()

    if apply_schema:
        create_schema(engine)

    # Dimensions first
    logger.info("─── Loading dimensions ───")
    load_dim_sector( engine, _read_clean_csv("dim_sector"))
    load_dim_company(engine, _read_clean_csv("dim_company"))
    load_dim_year(   engine, _read_clean_csv("dim_year"))

    # Fetch valid symbols for FK safety
    with engine.connect() as conn:
        valid_symbols = {row[0] for row in conn.execute(text("SELECT symbol FROM dim_company"))}

    def fact_df(name: str) -> pd.DataFrame:
        df = _read_clean_csv(name)
        if df.empty:
            return df
        if "company_id" in df.columns:
            before = len(df)
            df = df[df["company_id"].isin(valid_symbols)].copy()
            dropped = before - len(df)
            if dropped:
                logger.warning("  %-22s — skipped %d rows with unknown company_id", name, dropped)
        return df

    # Fact tables
    logger.info("─── Loading fact tables ───")
    load_fact_profit_loss(  engine, fact_df("fact_profit_loss"))
    load_fact_balance_sheet(engine, fact_df("fact_balance_sheet"))
    load_fact_cash_flow(    engine, fact_df("fact_cash_flow"))
    load_fact_analysis(     engine, fact_df("fact_analysis"))
    load_fact_pros_cons(    engine, fact_df("fact_pros_cons"))
    load_fact_documents(    engine, fact_df("fact_documents"))

    # ML scores (written by 04_ml_score.py — load if present)
    ml_df = _read_clean_csv("fact_ml_scores")
    if not ml_df.empty:
        load_fact_ml_scores(engine, ml_df)
    else:
        logger.info("  fact_ml_scores         — not found, run 04_ml_score.py to generate")

    # Quality checks
    run_quality_checks(engine)

    logger.info("═══ LOAD COMPLETE ═══")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load clean CSVs into PostgreSQL.")
    parser.add_argument(
        "--create-schema",
        action="store_true",
        help="Apply sql/schema.sql before loading data.",
    )
    args = parser.parse_args()
    load_all(apply_schema=args.create_schema)
