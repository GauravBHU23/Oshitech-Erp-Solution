from django.conf import settings
from django.contrib import admin
from django.http import JsonResponse
from django.db import connection
from django.core.cache import cache
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from apps.accounts.admin_auth import secure_admin_login

secure_admin_login(admin.site)


def health(_request):
    return readiness(_request)


def readiness(_request):
    checks = {"database": False, "cache": False}
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            checks["database"] = cursor.fetchone() == (1,)
    except Exception:
        pass
    try:
        checks["cache"] = bool(cache.add("__oshitech_readiness__", "ok", timeout=5) or cache.get("__oshitech_readiness__") == "ok")
    except Exception:
        pass
    ready = all(checks.values())
    return JsonResponse({"status": "ready" if ready else "not_ready", "checks": checks}, status=200 if ready else 503)


def version(_request):
    return JsonResponse({"service": "oshitech-api", "release": settings.RELEASE_VERSION})


urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("api/health/", health),
    path("api/ready/", readiness),
    path("api/version/", version),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.schools.urls")),
    path("api/v1/academics/", include("apps.academics.urls")),
    path("api/v1/", include("apps.teachers.urls")),
    path("api/v1/", include("apps.students.urls")),
    path("api/v1/exams/", include("apps.exams.urls")),
    path("api/v1/", include("apps.attendance.urls")),
    path("api/v1/", include("apps.campus.urls")),
    path("api/v1/stre/", include("apps.stre.urls")),
    path("api/v1/", include("apps.subscriptions.urls")),
    path("api/v1/", include("apps.core.urls")),
]

if settings.DEBUG:
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    ]

if settings.ENABLE_SILK:
    urlpatterns += [path("silk/", include("silk.urls", namespace="silk"))]
