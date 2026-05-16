from rest_framework import viewsets, generics
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from drf_spectacular.utils import extend_schema, extend_schema_view

from companies.models import (
    DimCompany, FactProfitLoss, FactBalanceSheet,
    FactCashFlow, FactAnalysis, FactMLScore,
)
from .serializers import (
    CompanyListSerializer, CompanyDetailSerializer, CompanyFullSerializer,
    ProfitLossSerializer, BalanceSheetSerializer, CashFlowSerializer,
    AnalysisSerializer, MLScoreSerializer,
)


@extend_schema_view(
    list=extend_schema(summary="List all Nifty 100 companies"),
    retrieve=extend_schema(summary="Retrieve one company — full financial snapshot"),
)
class CompanyViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Channel partner endpoint for company data.
    GET /api/v1/companies/           — paginated company list
    GET /api/v1/companies/{symbol}/  — full company detail
    GET /api/v1/companies/{symbol}/financials/ — multi-year P&L + BS + CF
    GET /api/v1/companies/{symbol}/score/      — ML health score
    """
    queryset         = DimCompany.objects.all().order_by("company_name")
    filter_backends  = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ["sector", "sub_sector"]
    search_fields    = ["symbol", "company_name"]
    ordering_fields  = ["company_name", "roce_pct", "roe_pct"]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return CompanyDetailSerializer
        if self.action == "full":
            return CompanyFullSerializer
        return CompanyListSerializer

    @extend_schema(summary="Full financial snapshot for one company")
    @action(detail=True, methods=["get"])
    def full(self, request, pk=None):
        company = self.get_object()
        serializer = CompanyFullSerializer(company)
        return Response(serializer.data)

    @extend_schema(summary="Multi-year P&L data")
    @action(detail=True, methods=["get"])
    def profit_loss(self, request, pk=None):
        company = self.get_object()
        qs = FactProfitLoss.objects.filter(company=company).select_related("year").order_by("year__sort_order")
        return Response(ProfitLossSerializer(qs, many=True).data)

    @extend_schema(summary="Multi-year balance sheet data")
    @action(detail=True, methods=["get"])
    def balance_sheet(self, request, pk=None):
        company = self.get_object()
        qs = FactBalanceSheet.objects.filter(company=company).select_related("year").order_by("year__sort_order")
        return Response(BalanceSheetSerializer(qs, many=True).data)

    @extend_schema(summary="Multi-year cash flow data")
    @action(detail=True, methods=["get"])
    def cash_flow(self, request, pk=None):
        company = self.get_object()
        qs = FactCashFlow.objects.filter(company=company).select_related("year").order_by("year__sort_order")
        return Response(CashFlowSerializer(qs, many=True).data)

    @extend_schema(summary="CAGR analysis metrics")
    @action(detail=True, methods=["get"])
    def analysis(self, request, pk=None):
        company = self.get_object()
        qs = FactAnalysis.objects.filter(company=company)
        return Response(AnalysisSerializer(qs, many=True).data)

    @extend_schema(summary="ML health score")
    @action(detail=True, methods=["get"])
    def score(self, request, pk=None):
        company = self.get_object()
        try:
            score = FactMLScore.objects.filter(company=company).latest("computed_at")
            return Response(MLScoreSerializer(score).data)
        except FactMLScore.DoesNotExist:
            return Response({"detail": "ML score not yet computed for this company."}, status=404)


class SectorListView(generics.ListAPIView):
    """GET /api/v1/sectors/ — list of all unique sectors."""
    def list(self, request, *args, **kwargs):
        sectors = (
            DimCompany.objects.exclude(sector__isnull=True)
            .values_list("sector", flat=True)
            .distinct()
            .order_by("sector")
        )
        return Response({"sectors": list(sectors), "count": len(sectors)})


class MLScoreRankingView(generics.ListAPIView):
    """GET /api/v1/scores/ — all companies ranked by health score."""
    serializer_class = MLScoreSerializer

    def list(self, request, *args, **kwargs):
        from companies.models import FactMLScore, DimCompany
        qs = FactMLScore.objects.select_related("company").order_by("-overall_score")
        data = []
        for s in qs:
            row = MLScoreSerializer(s).data
            row["symbol"]       = s.company.symbol
            row["company_name"] = s.company.company_name
            row["sector"]       = s.company.sector
            data.append(row)
        return Response({"count": len(data), "results": data})
