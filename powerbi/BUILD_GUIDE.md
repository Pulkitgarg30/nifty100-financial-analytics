# Power BI Build Guide — 7 Dashboards

## Step 0 — One-time Setup (do this once, reuse across all 7 files)

### Connect to PostgreSQL
1. Open Power BI Desktop
2. **Home → Get Data → PostgreSQL database**
3. Server: `localhost`, Database: `nifty100_dw`
4. **Data Connectivity mode: Import**
5. Select all tables: `dim_company`, `dim_year`, `dim_sector`, `dim_health_label`, `fact_profit_loss`, `fact_balance_sheet`, `fact_cash_flow`, `fact_analysis`, `fact_ml_scores`, `fact_pros_cons`, `fact_documents`
6. Click Load

### Set Relationships (Model View)
Go to **Model view** (left sidebar icon). Create these relationships by dragging:

| From | → | To |
|---|---|---|
| fact_profit_loss[company_id] | → | dim_company[symbol] |
| fact_profit_loss[year_id] | → | dim_year[year_id] |
| fact_balance_sheet[company_id] | → | dim_company[symbol] |
| fact_balance_sheet[year_id] | → | dim_year[year_id] |
| fact_cash_flow[company_id] | → | dim_company[symbol] |
| fact_cash_flow[year_id] | → | dim_year[year_id] |
| fact_analysis[company_id] | → | dim_company[symbol] |
| fact_ml_scores[company_id] | → | dim_company[symbol] |
| fact_pros_cons[company_id] | → | dim_company[symbol] |
| dim_company[sector] | → | dim_sector[sector_name] |

All are **Many-to-One**, **Single direction**.

### Add All DAX Measures
1. Click on `fact_profit_loss` table in Fields pane
2. **Home → New Measure**
3. Paste each measure from `all_measures.dax`
4. Repeat for measures under `fact_balance_sheet`, `fact_cash_flow`, `fact_analysis`, `fact_ml_scores`, `dim_company`

---

## Dashboard 1 — Executive Market Overview
**File:** `powerbi/01_executive_overview.pbix`

### Page 1.1 — Market Snapshot
| Add This Visual | How |
|---|---|
| **Card** "Total Companies" | Fields: `[Total Companies]` measure |
| **Card** "Avg ROE" | Fields: `[Avg ROE All]` measure |
| **Card** "Excellent Companies" | Fields: `[Companies Excellent]` measure |
| **Card** "Weak/Poor Companies" | Fields: `[Companies Weak or Poor]` measure |
| **Donut Chart** Sector Distribution | Legend: `dim_company[sector]`, Values: `[Total Companies]` |
| **Bar Chart** Health Label Distribution | X: `fact_ml_scores[health_label]`, Y: Count |
| **Bar Chart** Top 10 by ROE | Y: `dim_company[company_name]`, X: `[ROE]`. Add Top N filter = 10 by `[ROE]` |
| **Bar Chart** Bottom 10 by Growth | Y: `dim_company[company_name]`, X: `[Sales CAGR 3Y]`. Add Bottom N filter = 10 |
| **Matrix** Sector OPM Heatmap | Rows: `dim_company[sector]`, Columns: `dim_year[year_label]`, Values: `[OPM %]`. Add conditional formatting on Values: green↑ red↓ |

### Page 1.2 — Sector Performance
| Add This Visual | How |
|---|---|
| **Clustered Bar** Sector Revenue | Axis: `dim_year[year_label]`, Legend: `dim_company[sector]`, Values: `SUM(fact_profit_loss[sales])`. Filter: last 5 years |
| **Scatter** Sector Profitability | X: `[Sales CAGR 3Y]`, Y: `[ROE]`, Size: `[Latest Sales]`, Legend: `dim_company[sector]` |
| **Matrix** Sector Scorecard | Rows: `dim_company[sector]`, Values: `[OPM %]`, `[Debt to Equity Latest]`, `[ROE]`, `[Health Score]`, `[Companies in Sector]` |
| **Treemap** Sector Revenue | Group: `dim_company[sector]`, Values: `[Latest Sales]`, add color by `[Sector Avg Health Score]` |

### Page 1.3 — YoY Growth Tracker
| Add This Visual | How |
|---|---|
| **Line Chart** Total Revenue | X: `dim_year[year_label]`, Y: `[Total Nifty Revenue]` |
| **Area Chart** Total Net Profit | X: `dim_year[year_label]`, Y: `[Total Nifty Net Profit]` |
| **Slicer** Year | Field: `dim_year[year_label]`, Style: Between (range) |
| **Slicer** Company | Field: `dim_company[company_name]`, Style: Dropdown, Multi-select ON |

---

## Dashboard 2 — Company Deep Dive
**File:** `powerbi/02_company_deep_dive.pbix`

**IMPORTANT:** Add this slicer on EVERY page:
- **Slicer** → Field: `dim_company[company_name]` → Style: Dropdown → Single select

### Page 2.1 — Financial Summary
| Add This Visual | How |
|---|---|
| **Card** Company Name | `[Selected Company Name]` |
| **Gauge** Health Score | Value: `[Health Score]`, Min: 0, Max: 100. Conditional color zones via Format |
| **Card** Health Label | `[Health Label]` |
| **Combo Chart** Revenue vs Profit | Shared axis: `dim_year[year_label]`. Column Y: `SUM(fact_profit_loss[sales])`. Line Y: `SUM(fact_profit_loss[net_profit])` |
| **Line Chart** OPM % Trend | X: `dim_year[year_label]`, Y: `[OPM %]`. Add constant line at sector avg |
| **Bar Chart** EPS Trend | X: `dim_year[year_label]`, Y: `SUM(fact_profit_loss[eps])` |
| **Table** Key Metrics | Rows: `dim_year[year_label]`. Columns: sales, net_profit, `[OPM %]`, eps, dividend_payout |
| **4 Cards** CAGR | `[Sales CAGR 10Y]`, `[Sales CAGR 5Y]`, `[Sales CAGR 3Y]`, `[Sales CAGR TTM]` |

### Page 2.2 — Balance Sheet Health
| Add This Visual | How |
|---|---|
| **Line Chart** D/E Trend | X: `dim_year[year_label]`, Y: `[Debt to Equity]`. Add constant line at 1.0 |
| **100% Stacked Bar** Asset Mix | X: `dim_year[year_label]`, Y: fixed_assets, investments, other_asset (each as % of total_assets) |
| **Area Chart** Borrowings vs Reserves | X: `dim_year[year_label]`, Y1: borrowings, Y2: reserves |
| **Bar Chart** Total Asset Growth | X: `dim_year[year_label]`, Y: `SUM(fact_balance_sheet[total_assets])` |
| **Matrix** Balance Sheet Summary | Rows: `dim_year[year_label]`, Values: equity_capital, reserves, borrowings, total_assets. Filter: last 8 years |
| **Line Chart** Equity Ratio | X: `dim_year[year_label]`, Y: `[Equity Ratio]` |

### Page 2.3 — Cash Flow Analysis
| Add This Visual | How |
|---|---|
| **Clustered Bar** Cash Flow Components | X: `dim_year[year_label]`. Y1: operating_activity (green), Y2: investing_activity (blue), Y3: financing_activity (orange) |
| **Line Chart** Free Cash Flow | X: `dim_year[year_label]`, Y: `[Free Cash Flow]`. Conditional format: green if positive |
| **Line Chart** Cash Conversion | X: `dim_year[year_label]`, Y: `[Cash Conversion Ratio]`. Constant line at 1.0 |
| **Dual Line** Operating vs Net Profit | X: `dim_year[year_label]`, Y1: operating_activity, Y2: net_profit |
| **Table** Cash Flow Detail | Rows: `dim_year[year_label]`, Values: operating_activity, investing_activity, financing_activity, net_cash_flow |

### Page 2.4 — Growth & Returns
| Add This Visual | How |
|---|---|
| **Bar Chart** Revenue YoY Growth | X: `dim_year[year_label]`, Y: `[Revenue YoY Growth %]`. Conditional format: green if positive |
| **Bar Chart** Profit YoY Growth | X: `dim_year[year_label]`, Y: `[Profit YoY Growth %]` |
| **Line Chart** ROE vs Sector Avg | X: `dim_year[year_label]`, Y1: `[ROE]`, Y2: `[Avg ROE All]` |
| **Combo** Dividend vs EPS | X: `dim_year[year_label]`. Bar: dividend_payout. Line: eps |
| **Radar Chart** CAGR Radar | Values: `[Sales CAGR 5Y]`, `[Profit CAGR 5Y]`, `[Stock CAGR 5Y]`, `[ROE]` |
| **Table** Return Metrics | Rows: `dim_year[year_label]`, Values: `[ROE]`, `[ROCE]`, `[Return on Assets %]`. Last 5 years |

---

## Dashboard 3 — Sector Comparison
**File:** `powerbi/03_sector_comparison.pbix`

### Page 3.1 — Sector vs Sector
| Add This Visual | How |
|---|---|
| **Slicer** Sector | Field: `dim_company[sector]`, Multi-select ON |
| **Clustered Bar** Revenue by Sector | X: `dim_year[year_label]`, Legend: `dim_company[sector]`, Y: `SUM(fact_profit_loss[sales])`. Last 5 years |
| **Line Chart** OPM Comparison | X: `dim_year[year_label]`, Legend: `dim_company[sector]`, Y: `[OPM %]` |
| **Line Chart** D/E Comparison | X: `dim_year[year_label]`, Legend: `dim_company[sector]`, Y: `[Debt to Equity]` |
| **Matrix** Sector Scorecard | Rows: `dim_company[sector]`, Values: `[Health Score]`, `[ROE]`, `[OPM %]`, `[Sales CAGR 3Y]`, `[Companies in Sector]` |

### Page 3.2 — Companies Within Sector
| Add This Visual | How |
|---|---|
| **Slicer** Sector | Single-select dropdown |
| **Table** Company List | Columns: company_name, `[Health Score]`, `[Health Label]`, `[OPM %]`, `[Debt to Equity Latest]`, `[Sales CAGR 3Y]` |
| **Bar Chart** Revenue Ranking | Y: `dim_company[company_name]`, X: `[Latest Sales]`. Sort descending |
| **Bar Chart** Health Score Ranking | Y: `dim_company[company_name]`, X: `[Health Score]`. Sort descending |
| **Grouped Bar** OPM Comparison | X: `dim_company[company_name]`, Legend: `dim_year[year_label]`, Y: `[OPM %]`. Filter: last 3 years |

### Page 3.3 — Sector Trends
| Add This Visual | How |
|---|---|
| **Slicer** Year Range | Field: `dim_year[fiscal_year]`, Style: Between |
| **Line Chart** Revenue Growth | X: `dim_year[year_label]`, Legend: `dim_company[sector]`, Y: `SUM(fact_profit_loss[sales])` |
| **Line Chart** OPM % by Sector | X: `dim_year[year_label]`, Legend: `dim_company[sector]`, Y: `[OPM %]` |
| **Stacked Bar** Health Label Count | X: `dim_company[sector]`, Legend: `fact_ml_scores[health_label]`, Y: Count |

---

## Dashboard 4 — Financial Health Scorecard
**File:** `powerbi/04_health_scorecard.pbix`

### Page 4.1 — Leaderboard
| Add This Visual | How |
|---|---|
| **Slicer** Company | Multi-select |
| **Slicer** Sector | Dropdown |
| **Button Slicer** Health Label | Field: `fact_ml_scores[health_label]`, Style: Buttons |
| **Table** Leaderboard | Columns: rank (add Index column in Power Query), company_name, sector, `[Health Score]`, `[Health Label]`, `[OPM %]`, `[Debt to Equity Latest]`, `[Sales CAGR 3Y]`, `[ROE]` |
| **Histogram** Score Distribution | Use a Bar Chart. X: bins (create calculated column: `FLOOR(overall_score, 10)`), Y: Count |
| **Box Plot** Score by Sector | Use a Box and Whisker visual (get from AppSource). X: sector, Y: overall_score |
| **Table** Needs Attention | Filter: health_label IN ("WEAK","POOR"). Columns: company_name, `[Health Score]`, `[Health Label]` |

### Page 4.2 — Scorecard Breakdown
| Add This Visual | How |
|---|---|
| **Slicer** Company | Single-select |
| **Radar Chart** Score Breakdown | Values: `[Profitability Score]`, `[Growth Score]`, `[Leverage Score]`, `[Cashflow Score]`, `[Dividend Score]`, `[Trend Score]` |
| **Table** Pros | Filter: fact_pros_cons[entry_type] = "pros". Columns: description |
| **Table** Cons | Filter: fact_pros_cons[entry_type] = "cons". Columns: description |
| **Bar Chart** Peer Comparison | Y: `dim_company[company_name]`, X: `[Health Score]`. Filter to same sector, show top 3 + bottom 3 + selected |

---

## Dashboard 5 — Growth & Valuation Analytics
**File:** `powerbi/05_growth_analytics.pbix`

### Page 5.1 — Revenue & Profit Growth
| Add This Visual | How |
|---|---|
| **Slicer** Company (multi) + Year Range | |
| **Waterfall Chart** YoY Revenue | Category: `dim_year[year_label]`, Y: `[Revenue YoY Growth %]` |
| **Scatter** 5Y CAGR Quadrant | X: `[Sales CAGR 5Y]`, Y: `[Profit CAGR 5Y]`, Size: `[Latest Sales]`, Legend: `dim_company[sector]`. Add constant lines at X=10, Y=10 |
| **Table** Consistent Growers | Filter: `[Consistent Revenue Grower Flag]` = 1. Columns: company_name, `[Sales CAGR 5Y]`, `[Sales CAGR 3Y]` |
| **Grouped Bar** CAGR Comparison | X: `dim_company[company_name]`, Values: `[Sales CAGR 10Y]`, `[Sales CAGR 5Y]`, `[Sales CAGR 3Y]`, `[Sales CAGR TTM]` |

### Page 5.2 — Margin Evolution
| Add This Visual | How |
|---|---|
| **Matrix** OPM Heatmap | Rows: `dim_company[company_name]`, Columns: `dim_year[year_label]`, Values: `[OPM %]`. Conditional format: red <10, yellow 10-20, green >20 |
| **Line Chart** NPM Trend | X: `dim_year[year_label]`, Legend: `dim_company[company_name]`, Y: `[Net Profit Margin %]` |
| **Area Chart** Expense Ratio | X: `dim_year[year_label]`, Y: `[Expense Ratio %]` |
| **Bar Chart** Margin Improvers | Y: `dim_company[company_name]`, X: `[OPM % Improvement 3Y]`. Sort desc |
| **Line Chart** Interest Coverage | X: `dim_year[year_label]`, Y: `[Interest Coverage]`. Constant lines at 2.0 and 3.0 |

### Page 5.3 — EPS & Earnings Quality
| Add This Visual | How |
|---|---|
| **Bar Chart** EPS CAGR Ranking | Y: `dim_company[company_name]`, X: `[Profit CAGR 3Y]`. Sort desc |
| **Scatter** EPS vs Cash Conversion | X: `[Profit CAGR 3Y]`, Y: `[Cash Conversion Ratio]`, Label: company_name |
| **Matrix** Earnings Consistency | Rows: `dim_company[company_name]`, Columns: `dim_year[year_label]`, Values: net_profit. Red = negative |

---

## Dashboard 6 — Debt & Leverage Monitor
**File:** `powerbi/06_debt_leverage.pbix`

### Page 6.1 — Leverage Snapshot
| Add This Visual | How |
|---|---|
| **Matrix** D/E Heatmap | Rows: `dim_company[company_name]`, Columns: `dim_year[year_label]`, Values: `[Debt to Equity]`. Red >2, yellow 1-2, green <1 |
| **Clustered Bar** Borrowings Trend | Filter Top 10 by borrowings. X: `dim_year[year_label]`, Legend: company_name, Y: borrowings |
| **Scatter** D/E vs Coverage | X: `[Debt to Equity Latest]`, Y: `[Interest Coverage]`, Label: company_name. Add quadrant lines |
| **Table** Debt-Free Companies | Filter: `[Debt Free Flag]` = "Debt Free". Columns: company_name, sector, `[ROE]`, `[ROCE]` |
| **Bar Chart** D/E YoY Change | Y: `dim_company[company_name]`, X: `[D/E YoY Change]`. Top 10 biggest increase |
| **Bar Chart** Interest Coverage Ranking | Y: `dim_company[company_name]`, X: `[Interest Coverage]`. Sort desc |

### Page 6.2 — Debt Trajectory
| Add This Visual | How |
|---|---|
| **Slicer** Company (single select) | |
| **Line Chart** Borrowings Over Time | X: `dim_year[year_label]`, Y: borrowings |
| **Dual Line** Reserves vs Borrowings | X: `dim_year[year_label]`, Y1: reserves, Y2: borrowings |
| **Bar Chart** Debt Repayment Signal | X: `dim_year[year_label]`, Y: financing_activity. Green if negative (paying back) |

---

## Dashboard 7 — Dividend & Shareholder Returns
**File:** `powerbi/07_dividend_returns.pbix`

### Page 7.1 — Dividend Analysis
| Add This Visual | How |
|---|---|
| **Bar Chart** Dividend Payout Ranking | Y: `dim_company[company_name]`, X: AVG(dividend_payout). Top 20. Sort desc |
| **Table** Consistent Payers | Filter: `[Consistent Dividend Payer Flag]` = 1. Columns: company_name, sector, AVG(dividend_payout) |
| **Scatter** Payout vs EPS Growth | X: AVG(dividend_payout), Y: `[Profit CAGR 3Y]`, Label: company_name |
| **Line Chart** Dividend Trend | X: `dim_year[year_label]`, Legend: `dim_company[company_name]`, Y: dividend_payout |
| **Slicer** Year Range | |

### Page 7.2 — Shareholder Value
| Add This Visual | How |
|---|---|
| **Line Chart** EPS Compounding | X: `dim_year[year_label]`, Legend: `dim_company[company_name]`, Y: eps |
| **Bar Chart** ROE Comparison | X: `dim_company[company_name]`, Values: `[ROE Last Year]`, `[ROE]` |
| **Table** Stock CAGR | Columns: company_name, `[Stock CAGR 10Y]`, `[Stock CAGR 5Y]`, `[Stock CAGR 3Y]` |
| **Radar Chart** Value Creation | Values: `[ROE]`, `[Profit CAGR 5Y]`, `[Stock CAGR 5Y]`, `[FCF Positive Years %]` |

---

## Tips
- Sort all year axes by `dim_year[sort_order]` (not alphabetically)
- Use **Format → Conditional formatting** for traffic-light colors on tables
- Radar chart is not built-in — install **"Radar Chart"** from Power BI AppSource (free)
- Box plot — install **"Box and Whisker chart"** from AppSource
- Save each dashboard as a separate `.pbix` file in the `powerbi/` folder
