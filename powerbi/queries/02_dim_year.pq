// Power Query M — dim_year
// year_date = March 31 of fiscal_year (Indian FY end), NULL for TTM.
// Mark dim_year as the Date Table in Power BI using the year_date column
// to enable DATEADD / time-intelligence DAX functions.

let
    Source = PostgreSQL.Database("localhost", "nifty100_dw",
        [Query = "
            SELECT year_id, fiscal_year, year_label, is_ttm,
                   is_half_year, quarter, sort_order, year_date
            FROM dim_year
            ORDER BY sort_order
        "]
    ),
    ChangedTypes = Table.TransformColumnTypes(Source, {
        {"year_id",      Int64.Type},
        {"fiscal_year",  Int64.Type},
        {"sort_order",   Int64.Type},
        {"is_ttm",       type logical},
        {"is_half_year", type logical},
        {"year_date",    type date}
    })
in
    ChangedTypes
