"""Local-only Traefik exercise. No production target or configurable remote address."""
import asyncio
import collections
import ctypes
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

HOST = "127.0.0.1"
HERE = Path(__file__).resolve().parent


def check_memory():
    stats = (ctypes.c_uint64 * 8)()
    stats[0] = ctypes.sizeof(stats)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stats)) or stats[2] < 1200 * 1024**2:
        raise RuntimeError("Low host memory, stopping isolated traffic test")


def free_port():
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


def exercise(root, port):
    asyncio.run(drill(root, port))


async def drill(root, port):
    check_memory()
    proxy_port = free_port()
    config_dir = root / "dynamic"
    config_dir.mkdir()
    routes = config_dir / "routes.yml"
    workers = {}
    proxy = None
    clients = []

    def route(endpoints):
        servers = [{"url": f"http://{HOST}:{p}"} for p in endpoints]
        # Retry only the idempotent readiness GET on transport errors.
        http = {"routers": {"qa": {"rule": "Method(`GET`) && Path(`/api/ready/`)",
                                   "service": "qa", "middlewares": ["read-retry"]}},
                "middlewares": {"read-retry": {"retry": {"attempts": 4, "initialInterval": "250ms"}}},
                "serversTransports": {"bounded": {"maxIdleConnsPerHost": 24}},
                "services": {"qa": {"loadBalancer": {"servers": servers, "serversTransport": "bounded",
                    "healthCheck": {"path": "/api/ready/", "interval": "10s", "timeout": "8s"}}}}}
        tmp = root / "routes.tmp"
        tmp.write_text(json.dumps({"http": http}))
        tmp.replace(routes)

    async def request(pair):
        reader, writer = pair
        try:
            writer.write(b"GET /api/ready/ HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
            await writer.drain()
            data = await asyncio.wait_for(reader.read(), timeout=150)
            headers, _, body = data.partition(b"\r\n\r\n")
            code = headers.split()[1].decode()
            tags = [h.split(b":",1)[1].strip() for h in headers.lower().splitlines()
                    if h.startswith(b"x-drill-worker:")]
            if code != "200" or not tags or b'"ready"' not in body:
                return "failed-" + code
            return int(tags[0])
        finally:
            writer.close()

    async def probe(p):
        try:
            pair = await asyncio.wait_for(asyncio.open_connection(HOST, p), timeout=2)
            return await asyncio.wait_for(request(pair), timeout=5)
        except (OSError, asyncio.TimeoutError, IndexError):
            return None

    async def scale(pending):
        target = 2 if pending >= 100 else 1
        if target == len(workers):
            return
        while len(workers) < target:
            check_memory()
            p = free_port()
            proc = subprocess.Popen([sys.executable, str(HERE / "worker_drill.py"),
                                     str(p), str(root), str(port)], cwd=HERE.parent / "backend")
            workers[p] = proc
            until = time.monotonic()+240
            while await probe(p) != p:
                if proc.poll() is not None or time.monotonic() > until:
                    raise RuntimeError("Test backend startup failed")
                await asyncio.sleep(.5)
        active = list(workers)[:target]
        route(active)
        if proxy:
            for _ in range(3):
                await asyncio.sleep(4)
                seen = {await probe(proxy_port) for _ in range(6)}
                if seen == set(active):
                    break
                route(active)
            else:
                raise RuntimeError(f"Route convergence failed: {seen}")
        for p in list(workers)[target:]:
            child = workers.pop(p)
            child.terminate()
            child.wait(timeout=15)
        print("pending", pending, "workers", len(workers), flush=True)

    try:
        await scale(0)
        exe = HERE.parent / "runtime-logs/traefik-qa/traefik.exe"
        proxy = subprocess.Popen([str(exe), f"--entrypoints.web.address={HOST}:{proxy_port}",
                                  "--entrypoints.web.transport.respondingtimeouts.readtimeout=300s",
                                  f"--providers.file.directory={config_dir}", "--providers.file.watch=true",
                                  "--global.checknewversion=false", "--global.sendanonymoususage=false",
                                  "--log.level=ERROR"], cwd=root)
        for _ in range(45):
            if await probe(proxy_port) in workers:
                break
            if proxy.poll() is not None:
                raise RuntimeError("Traefik failed")
            await asyncio.sleep(.5)
        else:
            raise RuntimeError("Proxy unavailable")
        for _ in range(20):
            check_memory()
            clients.extend(await asyncio.gather(*(asyncio.open_connection(HOST, proxy_port)
                                                  for _ in range(50))))
        await scale(len(clients))
        check_memory()
        started = time.monotonic()
        results = await asyncio.gather(*(request(pair) for pair in clients), return_exceptions=True)
        counts = collections.Counter(type(v).__name__ if isinstance(v, Exception) else v for v in results)
        print("1000 concurrent HTTP clients", counts, "seconds", round(time.monotonic()-started, 2), flush=True)
        if set(counts) != set(workers):
            raise RuntimeError("Client or routing errors")
        await scale(0)
    finally:
        for _, writer in clients:
            writer.close()
        for child in [proxy, *workers.values()]:
            if child and child.poll() is None:
                child.terminate()
                child.wait(timeout=20)
