#!/usr/bin/env python3
import argparse
import json
import os
import shutil
import smtplib
import socket
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DELHI_TAILSCALE_IP = "100.82.179.14"
DELHI_POSTGRES_PORT = 5432
ALERT_RECIPIENT = "admin@oshitech.in"
FAILURE_THRESHOLD = 3
EMAIL_RETRY_INTERVAL = timedelta(minutes=5)
STATE_VERSION = 1
HEALTHY = "healthy"
PUBLIC_SITE_URL = "https://oshitech.in/"
PUBLIC_API_URL = "https://api.oshitech.in/api/health/"

STATUS_MESSAGES = {
    "delhi_unreachable": "Delhi's Tailnet peer and PostgreSQL are both unreachable.",
    "postgres_unavailable": "Delhi is online on Tailnet, but PostgreSQL is not accepting connections.",
    "status_inconsistent": "Delhi's Tailnet and PostgreSQL checks disagree.",
    "public_site_unhealthy": "Delhi's host and PostgreSQL are reachable, but a public website/API check failed.",
}


def probe_tailscale_peer():
    tailscale = shutil.which("tailscale")
    if not tailscale:
        raise RuntimeError("tailscale CLI was not found on PATH.")
    try:
        result = subprocess.run(
            [tailscale, "status", "--json"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("Could not read Tailscale peer status.") from exc
    try:
        status = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Tailscale returned invalid JSON status.") from exc

    peers = status.get("Peer")
    if not isinstance(peers, dict):
        raise RuntimeError("Tailscale status did not include its peer list.")
    for peer in peers.values():
        if DELHI_TAILSCALE_IP not in peer.get("TailscaleIPs", []):
            continue
        online = peer.get("Online")
        if not isinstance(online, bool):
            raise RuntimeError("Delhi peer status did not include an online flag.")
        return online
    raise RuntimeError(f"Delhi peer {DELHI_TAILSCALE_IP} was not found in Tailscale status.")


def probe_postgres():
    try:
        with socket.create_connection(
            (DELHI_TAILSCALE_IP, DELHI_POSTGRES_PORT),
            timeout=3,
        ):
            return True
    except OSError:
        return False


def probe_http(url):
    curl = shutil.which("curl")
    if not curl:
        raise RuntimeError("curl was not found on PATH.")
    try:
        result = subprocess.run(
            [
                curl,
                "--location",
                "--silent",
                "--show-error",
                "--max-time",
                "8",
                "--output",
                "/dev/null",
                "--write-out",
                "%{http_code}",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except subprocess.TimeoutExpired:
        return False
    if result.returncode != 0:
        return False
    try:
        status_code = int(result.stdout.strip())
    except ValueError as exc:
        raise RuntimeError("curl returned an invalid HTTP status code.") from exc
    return 200 <= status_code < 400


def classify_status(peer_online, postgres_accepting, site_healthy, api_healthy):
    if peer_online and postgres_accepting and site_healthy and api_healthy:
        return HEALTHY
    if not peer_online and not postgres_accepting:
        return "delhi_unreachable"
    if peer_online and not postgres_accepting:
        return "postgres_unavailable"
    if not peer_online and postgres_accepting:
        return "status_inconsistent"
    return "public_site_unhealthy"


def initial_state():
    return {
        "version": STATE_VERSION,
        "candidate_status": None,
        "consecutive_failures": 0,
        "alerted_status": None,
        "last_attempt_key": None,
        "last_attempt_at": None,
    }


def load_state(path):
    if not path.exists():
        return initial_state()
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Monitor state file is invalid: {path}") from exc
    if not isinstance(state, dict) or state.get("version") != STATE_VERSION:
        raise RuntimeError(f"Monitor state file has an unsupported format: {path}")
    if not isinstance(state.get("consecutive_failures"), int):
        raise RuntimeError(f"Monitor state file has an invalid failure counter: {path}")
    return state


def save_state(path, state):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as state_file:
        json.dump(state, state_file, sort_keys=True)
        state_file.write("\n")
        state_file.flush()
        os.fsync(state_file.fileno())
    os.replace(temporary, path)
    os.chmod(path, 0o600)


def record_observation(state, current_status):
    if current_status == HEALTHY:
        state["candidate_status"] = None
        state["consecutive_failures"] = 0
        return
    if state["candidate_status"] == current_status:
        state["consecutive_failures"] += 1
    else:
        state["candidate_status"] = current_status
        state["consecutive_failures"] = 1


def email_attempt_is_throttled(state, attempt_key, now):
    if state.get("last_attempt_key") != attempt_key:
        return False
    attempted_at = state.get("last_attempt_at")
    if not attempted_at:
        return False
    try:
        last_attempt = datetime.fromisoformat(attempted_at)
    except ValueError as exc:
        raise RuntimeError("Monitor state contains an invalid email timestamp.") from exc
    return now - last_attempt < EMAIL_RETRY_INTERVAL


def send_email(subject, body):
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
    import django

    django.setup()

    from django.conf import settings
    from django.core.mail import EmailMessage, get_connection

    connection = get_connection(fail_silently=False, timeout=10)
    message = EmailMessage(
        subject,
        body,
        settings.DEFAULT_FROM_EMAIL,
        [ALERT_RECIPIENT],
        connection=connection,
    )
    return message.send(fail_silently=False) == 1


def send_notice(state, attempt_key, subject, body, now):
    if email_attempt_is_throttled(state, attempt_key, now):
        print(f"Email retry deferred for {attempt_key}.")
        return False
    state["last_attempt_key"] = attempt_key
    state["last_attempt_at"] = now.isoformat()
    try:
        sent = send_email(subject, body)
    except (OSError, smtplib.SMTPException) as exc:
        print(f"Email delivery failed ({type(exc).__name__}).", file=sys.stderr)
        return False
    if not sent:
        print("Email backend did not report a delivered message.", file=sys.stderr)
        return False
    print(f"Email sent to {ALERT_RECIPIENT}: {subject}")
    return True


def update_notifications(
    state,
    current_status,
    peer_online,
    postgres_accepting,
    site_healthy,
    api_healthy,
    now,
):
    if current_status == HEALTHY:
        alerted_status = state.get("alerted_status")
        if alerted_status:
            subject = "[Oshitech] Delhi connectivity restored"
            body = (
                "Delhi's Tailscale peer and PostgreSQL are reachable again.\n\n"
                "No automatic failback was performed. If Patna has accepted writes, "
                "reconcile the databases before reconnecting Delhi."
            )
            if send_notice(state, "recovery", subject, body, now):
                state["alerted_status"] = None
        return

    if (
        state["consecutive_failures"] < FAILURE_THRESHOLD
        or state.get("alerted_status") == current_status
    ):
        return

    peer_label = "online" if peer_online else "offline"
    postgres_label = "accepting connections" if postgres_accepting else "unreachable"
    site_label = "healthy" if site_healthy else "unhealthy"
    api_label = "healthy" if api_healthy else "unhealthy"
    subject = f"[Oshitech] Delhi needs attention: {current_status.replace('_', ' ')}"
    body = (
        f"{STATUS_MESSAGES[current_status]}\n\n"
        f"Tailnet peer: {peer_label}\n"
        f"PostgreSQL {DELHI_POSTGRES_PORT}: {postgres_label}\n"
        f"Public website: {site_label}\n"
        f"Public API: {api_label}\n"
        f"Observed in {FAILURE_THRESHOLD} consecutive checks, one minute apart.\n\n"
        "No automatic failover was performed. Confirm Delhi is truly down before "
        "switching Patna to its local database. A network or database outage alone "
        "does not prove the Delhi primary has been fenced."
    )
    if send_notice(state, f"outage:{current_status}", subject, body, now):
        state["alerted_status"] = current_status


def main():
    parser = argparse.ArgumentParser(description="Monitor Delhi availability and email alerts.")
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Print current checks without sending email or updating monitor state.",
    )
    args = parser.parse_args()

    try:
        peer_online = probe_tailscale_peer()
    except RuntimeError as exc:
        print(f"Monitor could not determine Delhi's Tailscale status: {exc}", file=sys.stderr)
        return 2
    postgres_accepting = probe_postgres()
    try:
        site_healthy = probe_http(PUBLIC_SITE_URL)
        api_healthy = probe_http(PUBLIC_API_URL)
    except RuntimeError as exc:
        print(f"Monitor could not check the public application: {exc}", file=sys.stderr)
        return 2
    current_status = classify_status(peer_online, postgres_accepting, site_healthy, api_healthy)
    peer_label = "online" if peer_online else "offline"
    postgres_label = "accepting connections" if postgres_accepting else "unreachable"
    site_label = "healthy" if site_healthy else "unhealthy"
    api_label = "healthy" if api_healthy else "unhealthy"
    print(
        f"Delhi peer={peer_label}; PostgreSQL={postgres_label}; "
        f"website={site_label}; API={api_label}; "
        f"status={current_status}"
    )

    if args.check_only:
        return 0 if current_status == HEALTHY else 1

    state_path = Path.home() / ".local/state/oshitech-delhi-monitor.json"
    state = load_state(state_path)
    record_observation(state, current_status)
    update_notifications(
        state,
        current_status,
        peer_online,
        postgres_accepting,
        site_healthy,
        api_healthy,
        datetime.now(timezone.utc),
    )
    save_state(state_path, state)
    if current_status != HEALTHY:
        print(f"Consecutive unhealthy checks: {state['consecutive_failures']}/{FAILURE_THRESHOLD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
