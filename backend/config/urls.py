from django.conf import settings
from django.contrib import admin
from django.http import JsonResponse, HttpResponseRedirect
from django.db import connection
from django.core.cache import cache
from django.urls import include, path, re_path
from django.views.decorators.csrf import csrf_exempt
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


def app_version(_request):
    import os

    def _int_env(name, default):
        try:
            return int(os.environ.get(name, str(default)).strip() or default)
        except ValueError:
            return default

    apk_url = os.environ.get("ANDROID_APK_URL", "").strip()
    if apk_url and not apk_url.startswith("https://"):
        apk_url = ""
    return JsonResponse({
        "platform": "android",
        "latest_version_code": _int_env("ANDROID_LATEST_VERSION_CODE", 1),
        "latest_version_name": os.environ.get("ANDROID_LATEST_VERSION_NAME", "1.0.0").strip() or "1.0.0",
        "min_version_code": _int_env("ANDROID_MIN_VERSION_CODE", 1),
        "force_update": os.environ.get("ANDROID_FORCE_UPDATE", "false").strip().lower() in ("1", "true", "yes"),
        "apk_url": apk_url,
        "play_store_url": os.environ.get("ANDROID_PLAY_STORE_URL", "https://play.google.com/store/apps/details?id=in.oshitech.erp").strip(),
        "release_notes": os.environ.get("ANDROID_RELEASE_NOTES", "").strip(),
    })


@csrf_exempt
def _redirect_duplicated_api_prefix(request, rest):
    """A mobile build shipped with API_BASE_URL already including /api/v1, which the
    client then appends /api/v1/... to again — keep those installs working with a
    redirect rather than forcing everyone to reinstall before the prefix is fixed.
    preserve_request=True sends a 307, not a 302, so a POST like login is replayed
    as a POST with its body intact, not silently downgraded to GET. This view only
    ever issues a redirect (never reads or touches session/cookie state), and the
    real target view still runs its own CSRF check — csrf_exempt here just stops
    Django's generic middleware from rejecting the redirect itself beforehand."""
    return HttpResponseRedirect(f"/api/v1/{rest}", preserve_request=True)


urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    re_path(r"^api/v1/api/v1/(?P<rest>.*)$", _redirect_duplicated_api_prefix),
    path("api/health/", health),
    path("api/ready/", readiness),
    path("api/version/", version),
    path("api/app-version/", app_version),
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
