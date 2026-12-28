"""Run with backend Python and requirements-pool.txt on Windows.
Two bounded Django API batches, no production database, cache, email or broker.
The timings exclude time queued before each APIClient call.
"""

import os, tempfile, subprocess, sys, time, secrets, socket, statistics, collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
bin = Path("C:/Program Files/PostgreSQL/17/bin")


def run(name, *args):
    subprocess.run(
        [str(bin / (name + ".exe")), *args],
        check=True,
        stdout=subprocess.DEVNULL,
        timeout=360,
    )


def check():
    from django.conf import settings

    settings.DATABASES["default"]["CONN_MAX_AGE"] = 0
    settings.DATABASES["default"]["OPTIONS"] = {
        "pool": {
            "min_size": 1,
            "max_size": 8,
            "max_waiting": 16,
            "timeout": 5,
            "max_idle": 60,
        }
    }
    settings.DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
    settings.CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "OPTIONS": {"MAX_ENTRIES": 10000}}
    }
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.STRE_EMAIL_SYNC = True
    settings.MEDIA_ROOT = str(root / "media")
    settings.ALLOWED_HOSTS = ["testserver"]
    settings.DEBUG = False
    settings.CELERY_TASK_ALWAYS_EAGER = True
    settings.CELERY_BROKER_URL = "memory://"
    settings.CELERY_RESULT_BACKEND = "cache+memory://"
    cfg = settings.DATABASES["default"]
    if (cfg["HOST"], str(cfg["PORT"]), cfg["USER"], cfg["PASSWORD"]) != (
        "127.0.0.1",
        str(port),
        "qa",
        password,
    ):
        raise RuntimeError("Refusing non-isolated database")
    started = time.perf_counter()
    from config.asgi import application
    from django.core.management import call_command
    from django.db import connection, connections

    if not callable(application) or connection.pool.closed:
        raise RuntimeError("ASGI worker did not initialize its database pool")
    print("ASGI startup seconds", round(time.perf_counter() - started, 2), flush=True)
    call_command("migrate", interactive=False, verbosity=0)

    from rest_framework.test import APIClient

    if "--regression" in sys.argv or "--registration" in sys.argv:
        # The disposable cluster owns the database created by Django's runner.
        connections.close_all()
        connection.close_pool()
        settings.DATABASES["default"]["OPTIONS"] = {}
        settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
        labels = ("apps.stre.tests.StrePublicTests.test_registration_without_signature", "apps.core.tests.AuthTests.test_teacher_registration_saves_demographic_fields_on_approval", "apps.core.tests.AuthTests.test_student_registration_requires_approval_then_placement", "apps.core.tests.AuthTests.test_teacher_can_apply_with_unlisted_school", "apps.core.tests.AuthTests.test_students_search_school_by_name") if "--registration" in sys.argv else ("apps.stre.tests", "apps.core.test_shared_network", "apps.accounts")
        call_command("test", *labels, interactive=False, verbosity=1)
        return

    if "--exam" in sys.argv:
        from exam_drill import exercise
        try:
            exercise()
        finally:
            connections.close_all()
            connection.close_pool()
        return

    connections.close_all()
    paths = ["public-overview/", "public-notices/", "stre/public/"]

    def read(i):
        client = APIClient(raise_request_exception=False)
        start = time.perf_counter()
        try:
            response = client.get(
                "/api/v1/" + paths[i % 3], REMOTE_ADDR=f"192.0.2.{1+i%200}"
            )
            return response.status_code, round((time.perf_counter() - start) * 1000)
        finally:
            connections.close_all()

    try:
        batches = [(24, 8), (48, 16)] if "--quick" in sys.argv else [(500, 8), (1000, 16)]
        for size, workers in batches:
            start = time.perf_counter()
            with ThreadPoolExecutor(workers) as executor:
                results = list(executor.map(read, range(size)))
            elapsed = time.perf_counter() - start
            codes = collections.Counter(code for code, _ in results)
            ms = sorted(t for _, t in results)
            print(
                size,
                workers,
                codes,
                "median",
                statistics.median(ms),
                "p95",
                ms[(size * 95 + 99) // 100 - 1],
                "max",
                max(ms),
                "elapsed",
                round(elapsed, 2),
                flush=True,
            )
            print(connection.pool.get_stats(), flush=True)
            if codes[200] != size:
                raise RuntimeError("Non-200 responses")
    finally:
        connection.close_pool()


with tempfile.TemporaryDirectory(prefix="oshitech-isolated-") as temp:
    root = Path(temp)
    password = secrets.token_hex(24)
    pw = root / "pw"
    pw.write_text(password)
    data = root / "pg"
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    run(
        "initdb",
        "-D",
        str(data),
        "-U",
        "qa",
        "-A",
        "scram-sha-256",
        "--pwfile=" + str(pw),
        "--no-sync",
        "--locale=C",
        "-E",
        "UTF8",
    )
    pw.unlink()
    run(
        "pg_ctl",
        "-D",
        str(data),
        "-l",
        str(root / "log"),
        "-o",
        f"-h 127.0.0.1 -p {port} -c shared_buffers=32MB",
        "-w",
        "start",
    )
    try:
        os.environ.update(
            DATABASE_URL=f"postgresql://qa:{password}@127.0.0.1:{port}/postgres",
            DJANGO_SETTINGS_MODULE="config.settings.dev",
            TURNSTILE_SECRET_KEY="1x0000000000000000000000000000000AA",
            CELERY_BROKER_URL="memory://",
            CELERY_RESULT_BACKEND="cache+memory://",
            CASHFREE_APP_ID="",
            CASHFREE_SECRET_KEY="",
            RAZORPAY_KEY_ID="",
            RAZORPAY_KEY_SECRET="",
        )
        if "--replica" in sys.argv:
            from replica_drill import promote
            promote(root, bin, port, password)
        elif "--traffic" in sys.argv:
            from traffic_drill import exercise
            exercise(root, port)
        elif "--workers" in sys.argv:
            from worker_drill import verify
            verify(root, bin, port, password)
        else:
            check()
    finally:
        if (data / "postmaster.pid").exists():
            run("pg_ctl", "-D", str(data), "-m", "fast", "-t", "300", "-w", "stop")
