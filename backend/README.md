# Oshitech Education ERP — Backend

Django 5 + DRF + PostgreSQL. Multi-tenant (each school's data is isolated), role-based, secure cookie login.

## Structure
```
backend/
├── config/            settings (base/dev/prod), urls, celery
├── scripts/           backup.ps1 / restore.ps1 (PostgreSQL + media)
└── apps/
    ├── core/          BaseModel (UUID), TenantModel, roles, permissions, TenantModelViewSet, AuditLog, support
    ├── accounts/      Custom User (email login), cookie-JWT auth, lockout, password reset (email OTP)
    ├── schools/       School (plan: standard/premium)
    ├── academics/     AcademicYear, Course, Subject, ClassRoom, TeachingAssignment
    ├── teachers/      Teacher profiles, ratings
    ├── students/      Students, ID cards, promotion, bulk import
    ├── attendance/    Daily attendance and summaries
    ├── campus/        Notices (with PDF), timetable, homework, leave, fees
    ├── exams/         Exam, Schedule, AdmitCard (QR), Result (lock/publish)
    └── stre/          STRE talent exam: registration, Cashfree payments, admit cards, results, certificates
```

## Run (local)
```
python -m venv .venv
.venv\Scripts\activate          # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # fill in your own values; .env.local can override for local runs
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
Swagger docs (development only): http://localhost:8000/api/docs/

Tests: `python manage.py test`

Useful commands:
- `python manage.py createstreadmin` — create the STRE (exam portal) admin account
- `python manage.py stre_sync_payments` — confirm STRE payments that are paid on Cashfree but still pending
  (Celery Beat runs this automatically every 2 minutes; add it to cron in production as a backup)
- `python manage.py registration_report` — export every student/teacher registration request to a CSV
  (name, email, phone, school, status, review info), with role/status counts printed to the terminal.
  Add `--school <school-id>` to report on a single school only.

### Run the complete application locally without Docker (Windows)
From the repository root, run:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start-local.ps1
```
The launcher uses the configured PostgreSQL database (it refuses SQLite), starts the installed
PostgreSQL and Redis Windows services if they are stopped, checks that Django and FastAPI use the
same database, applies Django migrations, and starts Django, FastAPI, the Celery worker, Celery Beat,
the Next.js development server, and Traefik. Open the full app through Traefik at
`https://localhost:8443`; HTTP on `http://127.0.0.1:8080` redirects to HTTPS. On the first normal
launch, the script creates a localhost CA and server certificate under
`%LOCALAPPDATA%\Oshitech\local-stack\certs` and trusts the CA for the current Windows user. The CA
private key remains outside the repository, and the launcher restricts certificate-directory access
to the current Windows user. Run `.\start-local.ps1 -PrepareHttps` to prepare or repair the certificate
without starting services or running migrations. Keep the CA key private.
The browser-facing proxy is HTTPS; Traefik forwards to application services over HTTP on loopback,
while PostgreSQL and Redis use their native local protocols. Direct development endpoints remain
bound to loopback on ports 3000, 8000, and 8001. The launcher's HTTPS readiness probe validates the
certificate chain and hostname with curl; it skips revocation lookup because the private local CA
does not publish a revocation list.
The launcher downloads the pinned official Traefik Windows release into `%LOCALAPPDATA%` if needed
and verifies its SHA-256 digest before running it. Redis-backed Django sessions are enabled for this
local stack so FastAPI can validate the same login sessions. Secure cookies, explicit localhost
hosts, HTTPS CORS/CSRF origins, and API rate limiting are enabled. FastAPI docs are disabled in this
secure local mode. The local stack uses Cloudflare's published Turnstile test keys in both APIs
and the frontend so the widget works on `localhost`; real keys in local environment files remain
untouched for their registered hostnames.
The local single Celery worker keeps task processing enabled but disables worker
remote-control, peer discovery, and gossip because the installed Windows Redis 5
service does not support the newer Lua queue-binding command those features use.

The script can prepare missing Python virtual environments/dependencies and run `npm ci` if needed.
OpenSSL must be installed and available on `PATH`; Windows provides `certutil.exe` and `icacls.exe`.
It does not install PostgreSQL or Redis; install those Windows services first. Existing application
ports 3000, 8000, 8001, 8080, or 8443 cause a safe stop rather than killing an unknown process. Netdata is
used through its existing Windows service; if installed but stopped, the launcher attempts to start
it. Installing Netdata itself requires its official MSI and Administrator rights. PgBouncer is not
started in this Windows local stack: upstream supports Windows builds only with MinGW, and no
supported PgBouncer binary/toolchain is present here, so app connections remain direct to the same
PostgreSQL database. Uptime Kuma is intentionally excluded because its upstream data store is SQLite,
which conflicts with the PostgreSQL-only requirement. No SQLite fallback is used. The launcher does
not rewrite Windows service configuration. Run
`powershell -NoProfile -ExecutionPolicy Bypass -File .\local-infra\secure-windows-services.ps1`
from an elevated PowerShell session to back up the PostgreSQL and Netdata configs, bind PostgreSQL
to `localhost`, and bind Netdata to `127.0.0.1`; it refuses to restart either service while TCP
clients are connected. The launcher warns in `-CheckOnly` mode and refuses normal startup if the
PostgreSQL, Redis, or Netdata listener is non-loopback. Netdata is not exposed through Traefik.

Use
`powershell -NoProfile -ExecutionPolicy Bypass -File .\start-local.ps1 -CheckOnly` to check
configuration/connectivity without installing dependencies or applying migrations, and
`powershell -NoProfile -ExecutionPolicy Bypass -File .\start-local.ps1 -Stop` to stop only application processes started by the launcher (PostgreSQL and
Redis and Netdata are left running). Logs and process state are stored under `%LOCALAPPDATA%\Oshitech\local-stack`.
Because this uses the database configured in `backend/.env.local` / `backend/.env`, back up important
data before the first launch; migrations may update its schema.

### Slow-query / N+1 investigation (django-silk)
Off by default. To investigate a slow endpoint or suspected N+1 problem:
1. Set `ENABLE_SILK=True` in your `.env` (or `ENABLE_SILK=True python manage.py runserver` for a one-off local run)
   and restart the server.
2. Reproduce the slow request while signed in as a staff user.
3. Visit `/silk/` (staff login required) to see every captured request with its SQL query count,
   timings, and the full list of queries — duplicate/repeated queries are the N+1 signal to look for.
4. Turn `ENABLE_SILK` back off when done; recording every query adds real overhead and should
   never be left on during normal production traffic.

## Production on Windows behind Cloudflare Tunnel (no Docker)

Use this only when the Cloudflare Tunnel already routes `oshitech.in` to
`http://127.0.0.1:3000` and `api.oshitech.in` to `http://127.0.0.1:8000`. The launcher does not
change Cloudflare routes or DNS. It checks production Django settings, confirms there are no
pending migrations (it does not apply migrations), verifies that the frontend and backend use the
same real Turnstile Site Key, and checks PostgreSQL and Redis before building or starting services.

Install the Windows-specific WSGI server and frontend dependencies once:
```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r .\backend\requirements.txt
Set-Location .\frontend
npm ci
Set-Location ..
```

Then run from the repository root:
```powershell
.\start-production.ps1 -CheckOnly
.\start-production.ps1
```

The production launcher binds Django through the Windows no-Docker runner (four Uvicorn worker
processes by default, with a Waitress threaded fallback) and Next.js to loopback only, and starts
the Celery worker and Beat for background jobs. It sets Redis URLs to the local Windows service rather than
Docker's `redis` hostname. It records only its own process identities and logs under
`%LOCALAPPDATA%\Oshitech\production-stack`; stop only those processes with
`.\start-production.ps1 -Stop`. PostgreSQL, Redis, and Cloudflared are left running. Do not expose
ports 3000 or 8000 directly through the Windows firewall; the tunnel should remain the only public
path to these loopback origins. This is a single-PC origin and is unavailable if the PC or internet
connection is offline.

Django's loopback-only Windows launcher uses the Cloudflare visitor IP for per-client limits. For
other deployments, enable `TRUST_CLOUDFLARE_CLIENT_IP=True` only when all public requests reach the
backend through a trusted Cloudflare ingress that sets the visitor IP header.

## Production (Docker + Postgres + Traefik reverse proxy)
Copy `backend/.env.example` to `backend/.env` and set the production secrets and configuration.
FastAPI (`fast-backend`) has no `.env` of its own — it reads `backend/.env` directly (same
`DATABASE_URL`, same secrets), so there is nothing to configure separately for it.
`DATABASE_URL` must point at Postgres using `db` as the Docker hostname; Compose injects
`REDIS_CACHE_URL=redis://redis:6379/2` for both backends automatically. `POSTGRES_PASSWORD` must
be set in `backend/.env` and match the password in `DATABASE_URL`.
Then run from the repository root:
```
docker compose --env-file backend/.env -f backend/docker-compose.yml up --build --remove-orphans
```
Production settings now refuse to start with sample secrets, an invalid Aadhaar key, SQLite, a weak
PostgreSQL password, localhost-only hosts, an HTTP `SITE_URL`, or the default/placeholder admin path.
Set `REDIS_CACHE_URL` to a Redis instance reachable by every backend replica; DRF throttles and shared
cache locks use it; public STRE metadata is cached for 30 seconds. Terminate HTTPS at the public load
balancer and forward `X-Forwarded-Proto: https`. Traefik publishes port 80, discovers only
labelled application services through the restricted Docker socket proxy, and accepts requests only
from Cloudflare's published IPv4/IPv6 ranges (plus loopback for its health check). Keep the site's
DNS proxied through Cloudflare and keep the Cloudflare CIDRs in `docker-compose.yml` synchronized
with https://www.cloudflare.com/ips/. Traefik trusts forwarded headers only from those Cloudflare
addresses. At the hosting firewall/security-group level, also allow inbound port 80 only from
Cloudflare's ranges where possible. Django static files are served by a private Nginx container;
only Traefik is published to the host.
Outgoing email uses GoDaddy Professional Email SMTP by default (`smtpout.secureserver.net:465` with SSL). Set
`EMAIL_HOST_USER=admin@oshitech.in` and store the Titan mailbox password in `EMAIL_HOST_PASSWORD`
through the hosting provider's secret settings. Do not commit the password. Production refuses to start
without authenticated SMTP settings; local development falls back to console email if credentials are absent.
The admin email tool permits Super Admins to send one message to one address, while School Admins can
send only to active accounts in their own school. Requests are limited to 10 per admin per hour and audited.
STRE Admin announcements remain scoped to STRE candidates through the existing Email Center.
Only Traefik's port 80 is published publicly; frontend, backend, database, Redis, Celery worker and
Celery Beat stay on private Docker networks. Uptime Kuma and Netdata bind only to loopback at
`127.0.0.1:3001` and `127.0.0.1:19999` by default (change `UPTIME_KUMA_PORT` and `NETDATA_PORT`
to use other local ports). On a remote server, access them through SSH tunnels; create Uptime Kuma
monitors for the public site and `/api/health/`. Netdata uses the permitted Docker API for
per-container metrics; this Compose service is not configured for complete host-level monitoring.
Its dashboard is published only on loopback. The read-only
Docker socket proxy has no published host port and is attached only to the isolated internal
`docker_api` network shared with Traefik and Netdata; application containers are not attached to
that network. The proxy is restricted to container endpoints, and anonymous telemetry is disabled.
Host filesystem mounts are read-only; do not publish either monitoring port to the public internet.
For example, use
`ssh -L 19999:127.0.0.1:19999 user@server` and
open `http://127.0.0.1:19999` locally. On Docker Desktop for Windows, host charts represent the
Docker Linux VM rather than the Windows host. Celery processes STRE bulk-email batches, and Beat queues
Cashfree payment reconciliation every two minutes; run a single Beat instance. `/api/` and the configured
admin URL are proxied to Django; `/fast-api/` is proxied to FastAPI with that prefix removed
(`/fast-api/api/health/` maps to FastAPI's `/api/health/`). The upstream
proxy/load balancer that terminates HTTPS must send `X-Forwarded-Proto: https`. FastAPI's interactive
API docs are available at `/fast-api/docs`.

Replicas:
```
docker compose --env-file backend/.env -f backend/docker-compose.yml up --build --scale backend=3 --scale frontend=2 --scale fast-backend=2
```
Migrations run once before the replicas start.

## Performance defaults
- The frontend image runs `npm run build` and `next start`, not the development server.
- FastAPI runs two Uvicorn workers per container; scale containers after checking CPU and memory.
- Traefik discovers labelled services for load balancing, enables compression, and keeps the
  Cloudflare-only origin policy; the private Nginx static-files service caches Django static files
  for one hour.
- Redis holds shared auth-session state, throttling counters, short-lived coordination locks, and the Celery broker queue.
- Redis caches only public STRE metadata for 30 seconds; do not cache authorization/permission results without versioned invalidation.
- Fee invoice lists and summaries aggregate payment totals in SQL instead of issuing payment queries per invoice.
- Student and teacher image uploads are resized in the browser; public teacher photos are lazy-loaded.
- STRE bulk email and scheduled Cashfree reconciliation run through Celery; password-bearing student imports remain in their current protected flow.
- Optional Sentry error reporting is wired for Django, FastAPI, and Next.js. Set `SENTRY_DSN` in the backend and FastAPI environment files, and `NEXT_PUBLIC_SENTRY_DSN` in `backend/.env` before building. Event configuration excludes request bodies, cookies, authorization headers, and query strings.

The API already has shared Redis-backed rate limits, login lockout, HTTPS redirect, secure cookies, and HSTS.
Traefik listens on HTTP at the origin because HTTPS is expected to terminate at Cloudflare. A
Cloudflare CDN/WAF and origin TLS certificate still require the domain owner to configure the
external Cloudflare zone and HTTPS proxy. Do not cache `/api/` responses at the CDN.

PgBouncer is not enabled until PostgreSQL connection metrics show a need; extra pooling can complicate
transactions and migrations. Fail2ban is a host-level control, not a Compose service, and should only be
configured on the server after proxy client-IP handling is verified. Netdata provides host and container
resource dashboards; PostgreSQL query-level charts require a dedicated `pg_monitor` account and collector
configuration. Prometheus/Grafana remain optional and require exporters and secured dashboard access.
The encrypted backup script requires a host-level daily schedule and an off-site destination; verify a
restore before relying on it. Use PostgreSQL query plans and production statistics before adding indexes
or broad caches.

## API (prefix /api/v1)
| Area | Endpoint |
|---|---|
| Auth | `auth/csrf/`, `auth/login/`, `auth/refresh/`, `auth/logout/`, `auth/me/`, `auth/forgot-password/` |
| Admin | `schools/`, `schools/{id}/create-admin/`, `audit-logs/` |
| School | `academics/academic-years|courses|subjects|classrooms|teaching-assignments/` |
| People | `teachers/`, `students/`, `id-cards/` |
| Students | `students/promote/`, `students/promotions/`, `students/undo-promotion/`, `students/import/`, `students/import-template/` |
| Campus | `notices/`, `notice-files/{id}/`, `timetable/`, `homework/`, `leave-requests/`, `fee-*`, `public-notices/` |
| Exam | `exams/exams/`, `exams/schedules/`, `exams/admit-cards/`, `exams/results/`, `exams/verify/{code}/` |
| Exam actions | `exams/exams/{id}/generate-admit-cards|publish-results|unlock-results/` |
| STRE (public) | `stre/public/`, `stre/register/`, `stre/status/`, `stre/pay/order/`, `stre/pay/verify/`, `stre/pay/cashfree-webhook/`, `stre/result/`, `stre/certificate/verify/{code}/` |
| STRE (admin) | `stre/admin/registrations/`, `stre/admin/results/…`, `stre/admin/exams/`, `stre/admin/notices/`, `stre/admin/support/`, `stre/admin/bulk-email/` |

## Login flow from Next.js
1. `GET auth/csrf/` (sets the `csrftoken` cookie)
2. `GET auth/captcha/` (returns a one-use, five-minute text-captcha challenge) and render the Cloudflare Turnstile widget client-side to get a `turnstile_token`
3. `POST auth/login/` (send `captcha_id`, `captcha`, `turnstile_token` and the credentials; sets httpOnly auth cookies)
4. Every unsafe request sends the header `X-CSRFToken: <csrftoken cookie>` with `credentials: "include"`
5. On 401, call `POST auth/refresh/`

## Security already in place
Argon2 password hashing, 10+ character password rule, httpOnly cookies, CSRF checks, short-lived access
token with rotating/blacklisted refresh tokens, server-enforced idle sign-out (30 min) and absolute session limit (12 h),
atomic throttling shared through Redis across production workers, a one-use text CAPTCHA plus a Cloudflare
Turnstile ("I'm not a robot") challenge on portal and Django admin sign-in, a 15-minute lockout after 5
failures, UUID IDs, every query scoped to the school, cross-school foreign keys blocked, role permissions,
audit log (down to marks edits), result publish = lock, encrypted Aadhaar numbers, CAPTCHA + Turnstile and
email OTP on public STRE pages, verified Cashfree webhooks, HSTS/SSL/secure cookies in production, and a
secret admin URL. Every protected API request validates its signed JWT session id against shared server
state. Logout and password changes revoke sessions across tabs and backend replicas. Django admin sessions
also expire on idle and at the absolute limit.

Private API views default to authentication. Login, refresh, health, public notices, registration,
payment webhooks, and verification/lookups intentionally remain anonymous and retain their own CAPTCHA,
Turnstile, OTP, signature or rate-limit controls.

## Online school fees

A linked parent can pay the outstanding INR balance from the Family Overview. Verified payments appear in
the school's existing payment ledger and the parent receives a printable receipt. Online checkout opens on
Cashfree, and the backend verifies the amount and currency before recording the payment. Signed webhooks
and Celery Beat reconcile checkout attempts when the parent closes the browser.

Apply the campus migration and set `SCHOOL_FEE_CASHFREE_ACCOUNTS` in the backend environment. The JSON
maps each school UUID to the credentials for that school's own Cashfree account. Start in sandbox.

```dotenv
SCHOOL_FEE_CASHFREE_ACCOUNTS='{"<school-uuid>":{"mode":"sandbox","app_id":"<app-id>","secret_key":"<secret-key>"}}'
```

Use the approved public HTTPS frontend origin as `SITE_URL`. Cashfree sends events to
`/api/v1/fee-checkouts/cashfree-webhook/` on that origin. Keep the credentials for a school's current
merchant available while its orders are still open. An empty `{}` keeps the checkout disabled.

### Fee refunds, corrections and collection export

School admins can record an offline refund or reverse an incorrect payment under **Fee Payments**.
For online payments, complete the refund in Cashfree and use **Verify Cashfree refund** with its merchant
refund ID. Oshitech verifies the original payment, refund status, amount and currency before entering
the adjustment. The original receipt remains available with the adjustment history and net amount.

In **Fees Overview**, choose a date range and download the collection CSV. Each payment appears on its
payment date and each adjustment appears as a negative amount on its effective date. Apply migration
`campus.0005_fee_adjustment` before deploying these changes.

## School office and family controls

- **Accounts Staff** can record payments, verify open checkouts and download fee reports for their assigned school. School admins create staff logins from **Accounts Staff**. Refunds and fee configuration require a school or platform admin.
- **Fees Overview** exports pending balances by class. **Attendance → Monthly summary** exports the selected classroom and month. Both CSVs open in Excel.
- **Student Documents** records document verification with the school's file reference. Withdrawal disables the student login and ID card. Issued Transfer and Bonafide Certificates have their own reference numbers and print views.
- School Admin and Super Admin can enable an authenticator from **My Profile**. Save the one-time recovery codes during setup. Keep the Django `SECRET_KEY` available because it protects stored authenticator secrets. Use the Django-backed Oshitech portal to sign in to an enrolled account.
- Parents receive fee reminders at their registered email address three days before the due date and again on the due date if the balance is still outstanding. Reminders also appear in the portal. Email delivery uses the configured SMTP account and requires Celery worker and Beat. Apply the latest accounts, core, campus and students migrations before running the updated services.

## Next steps
Server-side PDFs (Celery) and S3 storage for uploads.
