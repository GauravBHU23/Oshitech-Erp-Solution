# Oshitech traffic readiness

## Verified in isolation

- [x] Django STRE and account tests, shared-school login and exam limits.
- [x] FastAPI selected tests and frontend API retry tests.
- [x] Separate staging uploads, dummy email, in-memory broker and results, disabled payment credentials.
- [x] Reject missing or wrong staging database and wrong Redis index.
- [x] Pool test with 500 reads at concurrency 8 and 1,000 reads at concurrency 16. All returned HTTP 200. The first batch had a 39.89 s outlier before URL warm-up.

## Repeat locally

Run from the project root on Windows with PostgreSQL 17 and the backend dependencies including backend/requirements-pool.txt in an isolated environment.

```powershell
Push-Location backend
try { .\.venv\Scripts\python.exe -m unittest config.test_staging } finally { Pop-Location }
.\backend\.venv\Scripts\python.exe local-infra\isolated_read_test.py --quick
```

Omit `--quick` for both full batches. The script creates a temporary loopback cluster and uses Django APIClient. It excludes the public proxy, browser, real email, queue and payments. Staging settings separately require STAGING_DATABASE_URL targeting erp_staging and a dedicated Redis index 3.

## Release record, 20 December 2026

- [x] Started four isolated pool-enabled workers together. The last became ready at 44.77 s. A separate single-worker run took 93.71 s, so startup time varies.
- [x] Repeat pooled run returned 1,500 successful reads. Maximum times were 1.523 s at concurrency 8 and 2.594 s at concurrency 16.
- [x] Restored the new local dump into an isolated cluster. Verified 91 public tables and 122 migration records. Cleanup exceeded the first timeout. Verified the cluster stopped and removed the remaining temporary folder.
- [x] Released Django with four workers and a maximum of eight connections each. This release sets DJANGO_DB_POOL_SIZE=8 in the API process environment. Set it again for a new launch. The default remains off.
- [x] Released Next.js from .next-verified after 130 frontend tests and a production build. Do not build over the active directory.
- [x] Login, student registration, STRE page and readiness returned HTTP 200 publicly. STRE public API timed out once at 15 s, then returned 200 on three checks.
- [x] Local monitoring runs every minute using local-infra/check-health.ps1 -Watch. See runtime-logs/health-status.json and runtime-logs/health-alerts.log. The log gets a line on every status change and a heartbeat line every 15 minutes. It checks Django readiness, the website, the public URL, all production processes (found by command line), the exam auto-submit heartbeat, RAM, disk, Redis memory and backups. Start it again after reboot: `powershell -ExecutionPolicy Bypass -File local-infra/check-health.ps1 -Watch`.

## Single-machine drills

Use the same isolated Python environment as above. Both modes start fresh temporary PostgreSQL clusters. Traffic mode requires Traefik 3.8.3 at `runtime-logs/traefik-qa/traefik.exe` (official Windows amd64 ZIP SHA256 2f364fbc860e38cecf189fae82c4fb52ba324330490241816267e93226a81d82).

```powershell
.\backend\.venv\Scripts\python.exe local-infra\isolated_read_test.py --replica
.\backend\.venv\Scripts\python.exe local-infra\isolated_read_test.py --traffic
```

- [x] A post-backup write reached the streaming standby. After stopping the test primary, promotion and a verified second write took 2.62 s. No production data or automated failure detection was involved.
- [x] Traefik distributed 1,000 connected clients across two Uvicorn processes. Initial run returned 388 HTTP 502s. With backlog 2048 and retries limited to readiness GET, two runs returned 1,000 successful responses each (505/495 and 501/499).
- [x] The harness scales from one to two workers when its pending client count reaches 100 and back to one after completion. It confirms route changes before removing workers. Request timing excludes connection setup and scaling. Each process admits six active Django calls at once.

- [x] A subsequent run returned 534 HTTP 503s with a one-second health timeout. With an eight-second timeout and ten-second interval, three consecutive batches passed (510/490 in 2.41 s, 501/499 in 2.33 s, 503/497 in 2.70 s). These are concurrent GETs to /api/ready/ with a local memory cache and temporary PostgreSQL. They do not establish exam or registration capacity.

## Production update, 20 December 2026

- [x] Switched the loopback API origin on 8000 to Traefik after checking the candidate on 18100. All three worker counters advanced. Public readiness, login, registration, STRE page and STRE information returned HTTP 200.
- [x] Enabled process scaling. The supervisor samples in-flight requests including queued work every two seconds. Three consecutive polls averaging at least four per worker allow one more process when at least 1,280 MiB is free. After 90 quiet polls it removes a worker from routing and allows at least 30 seconds for draining. The 3–5 workers have six database connections each at most. The earlier four-worker settings are superseded.
- [x] Unit tests cover scaling thresholds and the read-only retry scope. Production has not been stress-tested.

The runner checks runtime-logs/web-cluster/enabled and verifies the pinned runtime-logs/web-cluster/traefik.exe on launch. Preserve that executable and backend/requirements-pool.txt dependencies. To launch directly without Traefik, set OSHI_CLUSTER=0 before starting the API. The deployment command local-infra/release-web.ps1 -Service api restarts only the API. Keep the existing frontend and Celery services running. For the latest worker report, use the newest runtime-logs/web-cluster/*/status.json by modification time. Each worker reports PID, in-flight requests and cumulative requests including probes.

## Resource controls

- Redis uses a 256 MiB noeviction limit. Check health-alerts.log for usage above 80 percent. At capacity writes can fail. Do not flush the shared broker to free space.
- The user Startup shortcut starts check-health.ps1 -Watch after Windows sign-in. An unattended boot still needs an administrator-configured startup task.
- With less than 1,200 MiB available and low demand for 15 samples, the cluster can drain down to two workers. It restores a third at 1,792 MiB free or under the existing load threshold with sufficient memory.
- Use .next-stable and .next-verified as alternating release directories. Never overwrite the active build.

## Open checks

- [x] Server-side deadline sweep runs every minute under the production web supervisor. The supervisor restarts the command if it exits. Each completed run writes an auto-submit-heartbeat file in the supervisor directory and logs a timestamp. Test coverage includes expiry, automatic scoring, and duplicate sweeps. The active production scheduler is independent of Celery Beat.

- [ ] Rehearse production-sized mixed traffic on separate infrastructure through the full proxy path, including login, OTP, uploads, exam saves and submit. Record concurrent clients, p95, maximum, errors and resource usage.
- [ ] Verify rollback with DJANGO_DB_POOL_SIZE=0, database saturation alerts, worker heartbeat and queue age.
- [ ] Observe live scale-out and scale-in under sustained legitimate demand. Node-level scaling requires independent capacity.
- [ ] Exercise routing and loss of one origin, database promotion and recovery on independent hosts. One machine remains a failure point.
- [ ] Verify authenticated browser flows and investigate intermittent cold-start latency.

## STRE class-band and 1,000-user rehearsal, 22 December 2026

- [x] Added class bands 3-5, 6-8, 9-12 and higher (graduation/post-graduation) to the question model, manual editor, import template, candidate paper selection and monitoring totals.
- [x] Backed up the STRE tables and verified the archive contents before migration. Applied migration 0028 and seeded STRE2026 with 20 questions per class band, across four sections (five per section), 40 marks per candidate, 120 minutes and 0.25 negative marking. Each question has four options and exactly one correct answer. No exam sessions existed at seed time.
- [x] Django exam/import tests: 23 passed. FastAPI full suite: 242 passed, 1 skipped. Frontend production build succeeded. Production API readiness, exam page and question-bank admin page returned HTTP 200 after release. Django security checks reported no issues.
- [x] Against a disposable database, completed cohorts of 100, 250, 500 and 1,000 synthetic candidates through system check, session start, answer save, JPEG snapshot upload, scoring and submit. The 1,000 cohort produced 1,000 successful results, snapshots and submitted sessions. Requests were processed with 16 test threads; this is not 1,000 simultaneous full exam workflows.
- [x] A separate disposable Traefik rehearsal completed 1,000 simultaneous readiness HTTP clients in 4.16 seconds across two workers (514/486 responses). This exercises connection handling and read-only readiness routing, not candidate write capacity. Production was not subjected to this traffic.
- [ ] Test camera permission, microphone meter and webcam snapshots on a real candidate device/browser before the sitting. Synthetic JPEG uploads do not verify physical camera or microphone access.
- [ ] Run the actual exam-day rehearsal when the Jan 31, 2027 exam window is open. Verify candidate login, start, reconnect, submit, server deadline auto-submit, scoring and result publication with authorized test candidates.
- [ ] Observe production worker scale-out/scale-in under legitimate load. Current single-host supervisor scales Django processes (3 active now, configured up to 5); it cannot add another machine. No claim of 1,000 real candidates at peak is established by the isolated drills.
- [ ] For high availability, configure an independent application host and database replica/failover path; the current single machine remains a failure domain.
- [x] Added server-authoritative section timers with early finish, closed-section answer rejection and deadline-based automatic advancement. STRE2026 assigns 30 minutes to each of its four sections (120 minutes total). Reconnection restores the same server-held section plan.
