// Power Query M — fact_ml_scores

let
    Source = PostgreSQL.Database("localhost", "nifty100_dw",
        [Query = "
            SELECT
                company_id,
                computed_at,
                CAST(overall_score       AS float) AS overall_score,
                CAST(profitability_score AS float) AS profitability_score,
                CAST(growth_score        AS float) AS growth_score,
                CAST(leverage_score      AS float) AS leverage_score,
                CAST(cashflow_score      AS float) AS cashflow_score,
                CAST(dividend_score      AS float) AS dividend_score,
                CAST(trend_score         AS float) AS trend_score,
                health_label
            FROM fact_ml_scores
            ORDER BY overall_score DESC
        "]
    )
in
    Source
