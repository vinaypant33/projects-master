from django.http import JsonResponse
from django.urls import path

from .views import auth, downtime, exports, kpi, users, work_orders


def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("health", health),
    path("auth/csrf", auth.csrf),
    path("auth/login", auth.login_view),
    path("auth/logout", auth.logout_view),
    path("auth/me", auth.me),
    path("work-orders", work_orders.collection),
    path("work-orders/<int:pk>", work_orders.detail),
    path("work-orders/<int:pk>/transition", work_orders.transition),
    path("kpis/overview", kpi.overview),
    path("kpis/export.csv", exports.kpi_daily),
    path("work-orders/export.csv", exports.work_orders),
    path("sites", kpi.sites),
    path("sites/<int:pk>/targets", kpi.site_targets),
    path("downtime", downtime.collection),
    path("downtime/<int:pk>/close", downtime.close),
    path("users", users.collection),
    path("users/<int:pk>", users.detail),
]
