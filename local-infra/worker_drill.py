"""Called only from isolated_read_test.py --workers."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler


def verify(root, binaries, port, password):
    project = Path(__file__).resolve().parents[1]
    backup = max((project / "runtime-logs/backups").glob("oshitech-*.dump"),
                 key=lambda p: p.stat().st_mtime)
    def pg(tool, *args):
        return subprocess.check_output(
            [str(binaries / (tool + ".exe")), "-h", "127.0.0.1", "-p", str(port),
             "-U", "qa", *args], env={**os.environ, "PGPASSWORD": password},
            stderr=subprocess.PIPE, timeout=240, text=True)
    pg("createdb", "restore_test")
    pg("pg_restore", "--exit-on-error", "--no-owner", "--no-acl", "-d",
       "restore_test", str(backup))
    counts = pg("psql", "-XAt", "-d", "restore_test", "-c",
                "select (select count(*) from pg_tables where schemaname='public'), count(*) from django_migrations")
    if min(map(int, counts.strip().split("|"))) < 1:
        raise RuntimeError("Empty restore")
    print("Restored", backup.name, "tables|migrations", counts.strip(), flush=True)
    # Workers use the empty postgres database, never the restored data.
    children = []
    opener = build_opener(ProxyHandler({}))
    start = time.monotonic()
    try:
        for i in range(4):
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                endpoint = sock.getsockname()[1]
            proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()),
                                     str(endpoint), str(root), str(port)],
                                    cwd=project / "backend")
            children.append((proc, endpoint))
        waiting = dict(children)
        while waiting:
            for proc, endpoint in list(waiting.items()):
                if proc.poll() is not None or time.monotonic() - start > 300:
                    raise RuntimeError("Worker startup failed")
                try:
                    with opener.open(f"http://127.0.0.1:{endpoint}/api/ready/", timeout=2) as r:
                        if r.status == 200:
                            print("Ready", proc.pid, round(time.monotonic()-start, 2), flush=True)
                            del waiting[proc]
                except OSError:
                    pass
            time.sleep(.25)
        print("Within 90 seconds", time.monotonic()-start <= 90, flush=True)
    finally:
        for proc, _ in children:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=20)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    import uvicorn
    from django.conf import settings
    cfg = settings.DATABASES["default"]
    if cfg["HOST"] != "127.0.0.1" or str(cfg["PORT"]) != sys.argv[3] or cfg["USER"] != "qa":
        raise RuntimeError("Expected temporary cluster")
    cfg.update(CONN_MAX_AGE=0, CONN_HEALTH_CHECKS=True, OPTIONS={"pool": {
        "min_size": 1, "max_size": 8, "max_waiting": 16, "timeout": 5, "max_idle": 60}})
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    settings.MEDIA_ROOT = Path(sys.argv[2]) / "media"
    settings.EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
    settings.DEBUG = False
    from config.asgi import application
    import asyncio
    slots = asyncio.Semaphore(6)

    async def bounded(scope, receive, send):
        async def tagged(event):
            if event["type"] == "http.response.start":
                event["headers"] = list(event["headers"]) + [(b"x-drill-worker", sys.argv[1].encode())]
            await send(event)
        async with slots:
            await application(scope, receive, tagged)

    uvicorn.run(bounded, host="127.0.0.1", port=int(sys.argv[1]),
                backlog=2048, log_level="error", lifespan="off")
