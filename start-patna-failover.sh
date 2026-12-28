#!/usr/bin/env bash
set -Eeuo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
backend="$root/backend"
python="$backend/.venv/bin/python"

if [[ ! -x "$python" ]]; then
    echo "Patna backend virtual environment is missing: $python" >&2
    exit 1
fi

if "$python" - "$backend/scripts" <<'PY'
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from monitor_delhi import probe_postgres, probe_tailscale_peer

try:
    peer_online = probe_tailscale_peer()
except RuntimeError as exc:
    print(f"Cannot safely check Delhi's Tailnet status: {exc}", file=sys.stderr)
    raise SystemExit(2)

postgres_accepting = probe_postgres()
peer = "online" if peer_online else "offline"
postgres = "accepting connections" if postgres_accepting else "unreachable"
print(f"Delhi Tailnet peer={peer}; PostgreSQL={postgres}.")

if peer_online or postgres_accepting:
    print("Refusing failover; Delhi may still be online. Patna services were not stopped.", file=sys.stderr)
    raise SystemExit(1)
PY
then
    :
else
    exit $?
fi

if [[ "${CONFIRM_DELHI_FENCED:-}" != "YES" ]]; then
    if [[ ! -t 0 ]]; then
        echo "Run interactively and confirm Delhi is powered off or fenced; network loss alone is not enough." >&2
        exit 2
    fi
    read -r -p "Confirm Delhi is powered off/fenced (not just offline due to internet loss). Type DELHI-POWERED-OFF: " confirmation
    if [[ "$confirmation" != "DELHI-POWERED-OFF" ]]; then
        echo "Failover cancelled; Patna services were not stopped." >&2
        exit 2
    fi
fi

cd "$root"
BACKEND_PORT=8000 FRONTEND_PORT=3000 ./start-production.sh --stop
CONFIRM_DELHI_DOWN=YES BACKEND_PORT=8000 FRONTEND_PORT=3000 ./start-production.sh --failover
