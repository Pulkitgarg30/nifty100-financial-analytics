# Nifty 100 Financial Analytics

An end-to-end data engineering and analytics project that extracts financial data for
Nifty 100 companies, transforms and loads it into a PostgreSQL data warehouse, and
serves it through an interactive Streamlit dashboard.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Database Schema](#database-schema)
- [Dashboard](#dashboard)
- [Setup & Running](#setup--running)
- [ETL Pipeline](#etl-pipeline)
- [Key Engineering Decisions](#key-engineering-decisions)

---

## Project Overview

This project builds a complete analytics platform for the **Nifty 100** — the top 100
companies listed on the National Stock Exchange of India.  It covers:

- **Financial data** scraped from Screener.in and stored as structured Excel files
- **ETL pipeline** (Extract → Transform → Load) that cleans and loads data into
  PostgreSQL
- **Star schema data warehouse** with 2 dimension tables and 6 fact tables
- **Interactive dashboard** with 4 pages: company overview, P&L trends, balance sheet
  & cash flow, and multi-company comparison

Data loaded into the warehouse:

| Table | Rows | Description |
|---|---|---|
| `dim_company` | 92 | Company master — name, ROCE, ROE, book value |
| `dim_year` | 18 | Fiscal year dimension — FY2011 to FY2024 + TTM |
| `fact_profit_loss` | 1,164 | Revenue, expenses, profit, margins, EPS per company per year |
| `fact_balance_sheet` | 1,058 | Assets, liabilities, borrowings, debt-to-equity |
| `fact_cash_flow` | 1,056 | Operating, investing, financing, free cash flow |
| `fact_analysis` | 60 | Compounded growth rates (CAGR) for 5 companies |
| `fact_pros_cons` | 24 | Qualitative pros and cons for 5 companies |
| `fact_documents` | 1,457 | Annual report URLs per company per year |

---

## Architecture

```
data/raw/*.xlsx
      │
      ▼
┌─────────────────┐
│  01_extract.py  │  Reads Excel files, validates column contracts,
│                 │  writes raw CSVs to data/raw/*_raw.csv
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ 02_transform.py │  Cleans data, computes derived metrics (margins,
│                 │  ratios, free cash flow), builds star schema CSVs
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  03_load.py     │  Upserts all 8 tables into PostgreSQL.
│                 │  Safe to re-run — no duplicate data.
└────────┬────────┘
         │
         ▼
  PostgreSQL DW
  (nifty100_dw)
         │
         ▼
┌─────────────────┐
│ Streamlit       │  4-page interactive dashboard
│ Dashboard       │  (overview, P&L, balance sheet, comparison)
└─────────────────┘
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.12+ |
| ETL | pandas, numpy, openpyxl |
| Database | PostgreSQL 14+ |
| ORM / DB driver | SQLAlchemy 2.0, psycopg2 |
| Dashboard | Streamlit, Plotly |
| Config | python-dotenv |

---

## Project Structure

```
nifty100-financial-analytics/
│
├── config/
│   └── settings.py          # Central config — DB URL, file paths, batch size
│
├── dashboard/
│   ├── app.py               # Streamlit entry point — navigation router
│   ├── db.py                # Cached DB query functions
│   └── pages/
│       ├── overview.py      # Company overview, metrics, CAGR, pros/cons
│       ├── profit_loss.py   # P&L trends — revenue, profit, margins, EPS
│       ├── balance_sheet.py # Balance sheet and cash flow charts
│       └── compare.py       # Multi-company side-by-side comparison
│
├── etl/
│   ├── 01_extract.py        # Extract: Excel → raw CSVs
│   ├── 02_transform.py      # Transform: clean + compute → clean CSVs
│   └── 03_load.py           # Load: clean CSVs → PostgreSQL (upsert)
│
├── sql/
│   └── schema.sql           # Full PostgreSQL DDL — tables, indexes, triggers
│
├── utils/
│   ├── cleaners.py          # Reusable data cleaning functions
│   ├── logger.py            # Structured logging setup
│   └── year_parser.py       # Fiscal year string parser (e.g. "Mar 2023" → 2023)
│
├── data/
│   ├── raw/                 # Source Excel files + raw CSVs (git-ignored)
│   └── clean/               # Transformed CSVs ready for DB load (git-ignored)
│
├── logs/                    # ETL run logs (git-ignored)
│
├── .env.example             # Environment variable template
├── requirements.txt         # Python dependencies
└── ETL_ERRORS_AND_FIXES.md  # Detailed log of every major error and its fix
```

---

## Database Schema

The warehouse uses a **star schema** — fact tables reference dimension tables via
foreign keys.

```
dim_company (PK: symbol)
    │
    ├──▶ fact_profit_loss   (company_id, year_id)
    ├──▶ fact_balance_sheet (company_id, year_id)
    ├──▶ fact_cash_flow     (company_id, year_id)
    ├──▶ fact_analysis      (company_id, metric_name, period_label)
    ├──▶ fact_pros_cons     (company_id)
    └──▶ fact_documents     (company_id)

dim_year (PK: year_id)
    │
    ├──▶ fact_profit_loss
    ├──▶ fact_balance_sheet
    └──▶ fact_cash_flow
```

**Computed metrics stored in fact tables** (calculated in `02_transform.py`):

| Table | Metric | Formula |
|---|---|---|
| `fact_profit_loss` | `net_profit_margin_pct` | `(net_profit / sales) × 100` |
| `fact_profit_loss` | `expense_ratio_pct` | `(expenses / sales) × 100` |
| `fact_profit_loss` | `interest_coverage` | `operating_profit / interest` |
| `fact_balance_sheet` | `debt_to_equity` | `borrowings / (equity + reserves)` |
| `fact_cash_flow` | `free_cash_flow` | `operating_activity + investing_activity` |

---

## Dashboard

Run the dashboard:

```bash
python -m streamlit run dashboard/app.py
```

Then open **http://localhost:8501** in your browser.

### Pages

**🏠 Overview**
- Select any of the 92 companies
- Key metrics cards: Face Value, Book Value, ROCE %, ROE %
- CAGR growth bar chart (10Y / 5Y / 3Y / 1Y / TTM periods)
- Pros & Cons section

**📊 P&L Trends**
- Revenue vs Expenses bar chart with Net Profit line overlay
- Operating Profit Margin % and Net Profit Margin % trend lines
- EPS (Earnings Per Share) bar chart
- Interest Coverage Ratio with danger-zone marker
- Raw data table (expandable)

**🏦 Balance Sheet & Cash Flow**
- Total Assets vs Total Liabilities comparison
- Stacked funding mix: Equity + Reserves + Borrowings
- Debt-to-Equity ratio trend with reference line
- Cash flow breakdown: Operating / Investing / Financing
- Free Cash Flow bars (green = positive, red = negative)

**⚖️ Compare Companies**
- Select 2 to 5 companies simultaneously
- Side-by-side line charts: Revenue, Net Profit, NPM %, EPS, D/E Ratio
- Latest-year snapshot comparison table

---

## Setup & Running

### 1. Clone and install dependencies

```bash
git clone <repo-url>
cd nifty100-financial-analytics
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env with your PostgreSQL credentials
```

`.env` variables:

```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=nifty100_dw
DB_USER=postgres
DB_PASSWORD=your_password
LOG_LEVEL=INFO
```

### 3. Create the database

In PostgreSQL (via psql or pgAdmin):

```sql
CREATE DATABASE nifty100_dw;
```

### 4. Run the ETL pipeline

```bash
# Step 1 — Extract Excel files to raw CSVs
python etl/01_extract.py

# Step 2 — Transform and compute metrics
python etl/02_transform.py

# Step 3 — Load into PostgreSQL (applies schema automatically)
python etl/03_load.py --create-schema
```

The `--create-schema` flag drops and recreates all tables before loading.
On subsequent runs (to refresh data), omit it:

```bash
python etl/03_load.py
```

### 5. Launch the dashboard

```bash
python -m streamlit run dashboard/app.py
```

---

## ETL Pipeline

### 01_extract.py — Extract

- Reads 7 source Excel files from `data/raw/`
- Validates that required columns are present (fails fast if schema changed)
- Writes a raw CSV mirror of each sheet to `data/raw/*_raw.csv`
- Each stage is independently re-runnable without re-reading Excel files

### 02_transform.py — Transform

- Reads raw CSVs produced by extract
- Cleans data: strips whitespace, standardises nulls, coerces numeric types
- Parses fiscal year strings (e.g. `"Mar 2023"`) into structured year labels
- Assigns surrogate `year_id` keys for `dim_year`
- Computes derived financial metrics (margins, ratios, free cash flow)
- Melts wide-format analysis strings into long-format rows
- Writes 8 clean CSVs to `data/clean/`

### 03_load.py — Load

- Reads clean CSVs from `data/clean/`
- Loads in FK dependency order: dimensions first, then fact tables
- Uses **PostgreSQL upsert** (`INSERT … ON CONFLICT DO UPDATE`) — safe to re-run
- Filters fact rows to only companies present in `dim_company` (FK safety)
- Deduplicates on conflict key before each batch insert
- Batch size: 500 rows per INSERT statement

---

## Key Engineering Decisions

**Upsert over truncate-and-reload**
Using `ON CONFLICT DO UPDATE` means the pipeline is safely re-runnable.
Re-running it updates changed values without deleting history or creating duplicates.

**DOUBLE PRECISION for computed ratios**
Derived metrics like `interest_coverage` and `net_profit_margin_pct` are stored as
`DOUBLE PRECISION` rather than `NUMERIC(p,s)`.  Financial ratios can be extremely
large (e.g. when interest ≈ 0) or negative, so fixed precision would overflow.

**DELETE + INSERT for pros/cons and documents**
These tables have no stable natural key beyond the full description text, so upsert
is not practical.  Instead the pipeline deletes all rows for each company then
re-inserts, guaranteeing idempotency without requiring a surrogate conflict key.

**FK filtering before load**
The scraper does not guarantee that every company in a fact CSV has a corresponding
company profile.  Rather than letting the database reject orphan rows mid-batch,
the loader queries valid `symbol` values from `dim_company` after loading it and
filters every fact DataFrame before insertion.

For a full log of every error encountered during development and how each was fixed,
see [`ETL_ERRORS_AND_FIXES.md`](ETL_ERRORS_AND_FIXES.md).
