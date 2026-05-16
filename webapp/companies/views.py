from django.shortcuts import render, get_object_or_404
from django.db.models import Q
from .models import (
    DimCompany, FactProfitLoss, FactBalanceSheet,
    FactCashFlow, FactAnalysis, FactMLScore, FactProsCons, FactDocument,
)


def index(request):
    """Homepage — company selector with sector filter."""
    sector   = request.GET.get("sector", "")
    search   = request.GET.get("q", "")
    companies = DimCompany.objects.all().order_by("company_name")

    if sector:
        companies = companies.filter(sector=sector)
    if search:
        companies = companies.filter(
            Q(company_name__icontains=search) | Q(symbol__icontains=search)
        )

    sectors = (
        DimCompany.objects.exclude(sector__isnull=True)
        .values_list("sector", flat=True)
        .distinct()
        .order_by("sector")
    )

    return render(request, "companies/index.html", {
        "companies": companies,
        "sectors":   list(sectors),
        "selected_sector": sector,
        "search": search,
    })


def company_detail(request, symbol):
    """Company detail page — charts + key metrics."""
    company = get_object_or_404(DimCompany, pk=symbol)

    pl_data = (
        FactProfitLoss.objects
        .filter(company=company)
        .select_related("year")
        .order_by("year__sort_order")
    )
    bs_data = (
        FactBalanceSheet.objects
        .filter(company=company)
        .select_related("year")
        .order_by("year__sort_order")
    )
    cf_data = (
        FactCashFlow.objects
        .filter(company=company)
        .select_related("year")
        .order_by("year__sort_order")
    )
    analysis = FactAnalysis.objects.filter(company=company)
    pros_cons = FactProsCons.objects.filter(company=company)
    docs      = FactDocument.objects.filter(company=company).order_by("-fiscal_year")[:5]

    try:
        ml_score = FactMLScore.objects.filter(company=company).latest("computed_at")
    except FactMLScore.DoesNotExist:
        ml_score = None

    # Serialise chart data for Chart.js (JSON-safe)
    def _chart_data(qs, year_field="year__year_label", *value_fields):
        labels = []
        series = {f: [] for f in value_fields}
        for row in qs:
            labels.append(getattr(row.year, "year_label", ""))
            for f in value_fields:
                val = getattr(row, f, None)
                series[f].append(float(val) if val is not None else None)
        return {"labels": labels, **series}

    pl_chart = _chart_data(
        pl_data, "year__year_label",
        "sales", "net_profit", "net_profit_margin_pct",
    )
    bs_chart = _chart_data(
        bs_data, "year__year_label",
        "total_assets", "total_liabilities", "debt_to_equity",
    )
    cf_chart = _chart_data(
        cf_data, "year__year_label",
        "operating_activity", "investing_activity", "free_cash_flow",
    )

    return render(request, "companies/company_detail.html", {
        "company":   company,
        "ml_score":  ml_score,
        "pros":      pros_cons.filter(entry_type="pros"),
        "cons":      pros_cons.filter(entry_type="cons"),
        "docs":      docs,
        "analysis":  analysis,
        "pl_chart":  pl_chart,
        "bs_chart":  bs_chart,
        "cf_chart":  cf_chart,
        "pl_latest": pl_data.filter(year__is_ttm=False).last(),
        "bs_latest": bs_data.filter(year__is_ttm=False).last(),
    })


def sector_overview(request):
    """Sector-level comparison view."""
    sectors = (
        DimCompany.objects.exclude(sector__isnull=True)
        .values_list("sector", flat=True)
        .distinct()
        .order_by("sector")
    )
    return render(request, "companies/sector_overview.html", {"sectors": list(sectors)})
