# ETL Pipeline — Errors We Got & How We Fixed Them

This file explains every major error that came up while building this project —
in plain, simple language.  No jargon left unexplained.  If you are reading this
for the first time, you will understand exactly what went wrong, why it went wrong,
and how it was fixed.

---

## A quick background before we start

This project has a pipeline that does three things in order:

```
Step 1: 01_extract.py   → Reads Excel files and saves them as CSV files
Step 2: 02_transform.py → Cleans the data and does calculations
Step 3: 03_load.py      → Takes the clean data and puts it into a PostgreSQL database
```

The database has 8 tables:
- **2 dimension tables** — `dim_company` (list of companies) and `dim_year` (list of years)
- **6 fact tables** — the actual financial numbers: profit/loss, balance sheet, cash flow, etc.

The fact tables are linked to the dimension tables.  For example, every row in
`fact_profit_loss` must have a valid company from `dim_company` and a valid year from
`dim_year`.  This link is called a **foreign key** — PostgreSQL enforces it strictly.

Now here are all the errors, one by one.

---

## Error 1 — We changed the database design but nothing changed in the actual database

### What was happening

We were running the pipeline and getting errors about data not fitting into the
database columns.  So we opened `sql/schema.sql` (the file that defines the structure
of the database), fixed the column types, and ran the pipeline again.

But the **exact same error kept coming back**.  Over and over.  Even though we had
clearly fixed it in the file.

### Why was this happening?

Think of `schema.sql` like a blueprint for building a house.  The blueprint says:
"Build a room that is 10 feet wide."

Now imagine the house is already built.  If you change the blueprint to say
"Build a room that is 20 feet wide" — the existing house does NOT automatically
change.  The blueprint change only matters when you build a **new** house.

The same thing was happening with our database.  The tables were already created.
Our `schema.sql` used this command to create each table:

```sql
CREATE TABLE IF NOT EXISTS fact_profit_loss ( ... );
```

The important part is **"IF NOT EXISTS"**.  PostgreSQL reads this as:

> "Hey, does this table already exist?  Yes?  Then do nothing.  Don't touch it.
> Don't change any column types.  Just skip this entire statement."

So every time we ran the pipeline, PostgreSQL saw the tables already existed and
completely ignored our changes to `schema.sql`.  The old, broken column types stayed.

### How we fixed it

We added a **DROP TABLE** step at the start of the schema creation process.
"DROP TABLE" means "delete this table completely."

So now the process is:
1. Delete all existing tables (DROP)
2. Create them fresh from the updated `schema.sql` (CREATE)

The code we added in `etl/03_load.py`:

```python
drop_sql = """
DROP TABLE IF EXISTS fact_pros_cons, fact_documents, fact_analysis,
    fact_cash_flow, fact_balance_sheet, fact_profit_loss,
    dim_year, dim_company CASCADE;
DROP FUNCTION IF EXISTS set_updated_at CASCADE;
"""
# First delete everything
with engine.begin() as conn:
    conn.execute(text(drop_sql))

# Then recreate from the updated schema.sql
with engine.begin() as conn:
    conn.execute(text(schema_path.read_text(encoding="utf-8")))
```

The word **CASCADE** at the end of DROP means "if this table has any other tables
depending on it, delete those too."  This prevents PostgreSQL from refusing to drop
a table just because another table references it.

Now when you run `python etl/03_load.py --create-schema`, it always wipes the slate
clean and builds fresh tables — so every schema change actually takes effect.

### The lesson

`CREATE TABLE IF NOT EXISTS` is great when you never want to accidentally delete
existing data.  But it is useless for making schema changes.  If you want changes to
actually apply, you must DROP the table first so it gets recreated from scratch.

---

## Error 2 — Numbers were too big to fit into the database columns

### The exact error message

```
sqlalchemy.exc.DataError: (psycopg2.errors.NumericValueOutOfRange)
numeric field overflow
DETAIL: A field with precision 8, scale 4 must round to an absolute value less than 10^4.
```

### What was happening

This error means: "You tried to store a number that is too large for this column."

### Why was this happening?

In databases, when you store a number, you often have to tell the database in advance
how big the number can get.  This is called **precision and scale**.

For example, `NUMERIC(8, 4)` means:
- **8** total digits allowed
- **4** of those digits are after the decimal point
- That leaves only **4** digits before the decimal point
- So the maximum value is **9999.9999**

The column `opm_percentage` (Operating Profit Margin %) was defined as `NUMERIC(8, 4)`.

For most companies, OPM is a percentage like `23.45` — totally fine, fits easily.

But here is the problem: **for banks and financial companies**, Screener.in stores
a completely different kind of number in that column — it stores an absolute Crore
value (like Net Interest Income) instead of a percentage.  We saw values like
**47,971** in this column for some financial companies.

47,971 has 5 digits before the decimal point, but our column only allowed 4.
PostgreSQL refused to store it and threw this error.

The same problem happened with 3 other computed columns:

| Column | What it stores | Why it could overflow |
|---|---|---|
| `net_profit_margin_pct` | (Net Profit / Sales) × 100 | If a company has huge losses, this can be a massive negative number |
| `expense_ratio_pct` | (Expenses / Sales) × 100 | If expenses far exceed sales, this can be very large |
| `interest_coverage` | Operating Profit / Interest | If interest is nearly zero, dividing by it gives a huge number |

### How we fixed it

**For `opm_percentage`** — we made the column wider so it can hold bigger numbers:

```sql
-- Before (max value: 9999.9999)
opm_percentage   NUMERIC(8, 4)

-- After (max value: 999,999,999,999.9999 — plenty of room)
opm_percentage   NUMERIC(15, 4)
```

**For the three computed metric columns** — we switched to a completely different
number type called `DOUBLE PRECISION`:

```sql
-- Before (had a fixed size limit)
net_profit_margin_pct   NUMERIC(10, 4),
expense_ratio_pct       NUMERIC(10, 4),
interest_coverage       NUMERIC(10, 4),

-- After (no size limit — can store any float value)
net_profit_margin_pct   DOUBLE PRECISION,
expense_ratio_pct       DOUBLE PRECISION,
interest_coverage       DOUBLE PRECISION,
```

Think of `DOUBLE PRECISION` like Python's regular `float` type — it can hold any
number, no matter how large or small.  There is no overflow possible.  The trade-off
is that it is slightly less precise for very long decimal numbers, but for financial
ratios and percentages, that does not matter.

We applied the same fix to:
- `debt_to_equity` in `fact_balance_sheet`
- `free_cash_flow` in `fact_cash_flow`

### The lesson

Do not use `NUMERIC(p, s)` for computed ratios or derived metrics unless you are
absolutely sure they will always stay within a fixed range.  When in doubt — especially
for anything involving division — use `DOUBLE PRECISION`.  It never overflows.

---

## Error 3 — PostgreSQL refused to update the same row twice in one go

### The exact error message

```
sqlalchemy.exc.IntegrityError: (psycopg2.errors.CardinalityViolation)
ON CONFLICT DO UPDATE command cannot affect row a second time
HINT: Ensure that no rows proposed for insertion within the same command
have duplicate constrained values.
```

### What was happening

The pipeline uses a technique called **upsert** to load data.  Upsert means:
- If the row does not exist yet → INSERT (add it)
- If the row already exists → UPDATE (overwrite it with the new values)

This is done using PostgreSQL's `ON CONFLICT DO UPDATE` feature.  It is very useful
because you can run the pipeline multiple times without getting duplicate data.

But there is a strict rule: **within a single INSERT statement, you cannot have two
rows that would conflict with each other.**

Imagine you are inserting 500 rows at once, and two of those rows are for the same
company and the same year.  PostgreSQL sees: "Row 47 wants to update company ADANIPORTS
for year 2020.  Wait — Row 61 also wants to update company ADANIPORTS for year 2020.
Which one do I keep?  I do not know.  Error."

### Why were there duplicate rows?

We found that the source Excel file for **ADANIPORTS** had its data entered twice.
Rows 47–59 contained ADANIPORTS's data for 13 different years.  Then rows 60–72
were exact copies of those same 13 rows again — same company, same years, same values.

This was a data entry mistake in the source Excel file.  Our `02_transform.py` faithfully
copied all 26 rows into `fact_profit_loss.csv` without checking for duplicates.  Then
when `03_load.py` tried to insert all 26 rows in one batch, PostgreSQL hit 13 pairs
of duplicate `(company_id, year_id)` and crashed.

### How we fixed it

We added one line in `etl/03_load.py` inside the `upsert_table()` function, right
before sending data to the database:

```python
# Remove duplicate rows that share the same conflict key.
# Without this, PostgreSQL throws an error if two rows in the same batch
# would conflict with each other.
df_to_load = df_to_load.drop_duplicates(subset=conflict_cols, keep="first")
```

`drop_duplicates` scans the DataFrame and keeps only the first occurrence of each
unique `(company_id, year_id)` pair.  If ADANIPORTS has the same year listed twice,
only the first row is kept and the duplicate is silently discarded.

This fix works for any table, not just `fact_profit_loss` — if any source data ever
has duplicates again, the pipeline will handle it automatically.

### The lesson

When using `ON CONFLICT DO UPDATE`, always deduplicate your data on the conflict key
before sending it to the database.  Source data — especially from Excel files — often
has accidental duplicates.  The database has no way to guess which duplicate you want,
so it simply refuses to proceed.

---

## Error 4 — A company existed in the financial data but not in the company list

### The exact error message

```
psycopg2.errors.ForeignKeyViolation: insert or update on table "fact_profit_loss"
violates foreign key constraint "fact_profit_loss_company_id_fkey"
DETAIL: Key (company_id)=(ULTRACEMCO) is not present in table "dim_company".
```

### What was happening

Our database has a rule called a **foreign key constraint**.  It says:

> "Every `company_id` in `fact_profit_loss` MUST also exist in `dim_company`.
> If it does not exist there, I will refuse to add the row."

Think of it like this: `dim_company` is the official guest list for a party.
`fact_profit_loss` is the food order list — every person on the food order list must
be on the guest list first.  If you try to order food for someone who was never added
to the guest list, the system rejects it.

**ULTRACEMCO** had profit/loss data in `fact_profit_loss.csv` but had no entry in
`dim_company.csv`.  This means the scraper successfully collected financial numbers for
ULTRACEMCO but failed to collect the company profile (name, website, ROCE, ROE, etc.)
at some point.  So ULTRACEMCO existed in one file but not the other.

When we tried to load `fact_profit_loss`, PostgreSQL reached ULTRACEMCO's row, checked
the guest list (`dim_company`), did not find ULTRACEMCO there, and threw this error.

Several other companies had the same problem — they appeared in fact CSVs but were
missing from `dim_company`.

### How we fixed it

After loading `dim_company` into the database, we ask PostgreSQL: "Give me the list
of all company symbols that were successfully loaded."  Then, before loading any fact
table, we filter out any rows belonging to companies that are not on that list.

```python
# Get the list of companies that were actually loaded into the database
with engine.connect() as conn:
    valid_symbols = {row[0] for row in conn.execute(text("SELECT symbol FROM dim_company"))}

def fact_df(name: str) -> pd.DataFrame:
    df = _read_clean_csv(name)
    if "company_id" in df.columns:
        before = len(df)
        df = df[df["company_id"].isin(valid_symbols)].copy()
        dropped = before - len(df)
        if dropped:
            # Log a warning so we know how many rows were skipped
            logger.warning("  %-22s — skipped %d rows with unknown company_id", name, dropped)
    return df
```

This way, ULTRACEMCO's rows are skipped with a warning in the log, and the rest of
the data loads successfully.  The pipeline does not crash — it just loads what it can.

### The lesson

Never assume that two different CSV files produced by a scraper will be perfectly
consistent with each other.  Scrapers fail, time out, or get blocked mid-run.  Always
validate foreign key references before loading, so that a partial failure in one table
does not prevent the rest of the pipeline from completing.

---

## Error 5 — The dashboard crashed when opening "View raw P&L data"

### The exact error message

```
AttributeError: The '.style' accessor requires jinja2

File "dashboard/pages/profit_loss.py", line 92, in render
    df[display_cols].set_index("year_label").style.format("{:,.2f}", na_rep="—"),
```

### What was happening

In the **P&L Trends** page of the dashboard, there is an expandable section at the
bottom called "View raw P&L data."  When you clicked on it, the entire dashboard
crashed with this error.

The same crash happened in the Balance Sheet page and the Compare page whenever
you tried to look at raw data tables.

### Why was this happening?

The code was using a pandas feature called `.style` to make the numbers look nice
in the table — adding commas to large numbers, showing `—` instead of blank cells, etc.

```python
# This line was causing the crash
df.style.format("{:,.2f}", na_rep="—")
```

Under the hood, **pandas uses a library called Jinja2** to convert the styled DataFrame
into an HTML table (with proper formatting, CSS styling, etc.).  Without Jinja2,
pandas cannot do this and throws the error.

Now here is the tricky part: **Jinja2 was installed on the machine**, so why was it
failing?

The answer is: **there were two different Python environments** on the computer.
Jinja2 was installed in one environment, but Streamlit was running in a different
Python environment — one where Jinja2 was not available.

This is a very common problem on Windows.  When Streamlit is installed, it uses
the Python at:

```
C:\Users\PULKIT GARG\AppData\Roaming\Python\Python314\Scripts\
```

This is a separate location from the regular Python installation.  Jinja2 was not
installed in that specific location, so when Streamlit's pandas tried to use it,
pandas could not find it and crashed.

Think of it like having two offices.  You put a pen in Office A.  When someone in
Office B asks for a pen, it is not there — even though the pen exists, just not
in that office.

### How we fixed it

We removed the `.style.format()` entirely and just passed the plain DataFrame
directly to `st.dataframe()`:

```python
# Before (crashed without jinja2 in Streamlit's environment)
st.dataframe(
    df[display_cols].set_index("year_label").style.format("{:,.2f}", na_rep="—"),
    use_container_width=True,
)

# After (works everywhere, no jinja2 needed)
st.dataframe(
    df[display_cols].set_index("year_label"),
    use_container_width=True,
)
```

Streamlit's `st.dataframe()` has its own built-in table renderer.  It does not use
Jinja2 at all — it handles the table display internally using its own JavaScript
components.  The table still looks clean and readable.

This fix was applied in three files:
- `dashboard/pages/profit_loss.py`
- `dashboard/pages/balance_sheet.py`
- `dashboard/pages/compare.py`

### The lesson

`pandas .style` is a convenient feature, but it is an optional feature that requires
Jinja2.  In scripts and Jupyter notebooks, this usually works fine because both pandas
and Jinja2 are installed in the same environment.  But in web apps like Streamlit,
you may be running in an isolated environment.  To be safe, let Streamlit handle
table rendering via `st.dataframe()` instead of using pandas styling.

---

## Summary of all 5 errors

| # | Where the error happened | What went wrong | How it was fixed |
|---|---|---|---|
| 1 | `03_load.py --create-schema` | Schema changes in `schema.sql` were being ignored because `CREATE TABLE IF NOT EXISTS` skips existing tables | Added `DROP TABLE CASCADE` before `CREATE TABLE` so tables are always rebuilt fresh |
| 2 | Loading `fact_profit_loss` into the database | Column precision was too small — values like 47,971 could not fit into `NUMERIC(8,4)` | Made `opm_percentage` wider (`NUMERIC(15,4)`) and changed computed ratio columns to `DOUBLE PRECISION` |
| 3 | Loading `fact_profit_loss` into the database | ADANIPORTS had 13 duplicate `(company_id, year_id)` rows in the CSV — PostgreSQL cannot update the same row twice in one batch | Added `drop_duplicates(subset=conflict_cols)` before building the INSERT batch |
| 4 | Loading `fact_profit_loss` into the database | ULTRACEMCO and other companies existed in fact CSVs but not in `dim_company` — violating the foreign key rule | After loading `dim_company`, query valid symbols from DB and filter every fact DataFrame to remove unknown companies |
| 5 | Dashboard — "View raw P&L data" expander | `pandas .style` requires Jinja2, which was not available in Streamlit's Python environment | Removed `.style.format()` and passed plain DataFrames directly to `st.dataframe()` |

---

## Final result after all fixes

The pipeline ran successfully end to end:

```
═══ LOAD START ═══
  dim_company       →   92 rows upserted
  dim_year          →   18 rows upserted
─── Loading fact tables ───
  fact_profit_loss  → 1,164 rows upserted   (99 skipped — unknown company_id)
  fact_balance_sheet→ 1,058 rows upserted   (85 skipped)
  fact_cash_flow    → 1,056 rows upserted   (96 skipped)
  fact_analysis     →    60 rows upserted   (15 skipped)
  fact_pros_cons    →    24 rows replaced   ( 2 skipped)
  fact_documents    → 1,457 rows replaced   (128 skipped)
═══ LOAD COMPLETE ═══
```

The pipeline is **idempotent** — a fancy word that means you can run it as many times
as you want and you will always get the same result.  No duplicate rows, no crashes.
