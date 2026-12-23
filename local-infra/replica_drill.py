"""Single-host PostgreSQL recovery exercise on a new disposable cluster."""
import os
import secrets
import socket
import subprocess
import time


def promote(root, binaries, primary, password):
    import psycopg
    standby = root / "standby"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        secondary = sock.getsockname()[1]

    def sql(port, query, args=()):
        with psycopg.connect(host="127.0.0.1", port=port, user="qa", password=password,
                             dbname="postgres", connect_timeout=10) as db:
            cursor = db.execute(query, args)
            return cursor.fetchone()[0] if cursor.description else None

    def ctl(folder, *args):
        subprocess.run([str(binaries / "pg_ctl.exe"), "-D", str(folder), "-t", "300",
                        "-w", *args], timeout=330, check=True, stdout=subprocess.DEVNULL,
                       env={**os.environ, "PGPASSWORD": password})

    sql(primary, "CREATE TABLE drill (marker text primary key)")
    subprocess.run([str(binaries / "pg_basebackup.exe"), "-h", "127.0.0.1",
                    "-p", str(primary), "-U", "qa", "-D", str(standby),
                    "-w", "-R", "-X", "stream", "--checkpoint=fast", "--no-sync"],
                   env={**os.environ, "PGPASSWORD": password}, check=True, timeout=240)
    try:
        ctl(standby, "-l", str(root / "standby.log"), "-o",
            f"-h 127.0.0.1 -p {secondary} -c shared_buffers=32MB", "start")
        if not sql(secondary, "SELECT pg_is_in_recovery()"):
            raise RuntimeError("Expected standby")
        marker = secrets.token_hex(12)
        sql(primary, "INSERT INTO drill VALUES (%s)", (marker,))
        deadline = time.monotonic() + 90
        while not sql(secondary, "SELECT EXISTS(SELECT FROM drill WHERE marker=%s)", (marker,)):
            if time.monotonic() > deadline:
                raise RuntimeError("Standby replay failed")
            time.sleep(.5)
        print("Streaming replay verified", flush=True)
        ctl(root / "pg", "-m", "fast", "stop")
        if (root / "pg/postmaster.pid").exists():
            raise RuntimeError("Original primary not stopped")
        start = time.monotonic()
        ctl(standby, "promote")
        sql(secondary, "INSERT INTO drill VALUES ('after_promotion')")
        if sql(secondary, "SELECT count(*) FROM drill") != 2:
            raise RuntimeError("Promotion validation failed")
        print("Promotion and writes verified", round(time.monotonic()-start, 2), "seconds", flush=True)
    finally:
        if (standby / "postmaster.pid").exists():
            ctl(standby, "-m", "fast", "stop")
