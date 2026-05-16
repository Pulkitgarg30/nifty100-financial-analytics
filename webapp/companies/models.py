"""
Unmanaged Django models that map to the PostgreSQL data warehouse tables.
Django does NOT run migrations for these — the schema is managed by sql/schema.sql.
"""

from django.db import models


class DimCompany(models.Model):
    symbol        = models.CharField(max_length=20, primary_key=True)
    company_name  = models.CharField(max_length=255)
    about_company = models.TextField(null=True, blank=True)
    website       = models.URLField(max_length=500, null=True, blank=True)
    nse_profile   = models.URLField(max_length=500, null=True, blank=True)
    bse_profile   = models.URLField(max_length=500, null=True, blank=True)
    face_value    = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    book_value    = models.DecimalField(max_digits=12, decimal_places=2, null=True)
    roce_pct      = models.DecimalField(max_digits=8,  decimal_places=4, null=True)
    roe_pct       = models.DecimalField(max_digits=8,  decimal_places=4, null=True)
    sector        = models.CharField(max_length=100, null=True, blank=True)
    sub_sector    = models.CharField(max_length=100, null=True, blank=True)
    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)

    class Meta:
        managed  = False
        db_table = "dim_company"
        ordering = ["company_name"]

    def __str__(self):
        return f"{self.symbol} — {self.company_name}"


class DimYear(models.Model):
    year_id      = models.IntegerField(primary_key=True)
    fiscal_year  = models.SmallIntegerField(null=True)
    year_label   = models.CharField(max_length=20)
    is_ttm       = models.BooleanField(default=False)
    sort_order   = models.IntegerField(null=True)

    class Meta:
        managed  = False
        db_table = "dim_year"
        ordering = ["sort_order"]

    def __str__(self):
        return self.year_label


class FactProfitLoss(models.Model):
    fact_id               = models.BigAutoField(primary_key=True)
    company               = models.ForeignKey(DimCompany, on_delete=models.CASCADE, db_column="company_id")
    year                  = models.ForeignKey(DimYear,    on_delete=models.SET_NULL, null=True, db_column="year_id")
    sales                 = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    expenses              = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    operating_profit      = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    opm_percentage        = models.DecimalField(max_digits=15, decimal_places=4, null=True)
    other_income          = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    interest              = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    depreciation          = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    profit_before_tax     = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    tax_percentage        = models.DecimalField(max_digits=10, decimal_places=4, null=True)
    net_profit            = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    eps                   = models.DecimalField(max_digits=15, decimal_places=4, null=True)
    dividend_payout       = models.DecimalField(max_digits=10, decimal_places=4, null=True)
    net_profit_margin_pct = models.FloatField(null=True)
    expense_ratio_pct     = models.FloatField(null=True)
    interest_coverage     = models.FloatField(null=True)
    asset_turnover        = models.FloatField(null=True)
    return_on_assets      = models.FloatField(null=True)

    class Meta:
        managed  = False
        db_table = "fact_profit_loss"

    def __str__(self):
        return f"{self.company_id} / {self.year_id}"


class FactBalanceSheet(models.Model):
    fact_id           = models.BigAutoField(primary_key=True)
    company           = models.ForeignKey(DimCompany, on_delete=models.CASCADE, db_column="company_id")
    year              = models.ForeignKey(DimYear,    on_delete=models.SET_NULL, null=True, db_column="year_id")
    equity_capital    = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    reserves          = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    borrowings        = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    other_liabilities = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    total_liabilities = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    fixed_assets      = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    cwip              = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    investments       = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    other_asset       = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    total_assets      = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    debt_to_equity    = models.FloatField(null=True)
    equity_ratio      = models.FloatField(null=True)
    book_value_per_share = models.FloatField(null=True)

    class Meta:
        managed  = False
        db_table = "fact_balance_sheet"


class FactCashFlow(models.Model):
    fact_id               = models.BigAutoField(primary_key=True)
    company               = models.ForeignKey(DimCompany, on_delete=models.CASCADE, db_column="company_id")
    year                  = models.ForeignKey(DimYear,    on_delete=models.SET_NULL, null=True, db_column="year_id")
    operating_activity    = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    investing_activity    = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    financing_activity    = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    net_cash_flow         = models.DecimalField(max_digits=18, decimal_places=2, null=True)
    free_cash_flow        = models.FloatField(null=True)
    cash_conversion_ratio = models.FloatField(null=True)

    class Meta:
        managed  = False
        db_table = "fact_cash_flow"


class FactAnalysis(models.Model):
    fact_id      = models.BigAutoField(primary_key=True)
    company      = models.ForeignKey(DimCompany, on_delete=models.CASCADE, db_column="company_id")
    metric_name  = models.CharField(max_length=100)
    period_label = models.CharField(max_length=10)
    value_pct    = models.DecimalField(max_digits=10, decimal_places=4, null=True)

    class Meta:
        managed  = False
        db_table = "fact_analysis"


class FactMLScore(models.Model):
    score_id            = models.BigAutoField(primary_key=True)
    company             = models.ForeignKey(DimCompany, on_delete=models.CASCADE, db_column="company_id")
    computed_at         = models.DateTimeField()
    overall_score       = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    profitability_score = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    growth_score        = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    leverage_score      = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    cashflow_score      = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    dividend_score      = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    trend_score         = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    health_label        = models.CharField(max_length=20, null=True)

    class Meta:
        managed  = False
        db_table = "fact_ml_scores"


class FactProsCons(models.Model):
    fact_id     = models.BigAutoField(primary_key=True)
    company     = models.ForeignKey(DimCompany, on_delete=models.CASCADE, db_column="company_id")
    entry_type  = models.CharField(max_length=4)
    description = models.TextField()

    class Meta:
        managed  = False
        db_table = "fact_pros_cons"


class FactDocument(models.Model):
    fact_id           = models.BigAutoField(primary_key=True)
    company           = models.ForeignKey(DimCompany, on_delete=models.CASCADE, db_column="company_id")
    fiscal_year       = models.SmallIntegerField(null=True)
    annual_report_url = models.TextField(null=True)

    class Meta:
        managed  = False
        db_table = "fact_documents"
