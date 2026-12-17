"""Small dependency-free API smoke/load check for a running Oshitech instance.

Use a low request count against production. This is intentionally read-only.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import time
import urllib.request


def fetch(url: str, timeout: float, host_header: str | None) -> tuple[int, float, str]:
    started = time.perf_counter()
    try:
        headers = {"User-Agent": "oshitech-smoke-check/1.0", "X-Forwarded-Proto": "https"}
        if host_header:
            headers["Host"] = host_header
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read(4096)
            return response.status, time.perf_counter() - started, ""
    except Exception as exc:  # noqa: BLE001 - report endpoint failures in the summary
        status = getattr(exc, "code", 0) or 0
        return status, time.perf_counter() - started, str(exc)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--requests", type=int, default=12)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=10)
    parser.add_argument("--host-header", default="api.oshitech.in", help="Host header for local reverse-proxy testing")
    args = parser.parse_args()
    if args.requests < 1 or args.requests > 1000 or args.workers < 1 or args.workers > 20:
        parser.error("requests must be 1..1000 and workers must be 1..20")

    base = args.base_url.rstrip("/")
    # /api/health/ is kept as the backwards-compatible probe for older workers;
    # the new /api/ready/ probe is checked separately after every deployment.
    endpoints = [f"{base}/api/health/", f"{base}/api/health/", f"{base}/api/v1/public-notices/"]
    urls = [endpoints[index % len(endpoints)] for index in range(args.requests)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(lambda url: fetch(url, args.timeout, args.host_header), urls))

    counts: dict[str, int] = {}
    latencies = []
    errors = []
    for status, latency, error in results:
        key = str(status) if status else "network_error"
        counts[key] = counts.get(key, 0) + 1
        latencies.append(latency)
        if error:
            errors.append(error)
    summary = {
        "base_url": base,
        "requests": args.requests,
        "workers": args.workers,
        "status_counts": counts,
        "avg_ms": round(sum(latencies) / len(latencies) * 1000, 1),
        "p95_ms": round(sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)] * 1000, 1),
        "errors": errors[:5],
    }
    print(json.dumps(summary, indent=2))
    return 1 if any(status >= 500 or status == 0 for status, _, _ in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
