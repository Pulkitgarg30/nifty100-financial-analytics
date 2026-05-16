from rest_framework import serializers
from companies.models import (
    DimCompany, FactProfitLoss, FactBalanceSheet,
    FactCashFlow, FactAnalysis, FactMLScore, FactProsCons,
)


class CompanyListSerializer(serializers.ModelSerializer):
    class Meta:
        model  = DimCompany
        fields = [
            "symbol", "company_name", "sector", "sub_sector",
            "roce_pct", "roe_pct", "face_value", "book_value",
        ]


class CompanyDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model  = DimCompany
        fields = "__all__"


class ProfitLossSerializer(serializers.ModelSerializer):
    year_label   = serializers.CharField(source="year.year_label",  read_only=True)
    fiscal_year  = serializers.IntegerField(source="year.fiscal_year", read_only=True)

    class Meta:
        model  = FactProfitLoss
        fields = [
            "fact_id", "year_label", "fiscal_year",
            "sales", "expenses", "operating_profit", "opm_percentage",
            "interest", "depreciation", "profit_before_tax", "tax_percentage",
            "net_profit", "eps", "dividend_payout",
            "net_profit_margin_pct", "expense_ratio_pct", "interest_coverage",
            "asset_turnover", "return_on_assets",
        ]


class BalanceSheetSerializer(serializers.ModelSerializer):
    year_label  = serializers.CharField(source="year.year_label",  read_only=True)
    fiscal_year = serializers.IntegerField(source="year.fiscal_year", read_only=True)

    class Meta:
        model  = FactBalanceSheet
        fields = [
            "fact_id", "year_label", "fiscal_year",
            "equity_capital", "reserves", "borrowings",
            "total_liabilities", "total_assets",
            "debt_to_equity", "equity_ratio",
        ]


class CashFlowSerializer(serializers.ModelSerializer):
    year_label  = serializers.CharField(source="year.year_label",  read_only=True)
    fiscal_year = serializers.IntegerField(source="year.fiscal_year", read_only=True)

    class Meta:
        model  = FactCashFlow
        fields = [
            "fact_id", "year_label", "fiscal_year",
            "operating_activity", "investing_activity", "financing_activity",
            "net_cash_flow", "free_cash_flow", "cash_conversion_ratio",
        ]


class AnalysisSerializer(serializers.ModelSerializer):
    class Meta:
        model  = FactAnalysis
        fields = ["metric_name", "period_label", "value_pct"]


class MLScoreSerializer(serializers.ModelSerializer):
    class Meta:
        model  = FactMLScore
        fields = [
            "computed_at", "overall_score", "health_label",
            "profitability_score", "growth_score", "leverage_score",
            "cashflow_score", "dividend_score", "trend_score",
        ]


class ProsConsSerializer(serializers.ModelSerializer):
    class Meta:
        model  = FactProsCons
        fields = ["entry_type", "description"]


class CompanyFullSerializer(serializers.ModelSerializer):
    """Full company payload including latest financials and ML score."""
    profit_loss   = serializers.SerializerMethodField()
    balance_sheet = serializers.SerializerMethodField()
    cash_flow     = serializers.SerializerMethodField()
    analysis      = AnalysisSerializer(source="factanalysis_set", many=True, read_only=True)
    ml_score      = serializers.SerializerMethodField()
    pros_cons     = ProsConsSerializer(source="factprosconsset", many=True, read_only=True)

    class Meta:
        model  = DimCompany
        fields = [
            "symbol", "company_name", "about_company", "website",
            "sector", "sub_sector", "face_value", "book_value",
            "roce_pct", "roe_pct",
            "profit_loss", "balance_sheet", "cash_flow",
            "analysis", "ml_score", "pros_cons",
        ]

    def get_profit_loss(self, obj):
        qs = FactProfitLoss.objects.filter(company=obj).select_related("year").order_by("year__sort_order")
        return ProfitLossSerializer(qs, many=True).data

    def get_balance_sheet(self, obj):
        qs = FactBalanceSheet.objects.filter(company=obj).select_related("year").order_by("year__sort_order")
        return BalanceSheetSerializer(qs, many=True).data

    def get_cash_flow(self, obj):
        qs = FactCashFlow.objects.filter(company=obj).select_related("year").order_by("year__sort_order")
        return CashFlowSerializer(qs, many=True).data

    def get_ml_score(self, obj):
        try:
            score = FactMLScore.objects.filter(company=obj).latest("computed_at")
            return MLScoreSerializer(score).data
        except FactMLScore.DoesNotExist:
            return None
