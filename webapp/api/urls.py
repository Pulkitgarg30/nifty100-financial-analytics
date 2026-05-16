from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r"companies", views.CompanyViewSet, basename="company")

urlpatterns = [
    path("",         include(router.urls)),
    path("sectors/", views.SectorListView.as_view(),     name="sector-list"),
    path("scores/",  views.MLScoreRankingView.as_view(), name="score-ranking"),
]
