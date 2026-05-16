from django.urls import path
from . import views

app_name = "companies"

urlpatterns = [
    path("",                      views.index,          name="index"),
    path("sectors/",              views.sector_overview, name="sectors"),
    path("company/<str:symbol>/", views.company_detail, name="detail"),
]
