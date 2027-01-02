import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
# This runner binds to loopback and is used behind the Cloudflare Tunnel.
os.environ.setdefault("TRUST_CLOUDFLARE_CLIENT_IP", "True")

def _invalidate_portal_sessions():
    try:
        import django
        django.setup()
        from django.contrib.sessions.models import Session
        from apps.accounts.sessions import rotate_server_boot_id

        rotate_server_boot_id()
        Session.objects.all().delete()
    except Exception:
        # Never block supervisor startup/shutdown if cache/DB is momentarily unreachable.
        pass


def main():
    from pathlib import Path
    # Rotate once in the supervisor BEFORE spawning workers so all workers share one new boot ID.
    _invalidate_portal_sessions()
    try:
        enabled = Path(__file__).resolve().parents[1] / "runtime-logs/web-cluster/enabled"
        if os.environ.get("OSHI_CLUSTER", "1" if enabled.exists() else "0") == "1":
            from web_cluster import run
            run()
            return
        worker_count = max(1, int(os.environ.get("WINDOWS_BACKEND_WORKERS", "4")))
        try:
            import uvicorn
        except ImportError:
            uvicorn = None

        if uvicorn is not None and worker_count > 1:
            # Uvicorn's process manager gives the no-Docker Windows deployment true
            # multi-worker concurrency while keeping one loopback origin for Cloudflare.
            uvicorn.run(
                "config.asgi:application",
                host="127.0.0.1",
                port=8000,
                workers=worker_count,
                proxy_headers=True,
                forwarded_allow_ips="127.0.0.1",
                timeout_keep_alive=5,
                limit_concurrency=max(1000, worker_count * 250),
                log_level="info",
            )
            return

        from waitress import serve

        application = get_wsgi_application()
        serve(
            application,
            listen="127.0.0.1:8000",
            threads=max(4, int(os.environ.get("WAITRESS_THREADS", "16"))),
            connection_limit=max(100, int(os.environ.get("WAITRESS_CONNECTION_LIMIT", "1000"))),
            channel_timeout=max(30, int(os.environ.get("WAITRESS_CHANNEL_TIMEOUT", "120"))),
            trusted_proxy="127.0.0.1",
            trusted_proxy_headers={"x-forwarded-for", "x-forwarded-proto"},
            clear_untrusted_proxy_headers=True,
        )
    finally:
        _invalidate_portal_sessions()


if __name__ == "__main__":
    main()
