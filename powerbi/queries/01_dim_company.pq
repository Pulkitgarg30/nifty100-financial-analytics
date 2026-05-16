// Power Query M — dim_company
// Paste this into Power BI Desktop: Home → Transform Data → New Source → Blank Query → Advanced Editor

let
    Source = PostgreSQL.Database("localhost", "nifty100_dw",
        [Query = "
            SELECT
                symbol,
                company_name,
                about_company,
                website,
                nse_profile,
                bse_profile,
                CAST(face_value AS float)  AS face_value,
                CAST(book_value AS float)  AS book_value,
                CAST(roce_pct   AS float)  AS roce_pct,
                CAST(roe_pct    AS float)  AS roe_pct,
                sector,
                sub_sector
            FROM dim_company
            ORDER BY company_name
        "]
    ),
    ChangedTypes = Table.TransformColumnTypes(Source, {
        {"face_value", type number},
        {"book_value", type number},
        {"roce_pct",   type number},
        {"roe_pct",    type number}
    })
in
    ChangedTypes
