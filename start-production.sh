#!/usr/bin/env bash
set -Eeuo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
backend="$root/backend"
frontend="$root/frontend"
python="$backend/.venv/bin/python"
cloudflared_bin="$(command -v cloudflared || true)"
tunnel_token="$HOME/.cloudflared/token"
state_dir="$root/runtime-logs/production-stack-linux"
log_dir="$root/runtime-logs"
backend_port="${BACKEND_PORT:-8001}"
frontend_port="${FRONTEND_PORT:-3001}"
api_url="http://127.0.0.1:$backend_port"
check_only=false
stop=false
failover=false
resume_failover=false
standby=false

usage() {
    printf 'Usage: %s [--check-only [--standby] | --stop | --failover | --resume-failover | --standby]\n' "$0"
    printf 'Set CELERY_BEAT_ENABLED=false to omit the scheduler on a secondary instance.\n'
    printf 'Use --failover only after confirming the Delhi primary is down; it starts the staged Cloudflare tunnel.\n'
    printf 'Use --resume-failover only when Patna was already promoted and the Delhi app is stopped.\n'
    printf 'Use --standby to run Patna against the synchronized Delhi primary without Celery Beat.\n'
}

for arg in "$@"; do
    case "$arg" in
        --check-only) check_only=true ;;
        --stop) stop=true ;;
        --failover) failover=true ;;
        --resume-failover) resume_failover=true ;;
        --standby) standby=true ;;
        --help|-h) usage; exit 0 ;;
        *) usage >&2; exit 2 ;;
    esac
done

if [[ ("$check_only" == true && "$stop" == true) ||
      ("$check_only" == true && "$failover" == true) ||
      ("$stop" == true && "$failover" == true) ||
      ("$check_only" == true && "$resume_failover" == true) ||
      ("$stop" == true && "$resume_failover" == true) ||
      ("$failover" == true && "$resume_failover" == true) ||
      ("$standby" == true && ( "$stop" == true || "$failover" == true || "$resume_failover" == true )) ]]; then
    echo "Use only one startup mode; --check-only may be combined with --standby." >&2
    exit 2
fi

info() {
    printf '[production-stack] %s\n' "$*"
}

sudo_run() {
    sudo -A "$@"
}

service_pattern() {
    case "$1" in
        backend) printf '%s' 'gunicorn config.wsgi:application' ;;
        frontend) printf '%s' 'next/dist/bin/next start' ;;
        celery) printf '%s' 'celery -A config worker' ;;
        beat) printf '%s' 'celery -A config beat' ;;
        tunnel) printf '%s' 'cloudflared tunnel run --token-file' ;;
        *) return 1 ;;
    esac
}

service_matches() {
    local service="$1" pid="$2" command="$3" expected
    expected="$(service_pattern "$service")"
    if [[ "$command" == *"$expected"* ]]; then
        return 0
    fi
    if [[ "$service" == frontend && "$command" == "next-server (v"* ]]; then
        [[ "$(readlink -f "/proc/$pid/cwd" 2>/dev/null)" == "$frontend" ]] &&
            tr '\0' '\n' <"/proc/$pid/environ" 2>/dev/null |
                grep -Fxq 'NEXT_DIST_DIR=.next-prod'
        return $?
    fi
    return 1
}

stop_services() {
    local failed=false
    local service pidfile pid command
    for service in tunnel frontend beat celery backend; do
        pidfile="$state_dir/$service.pid"
        [[ -f "$pidfile" ]] || continue
        pid="$(<"$pidfile")"
        if [[ ! "$pid" =~ ^[0-9]+$ ]] || ! kill -0 "$pid" 2>/dev/null; then
            rm -f -- "$pidfile"
            continue
        fi
        command="$(ps -p "$pid" -o args= 2>/dev/null || true)"
        if ! service_matches "$service" "$pid" "$command"; then
            printf '[production-stack] Skipped PID %s: process identity does not match %s.\n' "$pid" "$service" >&2
            failed=true
            continue
        fi
        kill -TERM "$pid"
        for _ in {1..10}; do
            kill -0 "$pid" 2>/dev/null || break
            sleep 1
        done
        if kill -0 "$pid" 2>/dev/null; then
            printf '[production-stack] %s (PID %s) did not stop after SIGTERM.\n' "$service" "$pid" >&2
            failed=true
        else
            rm -f -- "$pidfile"
            info "Stopped $service (PID $pid)."
        fi
    done
    if [[ "$failed" == false ]]; then
        rmdir "$state_dir" 2>/dev/null || true
        info "Production application processes stopped."
    else
        return 1
    fi
}

if [[ "$stop" == true ]]; then
    if [[ ! -d "$state_dir" ]]; then
        info "No Linux production application processes were recorded."
        exit 0
    fi
    stop_services
    exit
fi

if [[ "$failover" == true || "$resume_failover" == true || "$standby" == true ]]; then
    if [[ "$failover" == true && "${CONFIRM_DELHI_DOWN:-}" != "YES" ]]; then
        echo "Failover is manual. Set CONFIRM_DELHI_DOWN=YES only after confirming the Delhi primary is down." >&2
        exit 2
    fi
    if [[ "$resume_failover" == true && "${CONFIRM_DELHI_APP_STOPPED:-}" != "YES" ]]; then
        echo "Resuming Patna's promoted database requires CONFIRM_DELHI_APP_STOPPED=YES after verifying the Delhi ERP app is stopped." >&2
        exit 2
    fi
    if [[ -d "$state_dir" ]] && compgen -G "$state_dir/*.pid" >/dev/null; then
        echo "Stop the current Patna production stack with ./start-production.sh --stop before changing modes." >&2
        exit 1
    fi
    if [[ -z "$cloudflared_bin" ]]; then
        echo "cloudflared is required for this mode but was not found on PATH." >&2
        exit 1
    fi
    if [[ ! -f "$tunnel_token" || -L "$tunnel_token" || ! -r "$tunnel_token" ]]; then
        echo "The staged Cloudflare token file is missing or unreadable: $tunnel_token" >&2
        exit 1
    fi
    token_mode="$(stat -c '%a' "$tunnel_token")"
    if [[ "$token_mode" != 600 ]]; then
        printf 'Cloudflare token file must have mode 600; current mode is %s.\n' "$token_mode" >&2
        exit 1
    fi
fi

if [[ "$failover" == true || "$resume_failover" == true ]]; then
    local_database_url="$(python3 - "$backend" <<'PY'
import os
import socket
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

backend = Path(sys.argv[1])
url = os.environ.get("DATABASE_URL")
if not url:
    for path in (backend / ".env.local", backend / ".env"):
        if not path.exists():
            continue
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key.strip() == "DATABASE_URL":
                url = value.strip().strip("\"'")
                break
        if url:
            break
if not url:
    raise SystemExit("DATABASE_URL is not configured.")

parsed = urlsplit(url)
try:
    remote_host = parsed.hostname
    remote_port = parsed.port or 5432
except ValueError as exc:
    raise SystemExit("DATABASE_URL contains an invalid host or port.") from exc
if not parsed.scheme or not remote_host or not parsed.username or not parsed.password:
    raise SystemExit("DATABASE_URL must contain the configured ERP database credentials.")
try:
    with socket.create_connection((remote_host, remote_port), timeout=3):
        raise SystemExit("Delhi's database port is reachable; refusing failover to avoid split-brain.")
except OSError:
    pass
userinfo = parsed.netloc.rsplit("@", 1)[0]
print(urlunsplit((
    parsed.scheme,
    f"{userinfo}@127.0.0.1:5433",
    "/erp_old_restore_replica",
    parsed.query,
    parsed.fragment,
)))
PY
)"
    export DATABASE_URL="$local_database_url"
    unset local_database_url
    for command in psql sudo; do
        if ! command -v "$command" >/dev/null 2>&1; then
            printf 'Required local-primary command is missing: %s\n' "$command" >&2
            exit 1
        fi
    done
    if ! sudo_run -u postgres psql -h /var/run/postgresql -p 5433 \
        -d erp_old_restore_replica -v ON_ERROR_STOP=1 -Atc \
        "SELECT NOT pg_is_in_recovery();" | grep -Fxq 't'; then
        echo "The local ERP database is not writable; refusing to start it as primary." >&2
        exit 1
    fi
    if [[ "$resume_failover" == true ]]; then
        if ! sudo_run -u postgres psql -h /var/run/postgresql -p 5433 \
            -d erp_old_restore_replica -v ON_ERROR_STOP=1 -Atc \
            "SELECT subenabled FROM pg_subscription WHERE subname = 'erp_old_restore_sub';" |
            grep -Fxq 'f'; then
            echo "The local ERP subscription is not disabled; this is not an already-promoted Patna database." >&2
            exit 1
        fi
    elif ! sudo_run -u postgres psql -h /var/run/postgresql -p 5433 \
        -d erp_old_restore_replica -v ON_ERROR_STOP=1 -Atc \
        "SELECT subname FROM pg_subscription WHERE subname = 'erp_old_restore_sub' AND subenabled;" |
        grep -Fxq 'erp_old_restore_sub'; then
        echo "The local ERP subscription is missing or not enabled; refusing failover." >&2
        exit 1
    fi
    if ! sudo_run -u postgres psql -h /var/run/postgresql -p 5433 \
        -d erp_old_restore_replica -v ON_ERROR_STOP=1 -Atc \
        "SELECT CASE WHEN count(*) > 0 AND count(*) FILTER (WHERE srsubstate <> 'r') = 0 THEN 'ready' ELSE 'not-ready' END FROM pg_subscription_rel;" |
        grep -Fxq 'ready'; then
        echo "The local ERP replica is not fully synchronized; refusing failover." >&2
        exit 1
    fi
    if [[ "$resume_failover" == true ]]; then
        info "Resuming the already-promoted local PostgreSQL database erp_old_restore_replica."
    else
        info "Failover selected: local PostgreSQL 17 database erp_old_restore_replica."
    fi
fi

if [[ "$standby" == true ]]; then
    if [[ "${CELERY_BEAT_ENABLED:-false}" != false ]]; then
        echo "Patna standby must not run Celery Beat; set CELERY_BEAT_ENABLED=false." >&2
        exit 2
    fi
    celery_beat_enabled=false
else
    celery_beat_enabled="${CELERY_BEAT_ENABLED:-true}"
fi
if [[ "$celery_beat_enabled" != true && "$celery_beat_enabled" != false ]]; then
    echo "CELERY_BEAT_ENABLED must be true or false." >&2
    exit 2
fi

for required in "$python" "$frontend/node_modules/next/dist/bin/next" "$frontend/node_modules"; do
    if [[ ! -e "$required" ]]; then
        printf 'Required project dependency is missing: %s\n' "$required" >&2
        exit 1
    fi
done
for command in node npm curl; do
    if ! command -v "$command" >/dev/null 2>&1; then
        printf 'Required command is missing: %s\n' "$command" >&2
        exit 1
    fi
done
if [[ ! -f "$backend/.env" ]]; then
    echo "backend/.env is required for production settings." >&2
    exit 1
fi
if [[ -d "$state_dir" ]] && compgen -G "$state_dir/*.pid" >/dev/null; then
    echo "Production process state already exists. Run ./start-production.sh --stop first." >&2
    exit 1
fi

export DJANGO_SETTINGS_MODULE=config.settings.prod
export REDIS_CACHE_URL="redis://127.0.0.1:6379/2"
export CELERY_BROKER_URL="redis://127.0.0.1:6379/0"
export CELERY_RESULT_BACKEND="redis://127.0.0.1:6379/1"
export CELERY_WORKER_ENABLE_REMOTE_CONTROL=False
export API_URL="$api_url"
export NODE_ENV=production
export NEXT_DIST_DIR=.next-prod

python3 - "$root" <<'PY'
import sys
from pathlib import Path

root = Path(sys.argv[1])

def read_values(paths):
    values = {}
    for path in paths:
        if not path.exists():
            continue
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values.setdefault(key.strip(), value.strip().strip("\"").strip("'"))
    return values

frontend = read_values([root / "frontend/.env.local", root / "frontend/.env"])
backend = read_values([root / "backend/.env.local", root / "backend/.env"])
site_key = frontend.get("NEXT_PUBLIC_TURNSTILE_SITE_KEY", "")
backend_site_key = backend.get("TURNSTILE_SITE_KEY", "")
if not site_key or site_key == "1x00000000000000000000AA" or site_key != backend_site_key:
    raise SystemExit("Production frontend and backend Turnstile Site Keys must be configured, real, and identical.")
allowed_hosts = {host.strip() for host in backend.get("ALLOWED_HOSTS", "").split(",")}
if not {"api.oshitech.in", "127.0.0.1"}.issubset(allowed_hosts):
    raise SystemExit("Production ALLOWED_HOSTS must include api.oshitech.in and 127.0.0.1.")
print("Production Turnstile keys match and required hosts are allowed.")
PY

(
    cd "$backend"
    "$python" manage.py check --settings=config.settings.prod
    "$python" manage.py migrate --check --settings=config.settings.prod
    "$python" - <<'PY'
from redis import Redis
if not Redis.from_url("redis://127.0.0.1:6379/2", socket_connect_timeout=3).ping():
    raise SystemExit("Redis did not respond to PING.")
print("Redis connectivity verified.")
PY
)

if [[ "$standby" == true ]]; then
    expected_delhi_host="${DELHI_DB_HOST:-100.82.179.14}"
    primary_lsn="$(
        cd "$backend"
        DELHI_DB_HOST="$expected_delhi_host" "$python" - <<'PY'
import ipaddress
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
django.setup()

from django.db import connection

cursor = connection.cursor()
cursor.execute(
    "SELECT current_database(), NOT pg_is_in_recovery(), "
    "inet_server_addr()::text, pg_current_wal_lsn()::text"
)
database, is_primary, server_address, current_lsn = cursor.fetchone()
cursor.close()

expected_host = os.environ["DELHI_DB_HOST"]
if not server_address:
    raise SystemExit("Standby database connection did not use the expected Delhi network interface.")
server_ip = ipaddress.ip_address(server_address.split("/", 1)[0])
expected_ip = ipaddress.ip_address(expected_host)
if database != "erp_old_restore" or not is_primary or server_ip != expected_ip:
    raise SystemExit(
        "Standby DATABASE_URL must connect to the writable Delhi database "
        f"erp_old_restore at {expected_host}."
    )
print(current_lsn)
PY
    )"
    if [[ ! "$primary_lsn" =~ ^[0-9A-F]+/[0-9A-F]+$ ]]; then
        echo "Could not verify the Delhi primary WAL position." >&2
        exit 1
    fi

    local_lsn=""
    for _ in {1..30}; do
        local_lsn="$(sudo_run -u postgres psql -h /var/run/postgresql -p 5433 \
            -d erp_old_restore_replica -v ON_ERROR_STOP=1 -Atc \
            "SELECT CASE WHEN s.subenabled AND st.pid IS NOT NULL AND
                (SELECT count(*) FROM pg_subscription_rel) > 0 AND
                NOT EXISTS (SELECT 1 FROM pg_subscription_rel WHERE srsubstate <> 'r')
             THEN COALESCE(st.latest_end_lsn::text, 'not-caught-up')
             ELSE 'not-ready' END
             FROM pg_subscription s
             LEFT JOIN pg_stat_subscription st ON st.subid = s.oid
             WHERE s.subname = 'erp_old_restore_sub';")"
        if [[ "$local_lsn" == "$primary_lsn" ]]; then
            latest_primary_lsn="$(
                cd "$backend"
                DELHI_DB_HOST="$expected_delhi_host" "$python" - <<'PY'
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
django.setup()

from django.db import connection

cursor = connection.cursor()
cursor.execute("SELECT pg_current_wal_lsn()::text")
print(cursor.fetchone()[0])
cursor.close()
PY
            )"
            [[ "$latest_primary_lsn" == "$primary_lsn" ]] && break
            primary_lsn="$latest_primary_lsn"
        fi
        sleep 2
    done
    if [[ "$local_lsn" != "$primary_lsn" ]]; then
        printf 'Patna subscription is not caught up to Delhi (Delhi=%s, Patna=%s); refusing standby.\n' \
            "$primary_lsn" "${local_lsn:-missing}" >&2
        exit 1
    fi
    info "Delhi primary and Patna subscription are verified at $primary_lsn."
fi

python3 - "$backend_port" "$frontend_port" <<'PY'
import socket
import sys
for value in sys.argv[1:]:
    port = int(value)
    if not 1 <= port <= 65535:
        raise SystemExit(f"Invalid application port: {port}")
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as exc:
            raise SystemExit(f"Port {port} is already in use; no existing process was stopped.") from exc
PY

if [[ "$check_only" == true ]]; then
    info "Production settings, migrations, Turnstile keys, Redis, and ports are ready."
    exit 0
fi

(
    cd "$frontend"
    npm run build
)

mkdir -p "$state_dir" "$log_dir"
cleanup_on_error() {
    local status=$?
    if [[ "$status" -ne 0 && -d "$state_dir" ]]; then
        stop_services || true
    fi
}
trap cleanup_on_error EXIT

if [[ "$failover" == true ]]; then
    sudo_run -u postgres psql -h /var/run/postgresql -p 5433 \
        -d erp_old_restore_replica -v ON_ERROR_STOP=1 \
        -c "ALTER SUBSCRIPTION erp_old_restore_sub DISABLE;"
    info "Local replication subscription disabled before failover writes."
fi

start_service() {
    local name="$1" working_dir="$2" log_file="$3"
    shift 3
    (
        cd "$working_dir"
        nohup "$@" >"$log_file" 2>&1 </dev/null &
        printf '%s\n' "$!" >"$state_dir/$name.pid"
    )
}

start_service backend "$backend" "$log_dir/backend-linux.stdout.log" \
    "$backend/.venv/bin/gunicorn" config.wsgi:application \
    --bind "127.0.0.1:$backend_port" --workers 4 --threads 2 \
    --worker-class gthread --timeout 120 --keep-alive 5
start_service frontend "$frontend" "$log_dir/frontend-linux.stdout.log" \
    node "$frontend/node_modules/next/dist/bin/next" start \
    --hostname 127.0.0.1 --port "$frontend_port"
start_service celery "$backend" "$log_dir/celery-linux.stdout.log" \
    "$backend/.venv/bin/celery" -A config worker --loglevel=INFO \
    --without-mingle --without-gossip
if [[ "$celery_beat_enabled" == true ]]; then
    start_service beat "$backend" "$log_dir/beat-linux.stdout.log" \
        "$backend/.venv/bin/celery" -A config beat --loglevel=INFO \
        --schedule "$state_dir/celerybeat-schedule"
fi

ready=false
for _ in {1..45}; do
    backend_ready=false
    frontend_ready=false
    curl --fail --silent --max-time 3 \
        --header "Host: api.oshitech.in" \
        --header "X-Forwarded-Proto: https" \
        "$api_url/api/health/" >/dev/null 2>&1 && backend_ready=true
    curl --fail --silent --max-time 3 \
        "http://127.0.0.1:$frontend_port/" >/dev/null 2>&1 && frontend_ready=true
    if [[ "$backend_ready" == true && "$frontend_ready" == true ]]; then
        ready=true
        break
    fi
    sleep 2
done

if [[ "$ready" != true ]]; then
    stop_services || true
    echo "Production readiness failed. Check service logs under runtime-logs/." >&2
    exit 1
fi

if [[ "$failover" == true || "$resume_failover" == true || "$standby" == true ]]; then
    tunnel_log="$log_dir/cloudflared-linux.stdout.log"
    : >"$tunnel_log"
    start_service tunnel "$root" "$tunnel_log" \
        "$cloudflared_bin" tunnel run --token-file "$tunnel_token"
    tunnel_pid="$(<"$state_dir/tunnel.pid")"
    tunnel_ready=false
    for _ in {1..30}; do
        if grep -Fq 'Registered tunnel connection' "$tunnel_log"; then
            tunnel_ready=true
            break
        fi
        if ! kill -0 "$tunnel_pid" 2>/dev/null; then
            break
        fi
        sleep 1
    done
    if [[ "$tunnel_ready" == true ]]; then
        info "Cloudflare tunnel connection registered."
    else
        echo "Cloudflare tunnel has not confirmed an edge connection; local app remains running. Check $tunnel_log." >&2
    fi
fi

if [[ "$celery_beat_enabled" == true ]]; then
    info "Production Django, Next.js, Celery worker, and Celery Beat are running."
else
    info "Production Django, Next.js, and Celery worker are running; Celery Beat is disabled."
fi
info "Frontend: http://127.0.0.1:$frontend_port"
info "Backend health: http://127.0.0.1:$backend_port/api/health/"
info "Logs: $log_dir"
info "Stop with: ./start-production.sh --stop"
