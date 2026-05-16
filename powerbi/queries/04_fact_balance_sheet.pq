// Power Query M — fact_balance_sheet

let
    Source = PostgreSQL.Database("localhost", "nifty100_dw",
        [Query = "
            SELECT
                fact_id, company_id, year_id,
                CAST(equity_capital    AS float) AS equity_capital,
                CAST(reserves          AS float) AS reserves,
                CAST(borrowings        AS float) AS borrowings,
                CAST(other_liabilities AS float) AS other_liabilities,
                CAST(total_liabilities AS float) AS total_liabilities,
                CAST(fixed_assets      AS float) AS fixed_assets,
                CAST(cwip              AS float) AS cwip,
                CAST(investments       AS float) AS investments,
                CAST(other_asset       AS float) AS other_asset,
                CAST(total_assets      AS float) AS total_assets,
                debt_to_equity,
                equity_ratio
            FROM fact_balance_sheet
        "]
    )
in
    Source
