// Power Query M — fact_profit_loss

let
    Source = PostgreSQL.Database("localhost", "nifty100_dw",
        [Query = "
            SELECT
                fpl.fact_id,
                fpl.company_id,
                fpl.year_id,
                CAST(fpl.sales                AS float) AS sales,
                CAST(fpl.expenses             AS float) AS expenses,
                CAST(fpl.operating_profit     AS float) AS operating_profit,
                CAST(fpl.opm_percentage       AS float) AS opm_percentage,
                CAST(fpl.other_income         AS float) AS other_income,
                CAST(fpl.interest             AS float) AS interest,
                CAST(fpl.depreciation         AS float) AS depreciation,
                CAST(fpl.profit_before_tax    AS float) AS profit_before_tax,
                CAST(fpl.tax_percentage       AS float) AS tax_percentage,
                CAST(fpl.net_profit           AS float) AS net_profit,
                CAST(fpl.eps                  AS float) AS eps,
                CAST(fpl.dividend_payout      AS float) AS dividend_payout,
                fpl.net_profit_margin_pct,
                fpl.expense_ratio_pct,
                fpl.interest_coverage,
                fpl.asset_turnover,
                fpl.return_on_assets
            FROM fact_profit_loss fpl
        "]
    ),
    NumericCols = {"sales","expenses","operating_profit","opm_percentage",
                   "other_income","interest","depreciation","profit_before_tax",
                   "tax_percentage","net_profit","eps","dividend_payout",
                   "net_profit_margin_pct","expense_ratio_pct","interest_coverage",
                   "asset_turnover","return_on_assets"},
    ChangedTypes = Table.TransformColumnTypes(
        Source,
        List.Transform(NumericCols, each {_, type number})
    )
in
    ChangedTypes
