# Power BI — Nifty 100 Financial Analytics

## Connection Setup

### 1. Install PostgreSQL ODBC Driver
Download and install: https://www.postgresql.org/ftp/odbc/versions/

### 2. Connect Power BI to PostgreSQL
1. Open Power BI Desktop
2. **Home → Get Data → PostgreSQL database**
3. Server: `localhost` (or your server IP)
4. Database: `nifty100_dw`
5. Choose **Import** mode (not DirectQuery — our dataset is small enough)

### 3. Load Tables
Use the M queries in `/queries/*.pq`:
- Open **Transform Data** → **New Source → Blank Query**
- Open **Advanced Editor**, paste the query content, click **Done**
- Name the query to match the table name (e.g. `dim_company`)

### 4. Create Relationships in Model View
```
dim_company[symbol]  ←→  fact_profit_loss[company_id]
dim_company[symbol]  ←→  fact_balance_sheet[company_id]
dim_company[symbol]  ←→  fact_cash_flow[company_id]
dim_company[symbol]  ←→  fact_analysis[company_id]
dim_company[symbol]  ←→  fact_ml_scores[company_id]
dim_year[year_id]    ←→  fact_profit_loss[year_id]
dim_year[year_id]    ←→  fact_balance_sheet[year_id]
dim_year[year_id]    ←→  fact_cash_flow[year_id]
```

### 5. Add DAX Measures
Copy the contents of `measures.dax` and create each measure:
- Click a table in the **Fields** pane
- **Home → New Measure** → paste each measure block

---

## 7 Dashboard Pages

| # | Page | Key Visuals |
|---|------|-------------|
| 1 | **Executive Summary** | KPI cards: Revenue, Net Profit, ROCE, ROE. Sector treemap. Health label donut |
| 2 | **P&L Trends** | Revenue vs Expenses bar, NPM % line, EPS trend, Interest Coverage gauge |
| 3 | **Balance Sheet** | Total Assets vs Liabilities clustered bar, D/E ratio line, Funding mix stacked bar |
| 4 | **Cash Flow** | Operating/Investing/Financing stacked bar, Free Cash Flow waterfall, FCF consistency |
| 5 | **Growth & CAGR** | 10Y/5Y/3Y/TTM CAGR bars per company, Sector CAGR comparison matrix |
| 6 | **Company Health Scores** | ML score scatter (growth vs profitability), Health label bar, Top/Bottom 10 |
| 7 | **Sector Deep Dive** | Sector-level aggregates, cross-sector ROCE/ROE/NPM comparison |

### Recommended Slicers (add to all pages)
- **Company** slicer — `dim_company[company_name]` (searchable)
- **Sector** slicer — `dim_company[sector]`
- **Year** slicer — `dim_year[year_label]` sorted by `sort_order`

### Conditional Formatting Tips
- **D/E Ratio**: Red ≥ 3, Amber 1–3, Green < 1
- **NPM %**: Red < 5%, Amber 5–12%, Green > 12%
- **Health Label**: Use background color from `dim_health_label[color_hex]`
