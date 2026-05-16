# Nifty 100 Financial Analytics — Complete Project Explanation

This document explains the entire project from scratch — what it does, how every piece
of code works, what every library does, how all the files are connected, and why
certain decisions were made.  If someone reads this document without ever having seen
the code, they should be able to fully understand what was built and how it works.

---

## Part 1 — What This Project Is and Why It Exists

This project is a **financial analytics platform** for the **Nifty 100** — the 100
largest companies listed on the National Stock Exchange (NSE) of India.  Think of
companies like TCS, Infosys, HDFC Bank, Reliance, Havells, Wipro — these are all part
of the Nifty 100.

The goal of this project is:
1. Take raw financial data about these 100 companies (stored in Excel files)
2. Clean and organise that data properly
3. Store it in a structured database
4. Build an interactive dashboard where anyone can explore the financial health of any
   company — revenues, profits, cash flows, debts — going back up to 13 years

The source of the data is **Screener.in** (a popular Indian financial data website),
and the data was extracted by a scraping tool called **Bluestock Fintech** which saved
everything into Excel files.

---

## Part 2 — The Big Picture: How the Project is Structured

The project follows a classic data engineering pattern called **ETL + Dashboard**:

```
EXCEL FILES  →  EXTRACT  →  TRANSFORM  →  LOAD  →  POSTGRESQL  →  STREAMLIT DASHBOARD
(raw data)      (Step 1)     (Step 2)     (Step 3)  (database)     (web app)
```

Here is what each stage means in plain language:

- **Extract** — Read the Excel files and check that they contain the expected data.
  Save them as CSV files so the next step does not need to re-read Excel every time.

- **Transform** — Take the raw CSV data, clean it up (fix messy values, handle missing
  data), do calculations to derive useful metrics (like profit margin, debt ratio), and
  reorganise the data into a proper structured format ready for the database.

- **Load** — Take the clean, structured data and put it into a PostgreSQL database
  using a well-designed database schema (structure).

- **Dashboard** — A web application (built with Streamlit) that connects to the
  database and shows interactive charts and tables so users can explore the data.

---

## Part 3 — The Technology Stack (Every Library and Tool Used)

Before diving into the code, here is a full explanation of every tool and library used
in this project and what role it plays.

### Python
The entire project is written in Python.  Python is ideal for data work because of
its rich ecosystem of data science and engineering libraries.

### pandas
pandas is the most important library in this project.  It is used in every single
Python file.  pandas gives us a data structure called a **DataFrame** — think of it
as a table (like an Excel sheet) that you can manipulate in Python code.

We use pandas to:
- Read Excel files (`pd.read_excel`)
- Read and write CSV files (`pd.read_csv`, `df.to_csv`)
- Clean data (remove spaces, replace null values, convert types)
- Compute new columns (profit margins, ratios)
- Reshape data (turning wide tables into long tables using `melt`)
- Remove duplicate rows (`drop_duplicates`)
- Run SQL queries and get results back as DataFrames (`pd.read_sql`)

### numpy
numpy is a mathematics library.  In this project it is mainly used for one thing:
detecting and handling special float values like `NaN` (Not a Number) and `None`.
For example, when we divide a number by zero, numpy produces `NaN` rather than
crashing the program.  We also use `np.nan` as a placeholder for missing values.

### openpyxl
openpyxl is the library that actually reads `.xlsx` Excel files.  pandas uses it
internally when you call `pd.read_excel()`.  We do not call openpyxl directly in
our code, but it must be installed otherwise `pd.read_excel` will fail.

### SQLAlchemy
SQLAlchemy is a Python library that lets you talk to databases (like PostgreSQL)
using Python code instead of raw SQL.  It has two main features we use:

- **Engine** — A connection manager.  We create one engine using `create_engine()`
  with our database URL, and that engine handles opening/closing connections, pooling
  (reusing connections), and verifying the database is reachable.

- **MetaData and Table reflection** — SQLAlchemy can read the structure of existing
  database tables automatically.  We use `MetaData().reflect()` to get the column
  definitions of a table without hardcoding them.  This means if the schema changes,
  our load code adapts automatically.

- **pg_insert (PostgreSQL upsert)** — We import a special PostgreSQL-specific insert
  statement from `sqlalchemy.dialects.postgresql`.  This lets us do "insert or update"
  operations (called upsert) — if a row already exists, update it; otherwise insert it.

- **text()** — A wrapper that lets us write raw SQL strings safely in SQLAlchemy 2.0.
  Without wrapping SQL in `text()`, SQLAlchemy 2.0 raises errors.

### psycopg2-binary
psycopg2 is the actual database driver — it is the code that physically sends data
to PostgreSQL and receives results.  SQLAlchemy sits on top of psycopg2: SQLAlchemy
handles the Python-friendly API, psycopg2 handles the actual TCP connection to
PostgreSQL.  The `-binary` suffix means it comes pre-compiled and does not require
a C compiler to install.

### python-dotenv
This library reads a `.env` file and loads the values inside it as environment
variables.  We use it to keep database credentials (username, password) out of the
code.  Instead of writing `password = "mypassword"` in the code, we write
`password = os.getenv("DB_PASSWORD")` and put the real password in a `.env` file
that is never committed to version control (Git).

### Streamlit
Streamlit is a Python library that turns Python scripts into interactive web
applications.  You write pure Python code — no HTML, no CSS, no JavaScript — and
Streamlit renders it as a web page in your browser.  It handles things like:
- Dropdown menus (`st.selectbox`)
- Multi-select boxes (`st.multiselect`)
- Metric cards (`st.metric`)
- Expandable sections (`st.expander`)
- Charts (via `st.plotly_chart`)
- Tables (`st.dataframe`)
- Caching query results (`@st.cache_data`)

### Plotly
Plotly is a charting library that creates interactive charts — you can hover over
data points, zoom in, click on legend items to show/hide lines, etc.  We use Plotly
via two imports:

- `plotly.graph_objects` (as `go`) — gives us fine-grained control over chart
  appearance.  Used when we need to combine multiple chart types (e.g., bars AND a
  line on the same chart).

- `plotly.express` (as `px`) — a simpler, higher-level API.  Used for straightforward
  line charts and bar charts where we just pass a DataFrame and column names.

### PostgreSQL
PostgreSQL is the database management system.  It stores all the financial data
permanently and answers SQL queries.  It enforces rules like:
- Primary keys (every row must be uniquely identifiable)
- Foreign keys (a company in fact_profit_loss must exist in dim_company)
- Unique constraints (no two rows can have the same company + year combination)
- Triggers (automatically update `updated_at` timestamps on every row change)

### re (Python standard library — Regular Expressions)
The `re` module is used in `utils/cleaners.py` and `utils/year_parser.py` to parse
text patterns.  For example, to extract "10 Years: 21%" into the number 10 and the
value 21, we write a **regular expression** — a pattern that describes what the text
looks like — and let Python find and extract the matching parts.

### pathlib (Python standard library)
`pathlib.Path` is used throughout the project to handle file paths in a clean,
cross-platform way.  Instead of joining strings like `"data/raw/" + filename`, we
write `Path("data/raw") / filename`, which works correctly on both Windows and Linux
regardless of whether the separator is `\` or `/`.

### logging (Python standard library)
Python's built-in `logging` module is used to print progress messages during the ETL
run.  Unlike `print()`, logging supports different severity levels (INFO, WARNING,
DEBUG, ERROR), timestamps, and writing to both the console and a log file
simultaneously.

---

## Part 4 — The Project File Structure and What Each File Does

```
nifty100-financial-analytics/
│
├── .env                    ← Your real database credentials (never committed to Git)
├── .env.example            ← Template showing what .env should look like
├── .gitignore              ← Tells Git which files/folders to ignore
├── requirements.txt        ← List of all Python libraries needed
│
├── config/
│   └── settings.py         ← Central configuration — all file paths and DB URL
│
├── utils/
│   ├── logger.py           ← Creates the logger used by all ETL scripts
│   ├── cleaners.py         ← Data cleaning functions (shared across all transforms)
│   └── year_parser.py      ← Parses fiscal year strings like "Mar 2023" → "FY2023"
│
├── etl/
│   ├── 01_extract.py       ← Step 1: Read Excel files, validate, save raw CSVs
│   ├── 02_transform.py     ← Step 2: Clean data, compute metrics, save clean CSVs
│   └── 03_load.py          ← Step 3: Load clean CSVs into PostgreSQL
│
├── sql/
│   └── schema.sql          ← The SQL that defines the database structure
│
├── dashboard/
│   ├── app.py              ← Streamlit entry point — the main app file
│   ├── db.py               ← All database query functions for the dashboard
│   └── pages/
│       ├── overview.py     ← Page 1: Company overview, metrics, growth, pros/cons
│       ├── profit_loss.py  ← Page 2: P&L trends — revenue, profit, margins, EPS
│       ├── balance_sheet.py← Page 3: Balance sheet + cash flow charts
│       └── compare.py      ← Page 4: Multi-company side-by-side comparison
│
└── data/
    ├── raw/                ← Excel source files + raw CSVs from Step 1
    └── clean/              ← Clean CSVs from Step 2, ready for DB loading
```

---

## Part 5 — config/settings.py: The Central Brain

`config/settings.py` is the first file that almost every other file imports.  It
defines all the paths and settings in one place so they never need to be hardcoded
anywhere else.

```python
from dotenv import load_dotenv
load_dotenv()   # reads .env file, makes its values available via os.getenv()
```

This one line at the top reads the `.env` file and loads `DB_HOST`, `DB_PORT`,
`DB_NAME`, `DB_USER`, `DB_PASSWORD` into the environment.

The file then defines:

- `BASE_DIR` — the absolute path to the project's root folder, regardless of where
  you run the script from.  Built using `Path(__file__).resolve().parent.parent`.

- `SOURCE_FILES` — a Python dictionary mapping names like `"profit_loss"` to their
  full file paths like `data/raw/profitandloss.xlsx`.

- `RAW_CSV_FILES` — same dictionary but for the raw CSV mirrors that Step 1 writes.

- `CLEAN_FILES` — same dictionary but for the clean CSVs that Step 2 writes, used by
  Step 3 to know what to load.

- `DATABASE_URL` — the full PostgreSQL connection string built from the environment
  variables, in the format SQLAlchemy expects:
  `postgresql+psycopg2://user:password@host:port/database`

- `BATCH_SIZE = 500` — when loading data into PostgreSQL, we send 500 rows at a time
  rather than all at once.  This prevents out-of-memory errors with large datasets.

- `EXCEL_HEADER_ROW = 1` — the source Excel files have a metadata title on row 0
  (the first row).  The actual column names are on row 1.  This constant tells
  `pd.read_excel` to skip row 0 and treat row 1 as the header.

---

## Part 6 — utils/logger.py: The Logging System

`logger.py` provides a single function `get_logger(name)` that every ETL script calls
at the top to get a logger for itself.

```python
logger = get_logger(__name__)
```

`__name__` is a Python built-in that gives the current module's name (e.g.,
`"etl.03_load"`).  This name appears in every log line so you can see which script
produced each message.

The logger is configured to write messages to **two places simultaneously**:
1. The terminal (so you can see progress in real time)
2. `logs/etl.log` (a permanent record of every run)

The log format looks like this:
```
2026-04-20 12:54:41 | INFO     | __main__  | dim_company → 92 rows upserted
```

This shows: timestamp | severity level | which module | the message.

One important detail: on Windows, the default terminal encoding is **cp1252**, which
cannot display Unicode characters like the box-drawing characters (═══) we use in
log messages.  The logger wraps stdout in a UTF-8 writer to prevent crashes from
these characters.

---

## Part 7 — utils/year_parser.py: Parsing Messy Date Strings

Financial data from Screener.in comes with year values in several inconsistent formats:
`"Mar 2024"`, `"Mar-24"`, `"2024"`, `"TTM"`, `"Mar 2016 9m"`.

`year_parser.py` handles all of these using **regular expressions**.  A regular
expression is a pattern written in a special syntax that describes what a text
string should look like.  For example:

- `r"^[A-Za-z]{3}\s+(\d{4})$"` matches "Mar 2024":
  - `^` = start of string
  - `[A-Za-z]{3}` = exactly 3 letters (the month abbreviation)
  - `\s+` = one or more spaces
  - `(\d{4})` = exactly 4 digits (the year), captured for extraction
  - `$` = end of string

The function `parse_year_string()` checks each input against five different patterns
in order of specificity (most specific first so they do not conflict), and returns
a tuple of three values: `(fiscal_year, year_label, is_ttm)`.

For example:
- `"Mar 2024"` → `(2024, "FY2024", False)`
- `"Mar-24"` → `(2024, "FY2024", False)` (2-digit year expanded to 4-digit)
- `"TTM"` → `(None, "TTM", True)` (TTM has no fiscal year number)

The function `parse_year_series()` applies this to an entire pandas Series (a whole
column of a DataFrame) efficiently.  If any value cannot be parsed, it falls back
gracefully instead of crashing — it keeps the original string as the label.

---

## Part 8 — utils/cleaners.py: The Data Cleaning Toolkit

`cleaners.py` contains reusable functions used by `02_transform.py`.  Every function
is designed to be **stateless** — it takes a DataFrame in and returns a cleaned
DataFrame out, without modifying anything else.

### normalize_nulls()
The source Excel data represents missing values in many inconsistent ways: `"null"`,
`"NULL"`, `"None"`, `"N/A"`, `"-"`, `"--"`, `"nan"`, empty string `""`.
This function replaces all of them with pandas' standard missing value `pd.NA`.

### strip_whitespace()
Removes leading and trailing spaces from every string column.  This prevents silent
bugs where `" HDFCBANK"` (with a leading space) does not match `"HDFCBANK"` in a join.
Only string columns are processed; numeric columns are untouched.

### clean_dataframe()
Calls both `strip_whitespace()` and `normalize_nulls()` in the right order.  This is
the first function called in every transform step — a standard cleaning pass.

### coerce_numeric_columns()
Takes a list of column names and converts them from strings (remember, we loaded all
Excel data as strings) to numbers using `pd.to_numeric(..., errors="coerce")`.
The `errors="coerce"` part means: if a value cannot be converted to a number (e.g.,
it is still a stray string or null), replace it with `NaN` instead of crashing.
Columns that do not exist in the DataFrame are silently skipped.

### safe_divide()
Performs division between two pandas Series (columns) safely.  If the denominator
(the number we are dividing by) is zero or missing, instead of producing `Infinity`
or raising a `ZeroDivisionError`, this function returns `NaN`.  It does this by
replacing zeros in the denominator with `NaN` before dividing — `anything / NaN`
gives `NaN` in pandas.

### parse_analysis_cell() and melt_and_parse_analysis()
The analysis data comes in a wide format where each cell contains a combined string
like `"10 Years: 21%"`.  These functions parse those strings and reshape the data.

`parse_analysis_cell()` takes one cell string and uses two regular expressions to
extract the period (10 years → "10Y") and the value (21% → 21.0).

`melt_and_parse_analysis()` handles the whole DataFrame.  It uses pandas' `melt()`
to convert the wide table (one column per metric) into a long table (one row per
metric per company), then applies `parse_analysis_cell()` to each value.

**Wide format** (before):
| company_id | compounded_sales_growth | compounded_profit_growth |
|---|---|---|
| HDFCBANK | 10 Years: 21% | 10 Years: 19% |
| HDFCBANK | 5 Years: 18% | 5 Years: 15% |

**Long format** (after):
| company_id | metric_name | period_label | value_pct |
|---|---|---|---|
| HDFCBANK | compounded_sales_growth | 10Y | 21.0 |
| HDFCBANK | compounded_profit_growth | 10Y | 19.0 |
| HDFCBANK | compounded_sales_growth | 5Y | 18.0 |

### melt_pros_cons()
Same concept as above but simpler.  The pros/cons data has one row per company with
two columns: `pros` and `cons`.  This function melts it into two rows per company
with columns: `company_id`, `entry_type` ("pros" or "cons"), `description`.

---

## Part 9 — Step 1: etl/01_extract.py (The Extract Stage)

This is the first script you run.  Its job is simple: read the Excel files and save
them as CSVs.  But it also does one important thing: **validate the data**.

### Reading Excel files
All Excel files are read with two important settings:
- `header=EXCEL_HEADER_ROW` (= 1): The first row of every Excel file is a title line
  added by Bluestock Fintech.  Row index 1 (the second row) has the actual column
  names.  Setting `header=1` tells pandas to skip row 0 and use row 1 as headers.

- `dtype=str`: Every single column is read as a string, even columns that look like
  numbers.  This is intentional — we let Step 2 (Transform) decide how to convert
  each column.  If we let pandas auto-detect types, it might misinterpret some values.

### Column contracts
The script defines a dictionary called `REQUIRED_COLUMNS` that lists the minimum
columns each file must have.  Before saving, `validate_columns()` checks that every
required column is present.  If any column is missing, the script stops immediately
with a clear error message rather than silently producing wrong output downstream.

This is called a **fail-fast** approach — better to stop early with a clear error
than to continue and produce corrupted data in the database.

### Saving raw CSVs
After reading and validating each Excel file, the script saves it as a CSV file in
`data/raw/` using `df.to_csv(..., encoding="utf-8-sig")`.  The `utf-8-sig` encoding
adds a special marker at the start of the file (called a BOM — Byte Order Mark) that
tells Excel and other tools the file uses UTF-8 encoding, so special characters
(like ₹ or company names with non-ASCII characters) display correctly.

### Why save as CSV?
Each ETL stage is independently re-runnable.  If Step 2 has a bug, you can fix it
and re-run just Step 2 without re-reading the Excel files from scratch.  This saves
time and makes debugging easier.

---

## Part 10 — Step 2: etl/02_transform.py (The Transform Stage)

This is the most complex script.  It reads the raw CSVs, cleans everything, computes
new metrics, restructures the data into the star schema format, and writes 8 clean
CSVs ready for the database.

### What is a star schema?
A **star schema** is a database design pattern.  It has:
- **Dimension tables** — lookup tables that describe "who" and "when"
- **Fact tables** — the actual measurements/numbers, linked to dimensions

In our case:
- `dim_company` — the list of 92 companies (who)
- `dim_year` — the list of 18 fiscal years (when)
- `fact_profit_loss`, `fact_balance_sheet`, etc. — the financial numbers (what)

Every fact table row says: "For THIS company, in THIS year, here are the numbers."
It references `dim_company` for the company and `dim_year` for the year.

### transform_companies()
Reads the raw companies CSV, renames the `id` column to `symbol` (since the company
identifier is actually the NSE stock ticker symbol, e.g. "HDFCBANK"), converts
numeric columns (face value, book value, ROCE, ROE), drops useless columns
(logo URL, chart link), and removes duplicate companies.  Result: `dim_company.csv`

### transform_profit_loss(), transform_balance_sheet(), transform_cash_flow()
These three follow the same pattern:
1. Call `clean_dataframe()` to strip whitespace and fix nulls
2. Call `_attach_year_columns()` to parse the year strings (via `year_parser.py`)
3. Call `coerce_numeric_columns()` to convert money values from strings to floats
4. Compute derived metrics using `safe_divide()`

The derived metrics are:
- **Net Profit Margin %** = (Net Profit / Sales) × 100
  — What percentage of every rupee earned becomes profit
- **Expense Ratio %** = (Expenses / Sales) × 100
  — What percentage of revenue is spent on costs
- **Interest Coverage** = Operating Profit / Interest
  — How many times can operating profit cover interest payments (below 1.5 = danger)
- **Debt to Equity** = Borrowings / (Equity Capital + Reserves)
  — How much debt the company has relative to shareholder equity
- **Free Cash Flow** = Operating Activity + Investing Activity
  — Actual cash left over after running the business and making capital investments

### build_dim_year()
This is a clever step.  Instead of hardcoding the list of fiscal years, the code
**discovers** all unique years by combining the year columns from all three temporal
fact tables (profit_loss, balance_sheet, cash_flow).

It then:
1. Removes duplicates (so "FY2024" from profit_loss and "FY2024" from balance_sheet
   become one row in dim_year)
2. Sorts them chronologically (FY2012, FY2013, ..., FY2024, then TTM last)
3. Assigns a sequential `year_id` (1, 2, 3, ...) and `sort_order` column

This `year_id` is the **surrogate key** — an arbitrary number that uniquely identifies
each year.  Fact tables store this number instead of the year label string, which is
more efficient for database joins.

### _attach_year_id()
After `dim_year` is built, each fact table needs to be updated to use `year_id`
numbers instead of year label strings.  This is done by a **left join** — for each
row in the fact table, look up its `year_label` in `dim_year` and attach the
corresponding `year_id`.

### transform_analysis() and transform_pros_cons()
These use `cleaners.py` to restructure the wide-format source data into long format
(as described in Part 8 above).

### The execution order matters
The orchestrator function `transform_all()` runs steps in a specific order:
1. Transform all raw datasets independently
2. Build `dim_year` from the union of years across all fact tables
3. Attach `year_id` to each fact table
4. Save all 8 clean CSVs

Step 2 cannot happen before Step 1.  Step 3 cannot happen before Step 2.  This
dependency ordering is why they cannot be parallelised.

---

## Part 11 — sql/schema.sql: The Database Blueprint

`schema.sql` is a SQL file that defines the structure of every table in the database.
It is applied either manually (`psql -d nifty100_dw -f sql/schema.sql`) or
automatically by `03_load.py --create-schema`.

### Utility function: set_updated_at()
A PostgreSQL function (written in PL/pgSQL — PostgreSQL's scripting language) that
automatically sets the `updated_at` column to the current timestamp whenever any row
is updated.  Every table has a **trigger** that calls this function on every UPDATE.
This means we never have to manually set `updated_at` in our Python code.

### dim_company
```sql
CREATE TABLE IF NOT EXISTS dim_company (
    symbol       VARCHAR(20)   PRIMARY KEY,
    company_name VARCHAR(255)  NOT NULL,
    ...
);
```
The primary key is `symbol` — the NSE ticker like "HDFCBANK".  This is called a
**natural key** (a real-world identifier) as opposed to an artificial surrogate key.
It is used as the `company_id` in every fact table.

### dim_year
```sql
CREATE TABLE IF NOT EXISTS dim_year (
    year_id    INTEGER  PRIMARY KEY GENERATED BY DEFAULT AS IDENTITY,
    year_label VARCHAR(20) NOT NULL,
    ...
    CONSTRAINT uq_dim_year_label UNIQUE (year_label)
);
```
Here the primary key is a surrogate integer `year_id`, auto-generated by PostgreSQL
(`GENERATED BY DEFAULT AS IDENTITY`).  We use a surrogate key here because "TTM"
has no natural numeric representation.  The `UNIQUE` constraint on `year_label`
ensures no two rows can have the same label.

### Fact tables
Each fact table follows this pattern:
```sql
CREATE TABLE IF NOT EXISTS fact_profit_loss (
    fact_id    BIGINT   PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    company_id VARCHAR(20) NOT NULL REFERENCES dim_company (symbol),
    year_id    INTEGER     REFERENCES dim_year (year_id),
    sales      NUMERIC(18, 2),
    ...
    CONSTRAINT uq_fact_pl_company_year UNIQUE (company_id, year_id)
);
```

Key points:
- `fact_id` is a surrogate primary key, auto-generated
- `company_id REFERENCES dim_company (symbol)` — this is the **foreign key
  constraint** that says every company_id here must exist in dim_company
- `UNIQUE (company_id, year_id)` — this unique constraint is what makes upsert
  possible.  The upsert says "if a row with this (company_id, year_id) already exists,
  update it; otherwise insert it."  PostgreSQL uses this constraint to detect conflicts.
- Financial figures are stored as `NUMERIC(18, 2)` — up to 18 digits, 2 decimal places
- Computed ratios are stored as `DOUBLE PRECISION` — unlimited range float

### Indexes
Each fact table has database **indexes** on `company_id` and `year_id`.  An index is
a data structure PostgreSQL maintains that makes lookups much faster.  Without an
index, finding all rows for "HDFCBANK" would require scanning every row in the table.
With an index, PostgreSQL can jump directly to the relevant rows.

---

## Part 12 — Step 3: etl/03_load.py (The Load Stage)

This script reads the 8 clean CSVs and loads them into PostgreSQL.  It is the most
technically complex part of the ETL.

### get_engine()
Creates a single SQLAlchemy engine that manages the database connection pool.
`pool_pre_ping=True` means before using a connection from the pool, SQLAlchemy runs
a quick test query (`SELECT 1`) to verify the connection is still alive.  This
prevents silent failures after the database restarts or the network drops.

### create_schema()
Drops all existing tables (using `DROP TABLE ... CASCADE`) then recreates them by
executing the contents of `schema.sql`.  This is called when you run the script with
`--create-schema`.

The DROP step is critical — without it, `CREATE TABLE IF NOT EXISTS` would silently
skip recreating tables that already exist, meaning schema changes would never take
effect (this was Error 1 in the ETL_ERRORS_AND_FIXES document).

### _clean_records()
Converts a pandas DataFrame to a list of plain Python dictionaries that SQLAlchemy
can insert into the database.  The key thing it does is replace all `NaN`, `NaT`
(not-a-time), and `pd.NA` values with Python's `None` — because `None` becomes SQL
`NULL`, while `NaN` is a float concept that PostgreSQL does not understand for
non-float columns.

### upsert_table()
This is the core loading function.  Here is what it does step by step:

1. **Reflect the table** — uses SQLAlchemy's `MetaData().reflect()` to read the
   actual column structure of the target table from PostgreSQL.  This way, if the
   schema changes, the code adapts automatically.

2. **Find common columns** — compares the DataFrame's columns against the database
   table's columns.  Only columns that exist in both are loaded.  Extra columns in
   the DataFrame are ignored; missing columns get `NULL` in the database.

3. **Drop duplicates** — removes rows that share the same conflict key within the
   DataFrame.  This prevents the "ON CONFLICT DO UPDATE command cannot affect row a
   second time" error (Error 3 in ETL_ERRORS_AND_FIXES).

4. **Determine update columns** — figures out which columns to update on conflict.
   Primary key columns and "skip" columns (like `created_at` — we never want to
   overwrite the creation timestamp) are excluded.

5. **Batch insert** — splits the records into chunks of 500 rows and sends one INSERT
   statement per batch.  Each INSERT uses PostgreSQL's `ON CONFLICT DO UPDATE` syntax:
   ```sql
   INSERT INTO fact_profit_loss (company_id, year_id, sales, ...)
   VALUES (...), (...), ...
   ON CONFLICT (company_id, year_id)
   DO UPDATE SET
       sales = EXCLUDED.sales,
       ...,
       updated_at = NOW();
   ```
   `EXCLUDED` is a PostgreSQL keyword that refers to the row that was proposed for
   insertion but was blocked by the conflict.

### insert_replace_table()
Used for `fact_pros_cons` and `fact_documents`.  These tables have no natural
business key to upsert on (pros/cons are just text descriptions, not uniquely
identifiable by any single column).  Instead of upsert, we use **DELETE + INSERT**:
delete all rows for each company that appears in the new data, then insert fresh rows.
This guarantees the data is always current with no duplicates.

### load_all()
The orchestrator.  Runs the load in foreign-key dependency order:
1. Load `dim_company` first (fact tables depend on it)
2. Load `dim_year` second (fact tables depend on it)
3. After loading dimensions, query PostgreSQL for the list of valid company symbols
4. Filter every fact DataFrame to remove companies not in `dim_company` (prevents FK
   violations like the ULTRACEMCO error — Error 4 in ETL_ERRORS_AND_FIXES)
5. Load all 6 fact tables

---

## Part 13 — dashboard/db.py: Database Queries for the Dashboard

`db.py` is shared by all four dashboard pages.  It contains every SQL query the
dashboard needs, wrapped in Python functions.

### get_engine()
Creates a single SQLAlchemy engine for the dashboard.  Uses a module-level variable
`_engine` to ensure only one engine is ever created, no matter how many times
`get_engine()` is called.  This is called a **singleton pattern**.

### @st.cache_data(ttl=300)
Every query function is decorated with `@st.cache_data(ttl=300)`.  This is
Streamlit's caching system.  When a cached function is called:
- First call: runs the query, stores the result in memory
- Subsequent calls with the same arguments: returns the stored result instantly,
  without hitting the database

`ttl=300` means the cache expires after 300 seconds (5 minutes).  After that, the
next call will re-query the database.  This makes the dashboard fast — switching
between companies does not re-query if the same company was viewed recently.

### SQL queries
Each function uses a **parameterised query** with `:sym` as the placeholder:
```python
q = "SELECT ... FROM fact_profit_loss WHERE company_id = :sym"
pd.read_sql(text(q), engine, params={"sym": symbol})
```
The `:sym` is replaced by the actual symbol value safely, preventing **SQL injection**
attacks (where malicious input could modify the query).

The queries use **JOIN** to combine fact tables with dimension tables:
```sql
SELECT dy.year_label, pl.sales, pl.net_profit
FROM fact_profit_loss pl
JOIN dim_year dy ON pl.year_id = dy.year_id
WHERE pl.company_id = :sym
ORDER BY dy.sort_order
```
This join brings in the human-readable `year_label` ("FY2024") from `dim_year` using
the numeric `year_id` foreign key.  The result comes back as a pandas DataFrame,
ready to pass directly to Plotly and Streamlit.

---

## Part 14 — dashboard/app.py: The Streamlit Entry Point

`app.py` is the file you run to start the dashboard (`python -m streamlit run dashboard/app.py`).

It does three things:
1. Configures the page (title, icon, layout width)
2. Renders the sidebar with a radio button for navigation
3. Based on which page the user selected, imports and calls the `render()` function
   of the corresponding page module

```python
page = st.sidebar.radio("Navigate", ["🏠 Overview", "📊 P&L Trends", ...])

if page == "🏠 Overview":
    from dashboard.pages.overview import render
    render()
```

Each page is a separate Python file with a single `render()` function.  This keeps
each page's code isolated and easy to work on independently.

---

## Part 15 — The Four Dashboard Pages

### Page 1: overview.py — Company Overview
- A `st.selectbox` dropdown lets the user pick any of the 92 companies
- Calls `load_companies()` from `db.py` to get all company details
- Shows four metric cards (`st.metric`) for Face Value, Book Value, ROCE %, ROE %
- Calls `load_analysis()` and builds a grouped bar chart using Plotly
  (`plotly.graph_objects.Figure` with `go.Bar` traces) showing CAGR growth rates
  across periods (10Y, 5Y, 3Y, 1Y, TTM) for each metric
- Calls `load_pros_cons()` and displays pros in a left column, cons in a right column

### Page 2: profit_loss.py — P&L Trends
- Same company selector
- Calls `load_profit_loss()` — gets all years of P&L data for the company
- Splits data into historical years (excludes TTM) for trend charts and TTM separately
- **Chart 1**: Combined bar + line chart (bars for Sales and Expenses, line for Net
  Profit) using `plotly.graph_objects` — requires mixing chart types on one figure
- **Chart 2 & 3**: Two line charts side by side using `plotly.express.line()` —
  OPM % and NPM % trends
- **Chart 4**: Bar chart for EPS with colour gradient using `plotly.express.bar()`
- **Chart 5**: Line chart for Interest Coverage with a horizontal reference line at
  1.5 (below which a company is in the danger zone for meeting interest payments)
- Raw data table in an `st.expander` (collapsed by default)

### Page 3: balance_sheet.py — Balance Sheet & Cash Flow
- **Chart 1**: Grouped bars for Total Assets vs Total Liabilities
- **Chart 2**: Stacked bars showing funding mix — Equity Capital, Reserves, Borrowings
  stacked on top of each other to show how the company is financed
- **Chart 3**: Debt-to-Equity ratio line chart with a reference line at D/E = 1
- **Chart 4**: Grouped bars for three cash flow categories (Operating, Investing,
  Financing) with a dotted white line for Net Cash Flow
- **Chart 5**: Free Cash Flow bar chart where positive values are coloured green and
  negative values are coloured red — immediately shows which years cash was generated
  vs burned

### Page 4: compare.py — Compare Companies
- Uses `st.multiselect` (select multiple items) limited to 2–5 companies
- Calls `load_compare_pl()` and `load_compare_bs()` which query for multiple companies
  at once using `WHERE company_id = ANY(:syms)`
- All charts use `plotly.express` with `color="company_id"` — Plotly automatically
  assigns a different colour to each company and adds a legend
- The final section shows a "Latest Year Snapshot" table — for each selected company,
  it finds the most recent historical year's data and displays them side by side,
  making it easy to compare companies at a glance

---

## Part 16 — How Everything is Connected (The Full Data Flow)

This section traces a single piece of data — say, **HDFCBANK's net profit for FY2024**
— through every step of the project.

**Step 1 (Extract):**
`profitandloss.xlsx` contains a row: `company_id=HDFCBANK, year="Mar 2024",
net_profit="67,448"` (stored as a string with a comma).
`01_extract.py` reads this file, validates the columns, and writes an identical row
to `data/raw/profit_loss_raw.csv`.

**Step 2 (Transform):**
`02_transform.py` reads `profit_loss_raw.csv`.
- `clean_dataframe()` strips whitespace, normalises nulls
- `_attach_year_columns()` → `parse_year_string("Mar 2024")` → returns
  `(2024, "FY2024", False)`; the year column becomes three columns:
  `fiscal_year=2024, year_label="FY2024", is_ttm=False`
- `coerce_numeric_columns()` converts `"67,448"` → ... wait, actually pandas'
  `pd.to_numeric()` handles comma-formatted numbers if they are already clean.
  If not, they become `NaN` and get cleaned in the prior step.
  The value becomes `float 67448.0`
- `safe_divide(net_profit, sales)` computes `net_profit_margin_pct`
- `build_dim_year()` assigns `year_id=13` (say) to "FY2024"
- `_attach_year_id()` adds `year_id=13` to HDFCBANK's FY2024 row
- The row is written to `data/clean/fact_profit_loss.csv`

**Step 3 (Load):**
`03_load.py` reads `fact_profit_loss.csv`.
- The row `{company_id: "HDFCBANK", year_id: 13, net_profit: 67448.0, ...}` is in
  the records list
- `upsert_table()` sends it to PostgreSQL:
  ```sql
  INSERT INTO fact_profit_loss (company_id, year_id, net_profit, ...)
  VALUES ('HDFCBANK', 13, 67448.0, ...)
  ON CONFLICT (company_id, year_id) DO UPDATE SET net_profit = 67448.0, ...
  ```
- PostgreSQL stores the row permanently

**Dashboard (Query):**
User opens the dashboard, selects HDFCBANK, goes to P&L Trends.
- `load_profit_loss("HDFCBANK")` runs:
  ```sql
  SELECT dy.year_label, pl.net_profit, ...
  FROM fact_profit_loss pl
  JOIN dim_year dy ON pl.year_id = dy.year_id
  WHERE pl.company_id = 'HDFCBANK'
  ORDER BY dy.sort_order
  ```
- Result comes back as a pandas DataFrame with `year_label="FY2024"` and
  `net_profit=67448.0`
- Plotly plots it as a green line on the net profit chart
- Streamlit renders the chart in the browser

---

## Part 17 — Key Design Decisions and Why They Were Made

**Why store computed metrics in the database instead of computing them in the dashboard?**
Computing things like net profit margin in SQL or Python at query time would mean
doing the calculation on every dashboard load.  Storing them in the database means
the calculation is done once during the ETL and the dashboard just reads the result.
This makes the dashboard faster and ensures that the same formula is used consistently
everywhere.

**Why use a star schema instead of one big table?**
A star schema avoids repeating the company name and year label in every single row of
every fact table.  Instead, the fact tables store small integer IDs and the actual
names are in the dimension tables.  This saves storage and makes updates easy — if a
company's name changes, you update one row in `dim_company` and all fact tables
automatically reflect it.

**Why upsert instead of delete-and-reload?**
Upsert (`ON CONFLICT DO UPDATE`) means the pipeline is safe to re-run at any time.
If you run it daily to pick up new data, only changed rows are updated — the rest are
left untouched.  Delete-and-reload would wipe everything and reinsert, which takes
longer and creates a window where the database has no data (risky for a live dashboard).

**Why batch inserts (500 rows at a time)?**
Sending all 1,164 rows of `fact_profit_loss` in a single INSERT statement would require
keeping all 1,164 rows in memory simultaneously in both Python and PostgreSQL.  Batching
at 500 rows keeps memory usage predictable and allows the database to commit partial
progress if something goes wrong.

**Why cache dashboard queries with @st.cache_data?**
Without caching, every time a user changes the selected company, Streamlit would
re-query PostgreSQL from scratch.  With caching, the result is stored for 5 minutes.
If the same company is selected again within 5 minutes, the cached result is returned
instantly.  This is especially important for the Compare page where multiple companies
are queried simultaneously.

---

## Part 18 — Summary

This project demonstrates a complete, production-quality data engineering workflow:

| What | How |
|---|---|
| Source data | Excel files from Bluestock Fintech (Screener.in data) |
| Extract | pandas reads Excel, validates columns, writes raw CSVs |
| Transform | Cleaning, type coercion, year parsing, metric computation, reshaping |
| Load | SQLAlchemy upserts into PostgreSQL star schema |
| Database | PostgreSQL with 2 dimension tables + 6 fact tables + triggers + indexes |
| Dashboard | 4-page Streamlit app with Plotly interactive charts |
| Data integrity | FK constraints, unique constraints, duplicate filtering, FK validation |
| Re-runnability | Full upsert pipeline — safe to run multiple times without duplicating data |
| Configuration | Centralised settings.py + dotenv for credentials |
| Observability | Structured logging to console + file with timestamps and module names |

The end result is a platform where anyone can select any of the 92 Nifty 100 companies
and immediately see their full financial history — revenues, profits, margins, debts,
and cash flows — going back up to 13 years, with the ability to compare multiple
companies side by side on any metric.
