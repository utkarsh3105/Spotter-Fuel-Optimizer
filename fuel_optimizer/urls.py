from django.urls import path

from fuel_optimizer.views import RouteOptimizationView


urlpatterns = [
    path(
        "optimize-route/",
        RouteOptimizationView.as_view(),
        name="optimize-route"
    ),
]