// Power Query M — fact_cash_flow

let
    Source = PostgreSQL.Database("localhost", "nifty100_dw",
        [Query = "
            SELECT
                fact_id, company_id, year_id,
                CAST(operating_activity  AS float) AS operating_activity,
                CAST(investing_activity  AS float) AS investing_activity,
                CAST(financing_activity  AS float) AS financing_activity,
                CAST(net_cash_flow       AS float) AS net_cash_flow,
                free_cash_flow,
                cash_conversion_ratio
            FROM fact_cash_flow
        "]
    )
in
    Source
