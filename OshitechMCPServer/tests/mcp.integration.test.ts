import assert from "node:assert/strict";
import http from "node:http";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";

import { sessionManager } from "../src/auth/sessionManager.ts";
import { runWithAuthContext } from "../src/auth/tokenContext.ts";
import { applySecurityHeaders, createRateLimiter } from "../src/security/middleware.ts";
import { redactSensitiveData } from "../src/security/redact.ts";
import { isActionAllowedForRole } from "../src/security/rolePermissions.ts";
import {
  checkLoginLockout,
  clearFailedLogin,
  createWebSession,
  destroyWebSession,
  getActiveWebSession,
  recordFailedLogin,
} from "../src/auth/webSessionStore.ts";
import { DjangoApiService } from "../src/services/djangoService.ts";
import { FastApiService } from "../src/services/fastapiService.ts";
import { createOshitechMcpServer } from "../src/server.ts";
import { DJANGO_TOOL_NAMES } from "../src/tools/djangoTools.ts";
import { FASTAPI_TOOL_NAMES } from "../src/tools/fastapiTools.ts";
import { SHARED_TOOL_SUFFIXES } from "../src/tools/registerBackendTools.ts";
import { EXTENDED_TOOL_SUFFIXES } from "../src/tools/registerExtendedTools.ts";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { InMemoryTransport } from "@modelcontextprotocol/sdk/inMemory.js";

interface CapturedRequest {
  method: string;
  url: string;
  headers: http.IncomingHttpHeaders;
  body: string;
}

function startMockServer(handler: (req: CapturedRequest, res: http.ServerResponse) => void) {
  const captured: CapturedRequest[] = [];
  const server = http.createServer((req, res) => {
    const chunks: Buffer[] = [];
    req.on("data", (chunk) => chunks.push(chunk));
    req.on("end", () => {
      const record: CapturedRequest = {
        method: req.method ?? "GET",
        url: req.url ?? "/",
        headers: req.headers,
        body: Buffer.concat(chunks).toString("utf8"),
      };
      captured.push(record);
      handler(record, res);
    });
  });

  return new Promise<{ server: http.Server; url: string; captured: CapturedRequest[] }>((resolve) => {
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address() as AddressInfo;
      resolve({ server, url: `http://127.0.0.1:${addr.port}`, captured });
    });
  });
}

let djangoMock: Awaited<ReturnType<typeof startMockServer>>;
let fastApiMock: Awaited<ReturnType<typeof startMockServer>>;

before(async () => {
  const makeHandler = (backendName: string) => (req: CapturedRequest, res: http.ServerResponse) => {
    if (req.url === "/api/v1/auth/csrf/") {
      res.writeHead(200, {
        "Content-Type": "application/json",
        "Set-Cookie": `csrftoken=${backendName}-csrf-123; Path=/; SameSite=Lax`,
      });
      res.end(JSON.stringify({ detail: "CSRF cookie set." }));
      return;
    }
    if (req.url === "/api/v1/auth/login/" && req.method === "POST") {
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ user: { email: "admin@oshitech.in" }, tokens: { access: `${backendName}-jwt`, refresh: "r" } }));
      return;
    }
    if (req.url.includes("pending-csv")) {
      res.writeHead(200, { "Content-Type": "text/csv" });
      res.end("School,Class,Balance\nDemo,10,500\n");
      return;
    }
    if (req.method === "DELETE") {
      res.writeHead(204);
      res.end();
      return;
    }
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ ok: true, backend: backendName, path: req.url }));
  };

  [djangoMock, fastApiMock] = await Promise.all([
    startMockServer(makeHandler("django")),
    startMockServer(makeHandler("fastapi")),
  ]);
});

after(async () => {
  await Promise.all([
    new Promise<void>((resolve) => djangoMock.server.close(() => resolve())),
    new Promise<void>((resolve) => fastApiMock.server.close(() => resolve())),
  ]);
});

test("DjangoApiService and FastApiService expose identical 1:1 methods with exact query-param adapters", async () => {
  const django = new DjangoApiService(djangoMock.url);
  const fastapi = new FastApiService(fastApiMock.url);

  // Verify identical query-param handling for both backends
  await runWithAuthContext({ authorization: "Bearer parity-jwt" }, async () => {
    // Fee invoice summary: Django -> status, FastAPI -> status_filter
    await django.getFeeInvoiceSummary("overdue");
    await fastapi.getFeeInvoiceSummary("overdue");
    assert.equal(djangoMock.captured.at(-1)!.url, "/api/v1/fee-invoices/summary/?status=overdue");
    assert.equal(fastApiMock.captured.at(-1)!.url, "/api/v1/fee-invoices/summary/?status_filter=overdue");

    // Audit logs: Django -> from & to, FastAPI -> from_ & to
    await django.listAuditLogs({ action: "login", from: "2026-01-01", to: "2026-01-31" });
    await fastapi.listAuditLogs({ action: "login", from: "2026-01-01", to: "2026-01-31" });
    assert.equal(djangoMock.captured.at(-1)!.url, "/api/v1/audit-logs/?action=login&from=2026-01-01&to=2026-01-31");
    assert.equal(fastApiMock.captured.at(-1)!.url, "/api/v1/audit-logs/?action=login&from_=2026-01-01&to=2026-01-31");

    // STRE admin dashboard uses /api/v1/stre/admin/dashboard/ on BOTH backends
    await django.getStreDashboardAnalytics();
    await fastapi.getStreDashboardAnalytics();
    assert.equal(djangoMock.captured.at(-1)!.url, "/api/v1/stre/admin/dashboard/");
    assert.equal(fastApiMock.captured.at(-1)!.url, "/api/v1/stre/admin/dashboard/");

    // Auto CSRF + Login works identically on both
    const djLogin = (await django.login({
      email: "admin@oshitech.in",
      password: "secret",
      captcha_id: "00000000-0000-0000-0000-000000000001",
      captcha: "AB12",
    })) as { tokens: { access: string } };
    const faLogin = (await fastapi.login({
      email: "admin@oshitech.in",
      password: "secret",
      captcha_id: "00000000-0000-0000-0000-000000000001",
      captcha: "AB12",
    })) as { tokens: { access: string } };
    assert.equal(djLogin.tokens.access, "django-jwt");
    assert.equal(faLogin.tokens.access, "fastapi-jwt");
    assert.equal(djangoMock.captured.at(-1)!.headers["x-csrftoken"], "django-csrf-123");
    assert.equal(fastApiMock.captured.at(-1)!.headers["x-csrftoken"], "fastapi-csrf-123");

    // CSV export + CRUD parity on both
    assert.match(await django.exportPendingFeesReportCsv(), /^School,Class,Balance/);
    assert.match(await fastapi.exportPendingFeesReportCsv(), /^School,Class,Balance/);
    await django.deleteNotice("11111111-1111-1111-1111-111111111111");
    await fastapi.deleteNotice("11111111-1111-1111-1111-111111111111");
    assert.equal(djangoMock.captured.at(-1)!.method, "DELETE");
    assert.equal(fastApiMock.captured.at(-1)!.method, "DELETE");
  });
});

test("Auto-Refresh SessionManager rotates expired tokens once across concurrent 401s and isolates per-request auth", async () => {
  sessionManager.setEnabled(true);
  sessionManager.clearSession();
  let refreshCalls = 0;

  const authServer = await startMockServer((req, res) => {
    if (req.url === "/api/v1/auth/csrf/") {
      res.writeHead(200, {
        "Content-Type": "application/json",
        "Set-Cookie": "csrftoken=refresh-csrf-xyz; Path=/",
      });
      res.end(JSON.stringify({ detail: "CSRF cookie set." }));
      return;
    }
    if (req.url === "/api/v1/auth/refresh/" && req.method === "POST") {
      refreshCalls += 1;
      // Delay slightly so parallel 401s prove the single-flight lock coalesces them
      setTimeout(() => {
        if (req.headers["x-csrftoken"] !== "refresh-csrf-xyz") {
          res.writeHead(403, { "Content-Type": "application/json" });
          res.end(JSON.stringify({ detail: "CSRF missing" }));
          return;
        }
        res.writeHead(200, {
          "Content-Type": "application/json",
          "Set-Cookie": "__Secure-oshitech_refresh=refresh-v2; Path=/api/v1/auth/",
        });
        res.end(JSON.stringify({ detail: "refreshed", tokens: { access: "access-v2", refresh: "refresh-v2" } }));
      }, 40);
      return;
    }
    if (req.url === "/api/v1/auth/me/") {
      if (req.headers["authorization"] === "Bearer access-v2") {
        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ email: "auto@oshitech.in" }));
        return;
      }
      if (req.headers["authorization"] === "Bearer caller-user-token") {
        res.writeHead(401, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ detail: "Caller token expired" }));
        return;
      }
      res.writeHead(401, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ detail: "Expired" }));
      return;
    }
    res.writeHead(404);
    res.end();
  });

  try {
    const svc = new DjangoApiService(authServer.url);
    svc.setSessionTokens("access-v1-expired", "refresh-v1");

    // 1. Three concurrent requests hit 401 -> only ONE refresh call runs, all 3 succeed with access-v2
    const results = await Promise.all([svc.getCurrentUser(), svc.getCurrentUser(), svc.getCurrentUser()]);
    assert.equal(refreshCalls, 1);
    assert.deepEqual(results, [
      { email: "auto@oshitech.in" },
      { email: "auto@oshitech.in" },
      { email: "auto@oshitech.in" },
    ]);
    assert.equal(sessionManager.getStatus().has_access_token, true);
    assert.equal(sessionManager.getStatus().source, "memory");

    // 2. Per-request caller auth must NEVER fall back to or trigger refresh on the shared session
    await assert.rejects(
      () => runWithAuthContext({ authorization: "Bearer caller-user-token" }, () => svc.getCurrentUser()),
      /Caller token expired/,
    );
    assert.equal(refreshCalls, 1);
  } finally {
    sessionManager.setEnabled(false);
    await new Promise<void>((resolve) => authServer.server.close(() => resolve()));
  }
});

test("Security hardening: disabled shared session blocks cross-user caching and rate limiter enforces 429", () => {
  sessionManager.setEnabled(false);
  const status = sessionManager.setSession({ access: "should-not-store", refresh: "should-not-store" });
  assert.equal(status.enabled, false);
  assert.equal(status.source, "disabled");
  assert.equal(sessionManager.getAccessToken(), undefined);
  assert.equal(sessionManager.getRefreshToken(), undefined);

  const limiter = createRateLimiter({ name: "test-limit", maxRequests: 2, windowMs: 10_000 });
  const statuses: number[] = [];
  const headers: Record<string, string> = {};
  const makeReq = () =>
    ({
      socket: { remoteAddress: "127.0.0.1" },
      secure: true,
      header: (k: string) => (k.toLowerCase() === "x-forwarded-proto" ? "https" : undefined),
    }) as never;
  const makeRes = () =>
    ({
      setHeader: (k: string, v: string) => {
        headers[k] = v;
      },
      status: (code: number) => ({
        json: () => {
          statuses.push(code);
        },
      }),
    }) as never;

  applySecurityHeaders(makeReq(), makeRes(), () => undefined);
  assert.equal(headers["X-Content-Type-Options"], "nosniff");
  assert.equal(headers["X-Frame-Options"], "DENY");
  assert.equal(headers["Referrer-Policy"], "no-referrer");
  assert.match(headers["Strict-Transport-Security"] ?? "", /max-age=31536000/);

  let passed = 0;
  limiter(makeReq(), makeRes(), () => { passed += 1; });
  limiter(makeReq(), makeRes(), () => { passed += 1; });
  limiter(makeReq(), makeRes(), () => { passed += 1; });
  assert.equal(passed, 2);
  assert.deepEqual(statuses, [429]);
});

test("WebSessionStore enforces opaque sessions, lockout after 5 failed logins, and clean logout destruction", () => {
  const s = createWebSession({
    user: { id: "u1", email: "user@oshitech.in", first_name: "Test", last_name: "User", role: "school_admin", school: "s1" },
    accessToken: "secret-jwt-never-sent-to-browser",
    refreshToken: "secret-refresh-never-sent-to-browser",
  });
  assert.ok(s.sid.length >= 32);
  assert.equal(getActiveWebSession(s.sid)?.user.email, "user@oshitech.in");
  destroyWebSession(s.sid);
  assert.equal(getActiveWebSession(s.sid), null);

  const lockKey = "127.0.0.1:brute@oshitech.in";
  clearFailedLogin(lockKey);
  for (let i = 0; i < 4; i += 1) {
    recordFailedLogin(lockKey);
    assert.equal(checkLoginLockout(lockKey), false);
  }
  recordFailedLogin(lockKey);
  assert.equal(checkLoginLockout(lockKey), true);
  clearFailedLogin(lockKey);
  assert.equal(checkLoginLockout(lockKey), false);
});

test("Sensitive payload redaction hashes secrets, tokens, Aadhaar, and inline JWTs deterministically", () => {
  const sample = {
    name: "Aarav Kumar",
    class_level: "10",
    password: "SuperSecretPassword123!",
    aadhaar_no: "123456789012",
    nested: {
      api_key: "sk-live-secret-key",
      tokens: { access: "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.signature12345" },
      note: "Authorization failed for Bearer my-secret-token-value-12345",
      amount: 5000,
    },
    list: [{ totp_secret: "JBSWY3DPEHPK3PXP", status: "active" }],
  };

  const strict = redactSensitiveData(sample, { strictUi: true }) as Record<string, unknown>;
  assert.equal(strict.name, "Aarav Kumar");
  assert.equal(strict.class_level, "10");
  assert.match(String(strict.password), /^\[sha256:[0-9a-f]{12}\]$/);
  assert.match(String(strict.aadhaar_no), /^\[sha256:[0-9a-f]{12}\]$/);

  const nested = strict.nested as Record<string, unknown>;
  assert.match(String(nested.api_key), /^\[sha256:[0-9a-f]{12}\]$/);
  assert.match(String(nested.tokens), /^\[sha256:[0-9a-f]{12}\]$/);
  assert.equal(nested.amount, 5000);
  assert.ok(!String(nested.note).includes("my-secret-token-value-12345"));
  assert.match(String(nested.note), /Bearer \[sha256:[0-9a-f]{12}\]/);

  const list = strict.list as Array<Record<string, unknown>>;
  assert.match(String(list[0]!.totp_secret), /^\[sha256:[0-9a-f]{12}\]$/);
  assert.equal(list[0]!.status, "active");

  // Deterministic hash across calls
  const strict2 = redactSensitiveData(sample, { strictUi: true }) as Record<string, unknown>;
  assert.equal(strict2.password, strict.password);
});

test("Role-based action filtering hides internal plumbing and unauthorized modules per role", () => {
  // Internal plumbing hidden from ALL roles
  for (const role of ["super_admin", "school_admin", "stre_admin", "teacher", "student"]) {
    assert.equal(isActionAllowedForRole(role, "get_login_csrf"), false);
    assert.equal(isActionAllowedForRole(role, "set_session_tokens"), false);
  }

  // STRE Admin sees ALL essential read-only STRE + own account actions
  assert.equal(isActionAllowedForRole("stre_admin", "get_stre_dashboard_analytics"), true);
  assert.equal(isActionAllowedForRole("stre_admin", "get_stre_exam_attendance"), true);
  assert.equal(isActionAllowedForRole("stre_admin", "list_stre_registrations"), true);
  assert.equal(isActionAllowedForRole("stre_admin", "get_stre_exam_payments"), true);
  assert.equal(isActionAllowedForRole("stre_admin", "list_stre_exam_slots"), true);
  assert.equal(isActionAllowedForRole("stre_admin", "list_stre_questions"), true);
  assert.equal(isActionAllowedForRole("stre_admin", "list_stre_feedback"), true);
  assert.equal(isActionAllowedForRole("stre_admin", "list_stre_email_logs"), true);
  assert.equal(isActionAllowedForRole("stre_admin", "get_stre_support_counts"), false);
  assert.equal(isActionAllowedForRole("stre_admin", "export_stre_registrations_report"), false);
  assert.equal(isActionAllowedForRole("stre_admin", "create_stre_notice"), false);
  assert.equal(isActionAllowedForRole("stre_admin", "update_profile"), false);
  assert.equal(isActionAllowedForRole("stre_admin", "search_students"), false);
  assert.equal(isActionAllowedForRole("stre_admin", "list_fee_invoices"), false);
  assert.equal(isActionAllowedForRole("stre_admin", "list_security_alerts"), false);

  // School Admin sees ONLY essential school views (no STRE, security alerts, non-essential clutter, or writes)
  assert.equal(isActionAllowedForRole("school_admin", "search_students"), true);
  assert.equal(isActionAllowedForRole("school_admin", "list_fee_invoices"), true);
  assert.equal(isActionAllowedForRole("school_admin", "list_library_books"), false);
  assert.equal(isActionAllowedForRole("school_admin", "list_payroll_runs"), false);
  assert.equal(isActionAllowedForRole("school_admin", "delete_notice"), false);
  assert.equal(isActionAllowedForRole("school_admin", "get_stre_dashboard_analytics"), false);
  assert.equal(isActionAllowedForRole("school_admin", "get_stre_exam_attendance"), false);
  assert.equal(isActionAllowedForRole("school_admin", "get_stre_exam_payments"), false);
  assert.equal(isActionAllowedForRole("school_admin", "list_security_alerts"), false);

  // Accountant only sees fee modules + notifications + own account (matching backend FEE_STAFF)
  assert.equal(isActionAllowedForRole("accountant", "list_fee_invoices"), true);
  assert.equal(isActionAllowedForRole("accountant", "list_fee_structures"), true);
  assert.equal(isActionAllowedForRole("accountant", "search_students"), false);
  assert.equal(isActionAllowedForRole("accountant", "list_payroll_runs"), false);

  // Parent does not get ALL_SCHOOL_ROLES-only notices endpoint
  assert.equal(isActionAllowedForRole("parent", "get_parent_portal"), true);
  assert.equal(isActionAllowedForRole("parent", "list_exam_results"), true);
  assert.equal(isActionAllowedForRole("parent", "list_notices"), false);

  // Student cannot manage users or fees
  assert.equal(isActionAllowedForRole("student", "list_attendance"), true);
  assert.equal(isActionAllowedForRole("student", "list_users"), false);
  assert.equal(isActionAllowedForRole("student", "record_fee_payment"), false);

  // Super Admin can view both school and STRE and security actions (read-only)
  assert.equal(isActionAllowedForRole("super_admin", "list_security_alerts"), true);
  assert.equal(isActionAllowedForRole("super_admin", "get_stre_dashboard_analytics"), true);
  assert.equal(isActionAllowedForRole("super_admin", "search_students"), true);
  assert.equal(isActionAllowedForRole("super_admin", "delete_notice"), false);
});

test("MCP server registers exact 1:1 parity for ALL core + extended tools across Django and FastAPI", async () => {
  const server = createOshitechMcpServer();
  const [clientTransport, serverTransport] = InMemoryTransport.createLinkedPair();
  const client = new Client({ name: "oshitech-test-client", version: "1.0.0" });

  await Promise.all([server.connect(serverTransport), client.connect(clientTransport)]);

  try {
    const toolsResult = await client.listTools();
    const allSuffixes = [...SHARED_TOOL_SUFFIXES, ...EXTENDED_TOOL_SUFFIXES];
    const expectedPerBackend = allSuffixes.length;
    assert.equal(DJANGO_TOOL_NAMES.length, expectedPerBackend);
    assert.equal(FASTAPI_TOOL_NAMES.length, expectedPerBackend);
    assert.equal(toolsResult.tools.length, expectedPerBackend * 2);

    const names = new Set(toolsResult.tools.map((t) => t.name));
    for (const suffix of allSuffixes) {
      assert.ok(names.has(`django_${suffix}`), `Missing django_${suffix}`);
      assert.ok(names.has(`fastapi_${suffix}`), `Missing fastapi_${suffix}`);
    }

    const resourcesResult = await client.listResources();
    assert.equal(resourcesResult.resources.length, 1);
    assert.equal(resourcesResult.resources[0]!.uri, "oshitech://architecture/routing");
  } finally {
    await Promise.all([client.close(), server.close()]);
  }
});
