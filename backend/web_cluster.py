"""Loopback-only Windows Django supervisor. No task workers or schedulers."""
import asyncio
import ctypes
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler, Request

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "runtime-logs" / "web-cluster"
EXE = BASE / "traefik.exe"
HOST = "127.0.0.1"
HEADERS = {"Host": "api.oshitech.in", "X-Forwarded-Proto": "https"}
MINIMUM, MAXIMUM = 3, 5


def bind_lifetime():
    # A Windows kill-on-close job prevents orphaned proxies and workers when
    # the existing PowerShell service manager terminates the Python launcher.
    from ctypes import wintypes as w
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    api.CreateJobObjectW.restype = w.HANDLE
    api.GetCurrentProcess.restype = w.HANDLE
    api.SetInformationJobObject.argtypes = [w.HANDLE, w.INT, w.LPVOID, w.DWORD]
    api.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    if ctypes.sizeof(w.HANDLE) != 8:
        raise RuntimeError("64-bit Windows required")
    job = api.CreateJobObjectW(None, None)
    # JOBOBJECT_EXTENDED_LIMIT_INFORMATION on Windows x64, LimitFlags at +16.
    limits = ctypes.create_string_buffer(144)
    w.DWORD.from_buffer(limits, 16).value = 0x2000
    if not job or not api.SetInformationJobObject(job, 9, limits, len(limits)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not api.AssignProcessToJobObject(job, api.GetCurrentProcess()):
        raise ctypes.WinError(ctypes.get_last_error())
    return job


def available_mb():
    info = (ctypes.c_uint64 * 8)()
    info[0] = ctypes.sizeof(info)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
        return 0
    return info[2] // 1048576


def worker(port, stats):
    import uvicorn
    from config.asgi import application
    slots = asyncio.Semaphore(6)

    async def tracked(scope, receive, send):
        # Single event loop writes counters. Include queued requests in demand.
        stats[0] += 1
        stats[1] += 1
        try:
            async with slots:
                await application(scope, receive, send)
        finally:
            stats[0] -= 1

    uvicorn.run(tracked, host=HOST, port=port, backlog=2048, lifespan="off",
                forwarded_allow_ips=HOST, access_log=False, timeout_keep_alive=5)


def healthy(port):
    opener = build_opener(ProxyHandler({}))
    try:
        req = Request(f"http://{HOST}:{port}/api/ready/", headers=HEADERS)
        with opener.open(req, timeout=4) as response:
            return json.load(response).get("status") == "ready"
    except (OSError, ValueError):
        return False


def atomic(path, data):
    tmp = path.parent.parent / (path.name + ".tmp")
    tmp.write_text(json.dumps(data), encoding="utf8")
    for attempt in range(10):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(.1)


def routes(ports):
    service = {"servers": [{"url": f"http://{HOST}:{p}"} for p in sorted(ports)],
               "healthCheck": {"path": "/api/ready/", "hostname": HEADERS["Host"],
                               "headers": HEADERS, "interval": "10s", "timeout": "8s"}}
    # Never replay login, exam answers, payments or other application writes.
    return {"http": {"routers": {
        "api": {"rule": "PathPrefix(`/`)", "service": "django"},
        "ready": {"rule": "Method(`GET`) && Path(`/api/ready/`)", "service": "django",
                  "middlewares": ["retry-readiness"]}},
        "middlewares": {"retry-readiness": {"retry": {"attempts": 4, "initialInterval": "250ms"}}},
        "services": {"django": {"loadBalancer": service}}}}


def target(count, busy_ticks, idle_ticks, ram):
    # Keep two workers even under pressure. Restore the third only with headroom.
    if count < MINIMUM and ram >= 1792:
        return count + 1
    if ram < 1200 and idle_ticks >= 15:
        return max(2, count - 1)
    if busy_ticks >= 3 and ram >= 1280:
        return min(MAXIMUM, count + 1)
    if idle_ticks >= 90:
        return max(min(count, MINIMUM), count - 1)
    return count


def run():
    job = bind_lifetime()
    if hashlib.sha256(EXE.read_bytes()).hexdigest() != "e5f0af7705065cdde1cd76090dd826f0dde602a6b41f9bf129415cdf7682a5c9":
        raise RuntimeError("Unexpected Traefik binary")
    os.environ["DJANGO_DB_POOL_SIZE"] = "6"
    stage = os.environ.get("OSHI_STAGE_WEB") == "1"
    listen = 18100 if stage else 8000
    folder = BASE / str(os.getpid())
    dynamic = folder / "dynamic"
    dynamic.mkdir(parents=True)
    children, proxies, active, draining = {}, {}, set(), {}
    busy = idle = 0
    last = None
    sweep = None
    next_sweep_restart = 0

    def add():
        with socket.socket() as sock:
            sock.bind((HOST, 0))
            port = sock.getsockname()[1]
        stats = mp.RawArray("i", 2)
        proc = mp.Process(target=worker, args=(port, stats), daemon=True)
        proc.start()
        children[port] = (proc, stats, time.monotonic())

    def proxy(port):
        return subprocess.Popen([str(EXE), f"--entrypoints.web.address={HOST}:{port}",
            "--entrypoints.web.forwardedheaders.trustedips=127.0.0.1/32",
            "--entrypoints.web.http.aliasheadersstrategy=reject",
            *[f"--entrypoints.web.http.encodedcharacters.allowencoded{name}=false"
              for name in ("slash", "backslash", "nullcharacter", "semicolon", "percent",
                           "questionmark", "hash")],
            "--entrypoints.web.transport.respondingtimeouts.readtimeout=180s",
            f"--providers.file.directory={dynamic}", "--providers.file.watch=true",
            "--global.checknewversion=false", "--global.sendanonymoususage=false",
            "--log.level=WARN"], cwd=folder)

    for _ in range(2 if available_mb() < 1200 and not stage else MINIMUM):
        add()
    while True:
        now = time.monotonic()
        for port, (proc, stats, started) in list(children.items()):
            if not proc.is_alive():
                children.pop(port)
                active.discard(port)
                draining.pop(port, None)
            elif port in draining:
                if now - draining[port] > 30 and stats[0] == 0:
                    proc.terminate()
            elif port not in active:
                if healthy(port):
                    active.add(port)
                elif now - started > 240:
                    proc.terminate()
        if active and last != active:
            atomic(dynamic / "services.yml", routes(active))
            last = active.copy()
        if stage and (folder / "activate").exists():
            listen, stage = 8000, False
            if 18100 in proxies:
                proxies.pop(18100).terminate()
        if active and (listen not in proxies or proxies[listen].poll() is not None):
            proxies[listen] = proxy(listen)
        # Only the active production supervisor starts the deadline sweeper.
        # A failed process is retried after a short backoff by the same job owner.
        if not stage and active and (sweep is None or sweep.poll() is not None) and now >= next_sweep_restart:
            sweep = subprocess.Popen([sys.executable, "-u", str(ROOT / "backend/manage.py"),
                                      "stre_auto_submit_expired", "--watch", "--heartbeat",
                                      str(folder / "auto-submit-heartbeat")],
                                     cwd=ROOT / "backend")
            next_sweep_restart = now + 30
        ram = available_mb()
        demand = sum(children[p][1][0] for p in active)
        busy = busy + 1 if demand >= 4 * len(active) and active else 0
        idle = idle + 1 if demand <= 1 else 0
        if len(children) < 2:
            add()
        elif len(active) == len(children) and not stage:
            desired = target(len(active), busy, idle, ram)
            if desired > len(active):
                add()
                busy = idle = 0
            elif desired < len(active):
                port = min(active, key=lambda p: children[p][1][0])
                active.remove(port)
                draining[port] = now
                busy = idle = 0
        atomic(folder / "status.json", {"updated": time.time(), "port": listen,
            "proxy": proxies[listen].pid if listen in proxies else None,
            "auto_submit_pid": sweep.pid if sweep and sweep.poll() is None else None,
            "ram_mb": ram, "demand": demand, "active": sorted(active),
            "workers": {p: [child.pid, *stats] for p, (child, stats, _) in children.items()}})
        time.sleep(2)
