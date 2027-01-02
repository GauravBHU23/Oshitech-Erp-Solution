import type { Express, NextFunction, Request, Response } from "express";

import { runWithAuthContext } from "../auth/tokenContext.ts";
import {
  checkLoginLockout,
  clearFailedLogin,
  createCsrfToken,
  createWebSession,
  deleteOtpChallenge,
  destroyWebSession,
  getActiveWebSession,
  getOtpChallenge,
  recordFailedLogin,
  sessionCookieName,
  sessionMetadata,
  storeOtpChallenge,
  updateWebSessionTokens,
  WEB_CSRF_COOKIE,
  WEB_SESSION_IDLE_MINUTES,
  WEB_SESSION_MAX_HOURS,
  type SafeErpUser,
  type WebSessionRecord,
} from "../auth/webSessionStore.ts";
import { config } from "../config.ts";
import {
  createRateLimiter,
  getRequestId,
  isHttpsRequest,
  parseCookies,
  resolveClientIp,
  safeEqualStrings,
  verifySameOrigin,
} from "../security/middleware.ts";
import { redactSensitiveData } from "../security/redact.ts";
import {
  FRIENDLY_ACTION_TITLES,
  getDefaultOverviewActionForRole,
  getEssentialActionsForRole,
  getSuggestedPromptsForRole,
  isActionAllowedForRole,
} from "../security/rolePermissions.ts";
import { createOshitechMcpServer } from "../server.ts";
import { djangoService } from "../services/djangoService.ts";
import { fastApiService } from "../services/fastapiService.ts";
import { BackendApiError } from "../services/httpClient.ts";
import { SHARED_TOOL_SUFFIXES } from "../tools/registerBackendTools.ts";
import { EXTENDED_TOOL_SUFFIXES } from "../tools/registerExtendedTools.ts";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { InMemoryTransport } from "@modelcontextprotocol/sdk/inMemory.js";

interface SessionRequest extends Request {
  webSession?: WebSessionRecord;
}

const ALL_TOOL_SUFFIXES = [...SHARED_TOOL_SUFFIXES, ...EXTENDED_TOOL_SUFFIXES];

function setCookieHeader(res: Response, cookie: string): void {
  const existing = res.getHeader("Set-Cookie");
  if (!existing) {
    res.setHeader("Set-Cookie", [cookie]);
  } else if (Array.isArray(existing)) {
    res.setHeader("Set-Cookie", [...existing.map(String), cookie]);
  } else {
    res.setHeader("Set-Cookie", [String(existing), cookie]);
  }
}

function buildCookie(name: string, value: string, opts: {
  httpOnly: boolean;
  secure: boolean;
  maxAge?: number;
  path?: string;
}): string {
  const parts = [
    `${name}=${encodeURIComponent(value)}`,
    `Path=${opts.path ?? "/"}`,
    "SameSite=Lax",
  ];
  if (opts.httpOnly) parts.push("HttpOnly");
  if (opts.secure) parts.push("Secure");
  if (opts.maxAge !== undefined) parts.push(`Max-Age=${opts.maxAge}`);
  return parts.join("; ");
}

function setCsrfCookie(req: Request, res: Response, token?: string): string {
  const value = token ?? createCsrfToken();
  setCookieHeader(
    res,
    buildCookie(WEB_CSRF_COOKIE, value, {
      httpOnly: false,
      secure: isHttpsRequest(req),
      maxAge: WEB_SESSION_MAX_HOURS * 3600,
    }),
  );
  return value;
}

function setSessionCookie(req: Request, res: Response, sid: string): void {
  setCookieHeader(
    res,
    buildCookie(sessionCookieName(isHttpsRequest(req)), sid, {
      httpOnly: true,
      secure: isHttpsRequest(req),
      maxAge: WEB_SESSION_MAX_HOURS * 3600,
    }),
  );
}

function clearAuthCookies(req: Request, res: Response): void {
  const secure = isHttpsRequest(req);
  setCookieHeader(res, buildCookie(sessionCookieName(secure), "", { httpOnly: true, secure, maxAge: 0 }));
  setCookieHeader(res, buildCookie(WEB_CSRF_COOKIE, "", { httpOnly: false, secure, maxAge: 0 }));
}

function requireCsrf(req: Request, res: Response, next: NextFunction): void {
  if (!verifySameOrigin(req)) {
    res.status(403).json({ detail: "Request origin could not be verified." });
    return;
  }
  const cookies = parseCookies(req.header("cookie"));
  const cookieToken = cookies[WEB_CSRF_COOKIE];
  const headerToken = req.header("x-csrftoken");
  if (!cookieToken || !safeEqualStrings(cookieToken, headerToken)) {
    res.status(403).json({ detail: "Security verification failed. Please refresh the page and try again." });
    return;
  }
  next();
}

function requireWebSession(req: SessionRequest, res: Response, next: NextFunction): void {
  const cookies = parseCookies(req.header("cookie"));
  const sid = cookies[sessionCookieName(isHttpsRequest(req))];
  const session = getActiveWebSession(sid);
  if (!session) {
    res.status(401).json({ detail: "Your session has expired. Please sign in again." });
    return;
  }
  req.webSession = session;
  next();
}

function getSetCookieList(headers: Headers): string[] {
  const getSetCookie = (headers as Headers & { getSetCookie?: () => string[] }).getSetCookie;
  const list = typeof getSetCookie === "function" ? getSetCookie.call(headers) : [];
  if (list.length > 0) return list;
  const single = headers.get("set-cookie");
  return single ? [single] : [];
}

function extractCookie(headers: Headers, pattern: RegExp): { name: string; value: string } | undefined {
  for (const cookie of getSetCookieList(headers)) {
    const match = cookie.match(pattern);
    if (match?.[1] && match?.[2]) return { name: match[1], value: match[2] };
  }
  return undefined;
}

function extractSafeUser(body: unknown): SafeErpUser | null {
  if (!body || typeof body !== "object") return null;
  const rec = body as Record<string, unknown>;
  const u = rec.user && typeof rec.user === "object" ? (rec.user as Record<string, unknown>) : null;
  if (!u) return null;
  return {
    id: String(u.id ?? ""),
    email: String(u.email ?? ""),
    first_name: String(u.first_name ?? ""),
    last_name: String(u.last_name ?? ""),
    role: String(u.role ?? ""),
    school: u.school ? String(u.school) : null,
    phone: typeof u.phone === "string" ? u.phone : undefined,
  };
}

function extractTokens(body: unknown): { access?: string; refresh?: string } {
  if (!body || typeof body !== "object") return {};
  const rec = body as Record<string, unknown>;
  const t = rec.tokens && typeof rec.tokens === "object" ? (rec.tokens as Record<string, unknown>) : {};
  return {
    access: typeof t.access === "string" ? t.access : undefined,
    refresh: typeof t.refresh === "string" ? t.refresh : undefined,
  };
}

function friendlyError(status: number, rawMessage: string, requestId: string): { status: number; detail: string } {
  if (status === 401) return { status: 401, detail: "Your session has expired. Please sign in again." };
  if (status === 403) return { status: 403, detail: "You do not have permission to perform this action." };
  if (status === 404) return { status: 404, detail: "The requested record was not found." };
  if (status === 423) return { status: 423, detail: "This account is temporarily locked. Please try again later." };
  if (status === 429) return { status: 429, detail: "Too many requests. Please wait a moment and try again." };
  if (status === 400 || status === 409 || status === 422) {
    // Strip internal service prefixes, URLs, or file paths before showing validation feedback.
    const clean = rawMessage
      .replace(/https?:\/\/\S+/gi, "")
      .replace(/\b(?:django|fastapi|uvicorn|traefik|postgresql|redis)\b/gi, "service")
      .trim()
      .slice(0, 260);
    return { status, detail: clean || "Please check your input and try again." };
  }
  return {
    status: status >= 500 ? 503 : 500,
    detail: `Something went wrong on our side. Please try again shortly. (Reference: ${requestId})`,
  };
}

async function refreshSessionToken(session: WebSessionRecord): Promise<string | null> {
  if (!session.refreshToken) return null;
  if (session.refreshInFlight) return session.refreshInFlight;

  const task = (async () => {
    try {
      const csrfRes = await djangoService.getLoginCsrf();
      const csrfToken = csrfRes.csrf_token ?? session.upstreamCsrfToken;
      const cookieName = session.refreshCookieName ?? "__Secure-oshitech_refresh";
      const cookieParts = [`${cookieName}=${session.refreshToken}`];
      if (csrfToken) cookieParts.push(`csrftoken=${csrfToken}`);

      const headers: Record<string, string> = {
        "X-Client": "mobile",
        "Cookie": cookieParts.join("; "),
      };
      if (csrfToken) headers["X-CSRFToken"] = csrfToken;

      const res = await djangoService.client.requestRaw("/api/v1/auth/refresh/", {
        method: "POST",
        body: { refresh: session.refreshToken },
        headers,
        _skipAuthRefresh: true,
      });

      const tokens = extractTokens(res.body);
      const rc = extractCookie(res.headers, /((?:__Secure-)?(?:oshitech_)?refresh(?:_token)?)=([^;]+)/i);
      if (!tokens.access) return null;

      updateWebSessionTokens(session.sid, {
        access: tokens.access,
        refresh: tokens.refresh ?? rc?.value ?? session.refreshToken,
        upstreamCsrfToken: csrfToken,
        refreshCookieName: rc?.name ?? cookieName,
      });
      return tokens.access;
    } catch {
      destroyWebSession(session.sid);
      return null;
    } finally {
      session.refreshInFlight = null;
    }
  })();

  session.refreshInFlight = task;
  return task;
}

function humanizeToolTitle(suffix: string): string {
  if (FRIENDLY_ACTION_TITLES[suffix]) return FRIENDLY_ACTION_TITLES[suffix];
  return suffix
    .replace(/_/g, " ")
    .replace(/\bstre\b/gi, "STRE")
    .replace(/\bid\b/gi, "ID")
    .replace(/\botp\b/gi, "OTP")
    .replace(/\bcsv\b/gi, "CSV")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function categorizeSuffix(suffix: string): string {
  if (/stre/.test(suffix)) return "Talent Exam";
  if (/student|id_card|parent|promot|import/.test(suffix)) return "Students";
  if (/fee/.test(suffix)) return "Fees";
  if (/attendance/.test(suffix)) return "Attendance";
  if (/exam|admit|result/.test(suffix)) return "Exams";
  if (/timetable|homework|library|transport|inventory|salary|payroll|payslip|appointment|notice|leave/.test(suffix)) return "Campus";
  if (/audit|security|analytics|scheduled_report/.test(suffix)) return "Analytics & Security";
  if (/subscription/.test(suffix)) return "Subscription";
  if (/auth|login|logout|password|session|profile|user|registration|notification_pref/.test(suffix)) return "Accounts";
  if (/academic|course|subject|classroom|teaching|school|teacher/.test(suffix)) return "Academics";
  if (/communication|notification|support|public_overview/.test(suffix)) return "Support & Comms";
  return "General";
}

function isReadOnlySuffix(suffix: string): boolean {
  return /^(list_|get_|search_|export_|verify_|health_|session_status)/.test(suffix);
}

async function callMcpToolWithSession(
  session: WebSessionRecord,
  suffix: string,
  args: Record<string, unknown>,
  preferredService: "core" | "analytics" = "core",
  retried = false,
): Promise<{ ok: boolean; status: number; data: unknown; elapsedMs: number; source: "Core Services" | "Analytics Engine" }> {
  const started = Date.now();
  const prefixes: Array<{ prefix: "django" | "fastapi"; label: "Core Services" | "Analytics Engine" }> =
    preferredService === "analytics"
      ? [
          { prefix: "fastapi", label: "Analytics Engine" },
          { prefix: "django", label: "Core Services" },
        ]
      : [
          { prefix: "django", label: "Core Services" },
          { prefix: "fastapi", label: "Analytics Engine" },
        ];

  let lastStatus = 503;
  let lastError: unknown = { detail: "Service temporarily unavailable." };

  for (const target of prefixes) {
    const server = createOshitechMcpServer();
    const [clientTransport, serverTransport] = InMemoryTransport.createLinkedPair();
    const client = new Client({ name: "oshitech-workspace-ui", version: "1.0.0" });

    try {
      await Promise.all([server.connect(serverTransport), client.connect(clientTransport)]);
      const result = await runWithAuthContext(
        { authorization: `Bearer ${session.accessToken}` },
        () => client.callTool({ name: `${target.prefix}_${suffix}`, arguments: args }),
      );

      const content = Array.isArray(result.content) ? result.content : [];
      const firstText = content[0] && typeof content[0] === "object" && "text" in content[0]
        ? String((content[0] as { text: unknown }).text)
        : "";

      let parsed: unknown = firstText;
      if (firstText) {
        try {
          const obj = JSON.parse(firstText) as Record<string, unknown>;
          parsed = "data" in obj ? obj.data : obj;
        } catch {
          parsed = firstText;
        }
      }

      if (!result.isError) {
        return {
          ok: true,
          status: 200,
          data: parsed,
          elapsedMs: Date.now() - started,
          source: target.label,
        };
      }

      const errObj = parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : {};
      const errStatus = typeof errObj.status === "number" ? errObj.status : 500;
      lastStatus = errStatus;
      lastError = errObj;

      if (errStatus === 401 && !retried) {
        const refreshed = await refreshSessionToken(session);
        if (refreshed) {
          return callMcpToolWithSession(session, suffix, args, preferredService, true);
        }
      }

      // If this was an authorization/validation error from the primary service, return it directly
      // instead of masking it with a fallback call.
      if (errStatus !== 503 && errStatus !== 504 && errStatus !== 502) {
        return {
          ok: false,
          status: errStatus,
          data: parsed,
          elapsedMs: Date.now() - started,
          source: target.label,
        };
      }
    } finally {
      await Promise.allSettled([client.close(), server.close()]);
    }
  }

  return {
    ok: false,
    status: lastStatus,
    data: lastError,
    elapsedMs: Date.now() - started,
    source: preferredService === "analytics" ? "Analytics Engine" : "Core Services",
  };
}

interface ChatRouteMatch {
  suffix: string;
  args: Record<string, unknown>;
  title: string;
  service: "core" | "analytics";
}

function matchChatIntent(message: string, role: string): ChatRouteMatch | null {
  const q = message.trim();
  const low = q.toLowerCase();
  const r = role.trim().toLowerCase();

  const searchAfterKeyword = (pattern: RegExp): string | undefined => {
    const m = q.match(pattern);
    const val = m?.[1]?.trim();
    return val && val.length >= 2 && val.length <= 60 ? val : undefined;
  };

  if (/\b(my profile|who am i|current user|my account|signed in as)\b/.test(low)) {
    return { suffix: "get_current_user", args: {}, title: "Account Profile", service: "core" };
  }
  if (/\b(public overview|site overview|platform stats|public stats)\b/.test(low)) {
    return { suffix: "get_public_overview", args: {}, title: "Public Overview", service: "core" };
  }

  // Dedicated role-aware routing for Talent Exam (STRE) Admin so generic words
  // like "exam", "overview", "notice", "support", "registration" route to STRE tools.
  if (r === "stre_admin") {
    if (/\b(offline|online.*offline|offline.*online|mode|attendance|sheet|all candidates)\b/.test(low)) {
      return { suffix: "get_stre_exam_attendance", args: {}, title: "Online & Offline Candidates", service: "core" };
    }
    if (/\b(payment|payments|ledger|paid|receipt|collection|transaction)\b/.test(low)) {
      return { suffix: "get_stre_exam_payments", args: {}, title: "Fee Payments Ledger", service: "core" };
    }
    if (/\b(slot|slots|shift|shifts|timing|seating)\b/.test(low)) {
      return { suffix: "list_stre_exam_slots", args: {}, title: "Exam Slots", service: "core" };
    }
    if (/\b(question|questions|mcq|question bank|paper)\b/.test(low)) {
      return { suffix: "list_stre_questions", args: {}, title: "Question Bank", service: "core" };
    }
    if (/\b(feedback|review|rating|ratings)\b/.test(low)) {
      return { suffix: "list_stre_feedback", args: {}, title: "Candidate Feedback", service: "core" };
    }
    if (/\b(monitor|live|online)\b/.test(low)) {
      return { suffix: "get_stre_online_monitor", args: {}, title: "Live Exam Monitor", service: "analytics" };
    }
    if (/\b(email log|mail log|failed email|sent email|email list)\b/.test(low)) {
      return { suffix: "list_stre_email_logs", args: {}, title: "Email Logs", service: "core" };
    }
    if (/\b(email|mail|delivery|log)\b/.test(low)) {
      return { suffix: "get_stre_email_logs_summary", args: {}, title: "Email Delivery Summary", service: "analytics" };
    }
    if (/\b(support count|ticket count)\b/.test(low)) {
      return { suffix: "get_stre_support_counts", args: {}, title: "Support Counts", service: "analytics" };
    }
    if (/\b(support|ticket|objection|help|query|count)\b/.test(low)) {
      return { suffix: "list_stre_support_tickets", args: {}, title: "Exam Support Tickets", service: "core" };
    }
    if (/\b(notice|notices|announcement|circular)\b/.test(low)) {
      return { suffix: "list_stre_notices", args: {}, title: "Exam Notices", service: "core" };
    }
    if (/\b(registration|registrations|candidate|candidates|enrolled|export)\b/.test(low)) {
      const search = searchAfterKeyword(/(?:named?|called|search|find|for)\s+([A-Za-z0-9@._ -]{2,40})/i);
      return { suffix: "list_stre_registrations", args: search ? { search } : {}, title: "Exam Registrations", service: "core" };
    }
    if (/\b(subject|subjects)\b/.test(low)) {
      return { suffix: "list_stre_subjects", args: {}, title: "Exam Subjects", service: "core" };
    }
    if (/\b(result|results|marks|rank|merit)\b/.test(low)) {
      return { suffix: "list_stre_results", args: {}, title: "Exam Results", service: "core" };
    }
    if (/\b(overview|dashboard|summary|analytics|kpi|stats|metrics|stre|talent)\b/.test(low)) {
      return { suffix: "get_stre_dashboard_analytics", args: {}, title: "Exam Overview", service: "analytics" };
    }
    if (/\b(exam|exams|schedule|date|fee|venue)\b/.test(low)) {
      return { suffix: "list_stre_exams", args: {}, title: "Exams List", service: "core" };
    }
    return null;
  }

  // Explicit STRE phrases for Super Admin too
  if (/\b(stre|talent exam)\b/.test(low)) {
    if (/\b(offline|attendance|mode)\b/.test(low)) return { suffix: "get_stre_exam_attendance", args: {}, title: "Online & Offline Candidates", service: "core" };
    if (/\b(payment|payments|ledger|paid)\b/.test(low)) return { suffix: "get_stre_exam_payments", args: {}, title: "Fee Payments Ledger", service: "core" };
    if (/\b(slot|slots|shift)\b/.test(low)) return { suffix: "list_stre_exam_slots", args: {}, title: "Exam Slots", service: "core" };
    if (/\b(question|questions|mcq)\b/.test(low)) return { suffix: "list_stre_questions", args: {}, title: "Question Bank", service: "core" };
    if (/\b(feedback|rating)\b/.test(low)) return { suffix: "list_stre_feedback", args: {}, title: "Candidate Feedback", service: "core" };
    if (/\b(monitor|live|online)\b/.test(low)) return { suffix: "get_stre_online_monitor", args: {}, title: "Live Exam Monitor", service: "analytics" };
    if (/\b(registration|registrations|candidate)\b/.test(low)) return { suffix: "list_stre_registrations", args: {}, title: "Exam Registrations", service: "core" };
    if (/\b(support|ticket)\b/.test(low)) return { suffix: "list_stre_support_tickets", args: {}, title: "Exam Support Tickets", service: "core" };
    if (/\b(notice|notices)\b/.test(low)) return { suffix: "list_stre_notices", args: {}, title: "Exam Notices", service: "core" };
    if (/\b(email log|mail log)\b/.test(low)) return { suffix: "list_stre_email_logs", args: {}, title: "Email Logs", service: "core" };
    if (/\b(email|mail)\b/.test(low)) return { suffix: "get_stre_email_logs_summary", args: {}, title: "Email Delivery Summary", service: "analytics" };
    return { suffix: "get_stre_dashboard_analytics", args: {}, title: "Exam Overview", service: "analytics" };
  }

  if (/\b(overview|dashboard|summary|kpi|analytics|metrics|stats)\b/.test(low) && !/\b(fee|attendance|stre|talent|email)\b/.test(low)) {
    return { suffix: "get_admin_analytics_overview", args: {}, title: "Organization Overview", service: "analytics" };
  }
  if (/\b(pending registration|registration request|new admission request|self[- ]registration)\b/.test(low)) {
    return { suffix: "list_registration_requests", args: { status: "pending" }, title: "Pending Registration Requests", service: "core" };
  }
  if (/\b(student|students|admission)\b/.test(low)) {
    const search = searchAfterKeyword(/(?:named?|called|search|find|for)\s+([A-Za-z0-9@._ -]{2,40})/i);
    return { suffix: "search_students", args: search ? { search } : {}, title: search ? `Students matching "${search}"` : "Students Directory", service: "core" };
  }
  if (/\b(fee collection|collected today|collection analytics)\b/.test(low)) {
    return { suffix: "get_fee_collection_analytics", args: {}, title: "Fee Collection Analytics", service: "analytics" };
  }
  if (/\b(overdue|unpaid|pending fee|pending invoice)\b/.test(low)) {
    return { suffix: "list_fee_invoices", args: { status: low.includes("overdue") ? "overdue" : "unpaid" }, title: "Pending & Overdue Fee Invoices", service: "core" };
  }
  if (/\b(fee summary|fees summary|invoice summary|fee status)\b/.test(low)) {
    return { suffix: "get_fee_invoice_summary", args: {}, title: "Fee Summary", service: "core" };
  }
  if (/\b(fee structure)\b/.test(low)) {
    return { suffix: "list_fee_structures", args: {}, title: "Fee Structures", service: "core" };
  }
  if (/\b(payment|payments|receipt)\b/.test(low)) {
    return { suffix: "list_fee_payments", args: {}, title: "Recent Fee Payments", service: "core" };
  }
  if (/\b(fee|fees|invoice)\b/.test(low)) {
    return { suffix: "get_fee_invoice_summary", args: {}, title: "Fee Summary", service: "core" };
  }
  if (/\b(attendance)\b/.test(low)) {
    const dateMatch = q.match(/\b(\d{4}-\d{2}-\d{2})\b/);
    return { suffix: "list_attendance", args: dateMatch ? { date: dateMatch[1] } : {}, title: "Attendance Records", service: "core" };
  }
  if (/\b(teacher|teachers|faculty|staff)\b/.test(low)) {
    return { suffix: "list_teachers", args: {}, title: "Teachers Directory", service: "core" };
  }
  if (/\b(classroom|classrooms|sections?)\b/.test(low)) {
    return { suffix: "list_classrooms", args: {}, title: "Classrooms", service: "core" };
  }
  if (/\b(school|schools)\b/.test(low)) {
    return { suffix: "list_schools", args: {}, title: "Schools", service: "core" };
  }
  if (/\b(user|users|accounts?|roles?)\b/.test(low)) {
    return { suffix: "list_users", args: {}, title: "User Directory", service: "core" };
  }
  if (/\b(exam result|results?|marks|grades?)\b/.test(low)) {
    return { suffix: "list_exam_results", args: {}, title: "Exam Results", service: "core" };
  }
  if (/\b(exam schedule|schedule)\b/.test(low)) {
    return { suffix: "list_exam_schedules", args: {}, title: "Exam Schedules", service: "core" };
  }
  if (/\b(admit card)\b/.test(low)) {
    return { suffix: "list_admit_cards", args: {}, title: "Admit Cards", service: "core" };
  }
  if (/\b(exam|exams)\b/.test(low)) {
    return { suffix: "list_exams", args: {}, title: "Exams", service: "core" };
  }
  if (/\b(notice|notices|announcement|circular|holiday)\b/.test(low)) {
    return { suffix: "list_notices", args: {}, title: "Notices", service: "core" };
  }
  if (/\b(leave)\b/.test(low)) {
    return { suffix: "list_leave_requests", args: {}, title: "Leave Requests", service: "core" };
  }
  if (/\b(homework)\b/.test(low)) {
    return { suffix: "list_homework", args: {}, title: "Homework", service: "core" };
  }
  if (/\b(timetable|period)\b/.test(low)) {
    return { suffix: "list_timetable", args: {}, title: "Timetable", service: "core" };
  }
  if (/\b(library|book|books|loan)\b/.test(low)) {
    return { suffix: low.includes("loan") ? "list_library_loans" : "list_library_books", args: {}, title: low.includes("loan") ? "Library Loans" : "Library Catalog", service: "core" };
  }
  if (/\b(transport|bus|vehicle|route)\b/.test(low)) {
    return { suffix: low.includes("route") ? "list_transport_routes" : "list_transport_vehicles", args: {}, title: low.includes("route") ? "Transport Routes" : "Transport Vehicles", service: "core" };
  }
  if (/\b(inventory|stock)\b/.test(low)) {
    return { suffix: "list_inventory_items", args: {}, title: "Inventory Items", service: "core" };
  }
  if (/\b(payroll|salary|payslip)\b/.test(low)) {
    return { suffix: low.includes("slip") ? "list_payslips" : "list_payroll_runs", args: {}, title: "Payroll", service: "core" };
  }
  if (/\b(security alert|alerts?|suspicious|threat)\b/.test(low)) {
    return { suffix: "list_security_alerts", args: {}, title: "Security Alerts", service: "analytics" };
  }
  if (/\b(audit|activity log|logs)\b/.test(low)) {
    return { suffix: "list_audit_logs", args: {}, title: "Audit Logs", service: "analytics" };
  }
  if (/\b(support|ticket|enquir|inbox)\b/.test(low)) {
    return { suffix: "list_support_requests", args: {}, title: "Support Requests", service: "core" };
  }
  if (/\b(subscription|plan|billing|usage)\b/.test(low)) {
    return {
      suffix: low.includes("usage") ? "get_subscription_usage" : low.includes("plan") || low.includes("catalog") ? "get_subscription_catalog" : "get_subscription_me",
      args: {},
      title: "Subscription",
      service: "core",
    };
  }
  if (/\b(stre|talent exam)\b/.test(low)) {
    return { suffix: "get_stre_dashboard_analytics", args: {}, title: "Talent Exam Overview", service: "analytics" };
  }
  if (/\b(health|status|online|service)\b/.test(low)) {
    return { suffix: "health_check", args: {}, title: "Service Status", service: "core" };
  }
  return null;
}

function summarizeResponseData(title: string, data: unknown): string {
  if (!data || typeof data !== "object") {
    return `Here is the latest result for ${title}.`;
  }
  if (Array.isArray(data)) {
    return `Found ${data.length} record${data.length === 1 ? "" : "s"} in ${title}.`;
  }
  const rec = data as Record<string, unknown>;
  if (Array.isArray(rec.results)) {
    const total = typeof rec.count === "number" ? rec.count : rec.results.length;
    return `Found ${total} record${total === 1 ? "" : "s"} in ${title} (showing ${rec.results.length}).`;
  }
  if (title === "Fee Summary" && "total" in rec && "collected" in rec) {
    return `Fee summary loaded: Total billed ${rec.total}, collected ${rec.collected}, due ${rec.due ?? "0"}.`;
  }
  if (title === "Exam Overview" && rec.open_exam && typeof rec.open_exam === "object") {
    const oe = rec.open_exam as Record<string, unknown>;
    return `${oe.title ?? "Active Exam"} (${oe.code ?? "Exam"}): ${oe.registration_count ?? 0} registration(s), registration is ${oe.is_accepting ? "open" : "closed"}, exam date ${oe.exam_date ?? "TBA"}.`;
  }
  if (title === "Public Overview" && "schools" in rec) {
    return `Current public overview: ${rec.schools} school(s), ${rec.students} student(s), ${rec.teachers} teacher(s), and ${rec.stre_registrations} talent exam registration(s).`;
  }
  return `Here is the latest data for ${title}.`;
}

function sanitizeDataForUi(data: unknown): unknown {
  return redactSensitiveData(data, { strictUi: true });
}

export function registerWebApiRoutes(app: Express): void {
  const csrfRateLimit = createRateLimiter({ name: "ui_csrf", maxRequests: 60, windowMs: 60_000 });
  const captchaRateLimit = createRateLimiter({ name: "ui_captcha", maxRequests: 30, windowMs: 60_000 });
  const loginRateLimit = createRateLimiter({ name: "ui_login", maxRequests: 10, windowMs: 60_000 });
  const otpRateLimit = createRateLimiter({ name: "ui_otp", maxRequests: 10, windowMs: 60_000 });
  const apiRateLimit = createRateLimiter({
    name: "ui_api",
    maxRequests: 60,
    windowMs: 60_000,
    keyFn: (req) => {
      const s = (req as SessionRequest).webSession;
      return s ? `sid:${s.sid}` : `ip:${resolveClientIp(req)}`;
    },
  });

  // Always prevent caching on workspace API responses.
  app.use("/ui/api", (_req: Request, res: Response, next: NextFunction) => {
    res.setHeader("Cache-Control", "no-store, private");
    res.setHeader("Pragma", "no-cache");
    next();
  });

  // ---- Auth bootstrap & captcha ----
  app.get("/ui/api/auth/csrf", csrfRateLimit, (req: Request, res: Response) => {
    setCsrfCookie(req, res);
    res.status(200).json({
      ok: true,
      turnstile_site_key: config.turnstileSiteKey || null,
    });
  });

  app.get("/ui/api/auth/captcha", captchaRateLimit, async (req: Request, res: Response) => {
    try {
      const data = (await djangoService.getLoginCaptcha()) as { id?: string; svg?: string };
      res.status(200).json({ id: data.id ?? "", svg: data.svg ?? "" });
    } catch {
      res.status(503).json({
        detail: `Unable to load security verification right now. Please try again. (Reference: ${getRequestId(req)})`,
      });
    }
  });

  // ---- Sign In (Email + Password + Text Captcha + Turnstile + Admin OTP support) ----
  app.post("/ui/api/auth/login", loginRateLimit, requireCsrf, async (req: Request, res: Response) => {
    const requestId = getRequestId(req);
    const body = (req.body ?? {}) as Record<string, unknown>;
    const email = String(body.email ?? "").trim().toLowerCase();
    const password = String(body.password ?? "");
    const captchaId = String(body.captcha_id ?? "").trim();
    const captcha = String(body.captcha ?? "").trim();
    const turnstileToken = String(body.turnstile_token ?? "").trim();
    const authenticatorCode = String(body.authenticator_code ?? "").trim();
    const rawPortalRole = String(body.portal_role ?? "").trim().toLowerCase();
    const ALLOWED_PORTAL_ROLES = new Set([
      "super_admin",
      "school_admin",
      "accountant",
      "teacher",
      "student",
      "parent",
      "exam_controller",
      "stre_admin",
    ]);
    const portalRole = rawPortalRole && ALLOWED_PORTAL_ROLES.has(rawPortalRole) ? rawPortalRole : "";

    if (!email || !password || !captchaId || !captcha) {
      res.status(400).json({ detail: "Please enter your email, password, and security code." });
      return;
    }
    if (rawPortalRole && !portalRole) {
      res.status(400).json({ detail: "Please select a valid account type." });
      return;
    }
    if (!turnstileToken) {
      res.status(400).json({ detail: "Please complete the human verification check." });
      return;
    }

    const ip = resolveClientIp(req);
    const lockKey = `${ip}:${email}`;
    if (checkLoginLockout(lockKey) || checkLoginLockout(`email:${email}`)) {
      res.status(423).json({ detail: "This account is temporarily locked. Please try again in a few minutes." });
      return;
    }

    try {
      const csrfRes = await djangoService.getLoginCsrf();
      const extraHeaders: Record<string, string> = { "X-Client": "mobile" };
      if (csrfRes.csrf_token) {
        extraHeaders["X-CSRFToken"] = csrfRes.csrf_token;
        extraHeaders["Cookie"] = `csrftoken=${csrfRes.csrf_token}`;
      }

      const payload: Record<string, unknown> = {
        email,
        password,
        captcha_id: captchaId,
        captcha,
        turnstile_token: turnstileToken,
      };
      if (portalRole) payload.portal_role = portalRole;
      if (authenticatorCode) payload.authenticator_code = authenticatorCode;

      const loginRes = await djangoService.client.requestRaw("/api/v1/auth/login/", {
        method: "POST",
        body: payload,
        headers: extraHeaders,
        _skipAuthRefresh: true,
      });

      const resBody = (loginRes.body ?? {}) as Record<string, unknown>;

      // Handle Admin Email OTP second step seamlessly (HTTP 202)
      if (resBody.code === "admin_email_otp_required" && typeof resBody.challenge_id === "string") {
        clearFailedLogin(lockKey);
        const challenge = storeOtpChallenge({
          backendChallengeId: resBody.challenge_id,
          emailHint: String(resBody.email_hint ?? "your email"),
          ip,
        });
        res.status(202).json({
          code: "admin_email_otp_required",
          challenge_id: challenge.id,
          email_hint: challenge.emailHint,
          resend_after: Number(resBody.resend_after ?? 60),
          detail: `A 6-digit verification code has been sent to ${challenge.emailHint}.`,
        });
        return;
      }

      const tokens = extractTokens(resBody);
      const user = extractSafeUser(resBody);
      const refreshCookie = extractCookie(loginRes.headers, /((?:__Secure-)?(?:oshitech_)?refresh(?:_token)?)=([^;]+)/i);

      if (!tokens.access || !user) {
        recordFailedLogin(lockKey);
        res.status(401).json({ detail: "Unable to complete sign-in. Please verify your credentials." });
        return;
      }

      clearFailedLogin(lockKey);
      clearFailedLogin(`email:${email}`);

      const session = createWebSession({
        user,
        accessToken: tokens.access,
        refreshToken: tokens.refresh ?? refreshCookie?.value,
        upstreamCsrfToken: csrfRes.csrf_token ?? undefined,
        refreshCookieName: refreshCookie?.name,
      });

      setSessionCookie(req, res, session.sid);
      setCsrfCookie(req, res);

      res.status(200).json({
        user: session.user,
        session: sessionMetadata(session),
        suggestions: getSuggestedPromptsForRole(session.user.role),
        overview_action: getDefaultOverviewActionForRole(session.user.role),
      });
    } catch (error) {
      if (error instanceof BackendApiError) {
        if (error.status === 401 || error.status === 403 || error.status === 423) {
          recordFailedLogin(lockKey);
          recordFailedLogin(`email:${email}`);
        }
        const safe = friendlyError(error.status, error.message, requestId);
        res.status(safe.status).json({
          detail: safe.detail,
          code:
            error.details && typeof error.details === "object" && "code" in error.details
              ? String((error.details as Record<string, unknown>).code)
              : undefined,
        });
        return;
      }
      res.status(503).json({
        detail: `Sign-in is temporarily unavailable. Please try again. (Reference: ${requestId})`,
      });
    }
  });

  // ---- Admin Email OTP Verify ----
  app.post("/ui/api/auth/login/verify-otp", otpRateLimit, requireCsrf, async (req: Request, res: Response) => {
    const requestId = getRequestId(req);
    const body = (req.body ?? {}) as Record<string, unknown>;
    const challengeId = String(body.challenge_id ?? "").trim();
    const code = String(body.code ?? "").trim();
    const pending = getOtpChallenge(challengeId);

    if (!pending || pending.ip !== resolveClientIp(req)) {
      res.status(400).json({ detail: "This verification session has expired. Please sign in again." });
      return;
    }
    if (!/^\d{6}$/.test(code)) {
      res.status(400).json({ detail: "Please enter the 6-digit verification code." });
      return;
    }

    try {
      const csrfRes = await djangoService.getLoginCsrf();
      const extraHeaders: Record<string, string> = { "X-Client": "mobile" };
      if (csrfRes.csrf_token) {
        extraHeaders["X-CSRFToken"] = csrfRes.csrf_token;
        extraHeaders["Cookie"] = `csrftoken=${csrfRes.csrf_token}`;
      }
      const verifyRes = await djangoService.client.requestRaw("/api/v1/auth/login/verify-otp/", {
        method: "POST",
        body: { challenge_id: pending.backendChallengeId, code },
        headers: extraHeaders,
        _skipAuthRefresh: true,
      });
      const tokens = extractTokens(verifyRes.body);
      const user = extractSafeUser(verifyRes.body);
      const refreshCookie = extractCookie(verifyRes.headers, /((?:__Secure-)?(?:oshitech_)?refresh(?:_token)?)=([^;]+)/i);

      if (!tokens.access || !user) {
        res.status(401).json({ detail: "Invalid verification code. Please try again." });
        return;
      }

      deleteOtpChallenge(challengeId);
      const session = createWebSession({
        user,
        accessToken: tokens.access,
        refreshToken: tokens.refresh ?? refreshCookie?.value,
        upstreamCsrfToken: csrfRes.csrf_token ?? undefined,
        refreshCookieName: refreshCookie?.name,
      });
      setSessionCookie(req, res, session.sid);
      setCsrfCookie(req, res);

      res.status(200).json({
        user: session.user,
        session: sessionMetadata(session),
        suggestions: getSuggestedPromptsForRole(session.user.role),
        overview_action: getDefaultOverviewActionForRole(session.user.role),
      });
    } catch (error) {
      if (error instanceof BackendApiError) {
        const safe = friendlyError(error.status, error.message, requestId);
        res.status(safe.status).json({ detail: safe.detail });
        return;
      }
      res.status(503).json({
        detail: `Verification is temporarily unavailable. Please try again. (Reference: ${requestId})`,
      });
    }
  });

  app.post("/ui/api/auth/login/resend-otp", otpRateLimit, requireCsrf, async (req: Request, res: Response) => {
    const requestId = getRequestId(req);
    const body = (req.body ?? {}) as Record<string, unknown>;
    const challengeId = String(body.challenge_id ?? "").trim();
    const pending = getOtpChallenge(challengeId);
    if (!pending || pending.ip !== resolveClientIp(req)) {
      res.status(400).json({ detail: "This verification session has expired. Please sign in again." });
      return;
    }
    try {
      const csrfRes = await djangoService.getLoginCsrf();
      const extraHeaders: Record<string, string> = { "X-Client": "mobile" };
      if (csrfRes.csrf_token) {
        extraHeaders["X-CSRFToken"] = csrfRes.csrf_token;
        extraHeaders["Cookie"] = `csrftoken=${csrfRes.csrf_token}`;
      }
      const resendRes = await djangoService.client.requestRaw("/api/v1/auth/login/resend-otp/", {
        method: "POST",
        body: { challenge_id: pending.backendChallengeId },
        headers: extraHeaders,
        _skipAuthRefresh: true,
      });
      const rBody = (resendRes.body ?? {}) as Record<string, unknown>;
      res.status(200).json({
        detail: String(rBody.detail ?? "A new verification code has been sent."),
        resend_after: Number(rBody.resend_after ?? 60),
      });
    } catch (error) {
      if (error instanceof BackendApiError) {
        const safe = friendlyError(error.status, error.message, requestId);
        res.status(safe.status).json({ detail: safe.detail });
        return;
      }
      res.status(503).json({ detail: `Unable to resend code right now. (Reference: ${requestId})` });
    }
  });

  // ---- Current Session (no tokens ever returned!) ----
  app.get("/ui/api/auth/me", requireWebSession, (req: SessionRequest, res: Response) => {
    const session = req.webSession!;
    res.status(200).json({
      user: session.user,
      session: sessionMetadata(session),
      suggestions: getSuggestedPromptsForRole(session.user.role),
      overview_action: getDefaultOverviewActionForRole(session.user.role),
    });
  });

  // ---- Sign Out ----
  app.post("/ui/api/auth/logout", requireCsrf, async (req: Request, res: Response) => {
    const cookies = parseCookies(req.header("cookie"));
    const sid = cookies[sessionCookieName(isHttpsRequest(req))];
    const existing = destroyWebSession(sid);
    if (existing?.refreshToken) {
      try {
        const csrfRes = await djangoService.getLoginCsrf();
        const cookieName = existing.refreshCookieName ?? "__Secure-oshitech_refresh";
        const cookieParts = [`${cookieName}=${existing.refreshToken}`];
        if (csrfRes.csrf_token) cookieParts.push(`csrftoken=${csrfRes.csrf_token}`);
        const headers: Record<string, string> = { "X-Client": "mobile", Cookie: cookieParts.join("; ") };
        if (csrfRes.csrf_token) headers["X-CSRFToken"] = csrfRes.csrf_token;
        await djangoService.client.requestRaw("/api/v1/auth/logout/", {
          method: "POST",
          body: { refresh: existing.refreshToken },
          headers,
          _skipAuthRefresh: true,
        });
      } catch {
        // Best-effort upstream revoke; local server session is already destroyed.
      }
    }
    clearAuthCookies(req, res);
    res.status(200).json({ detail: "Signed out successfully." });
  });

  // ---- Safe Workspace Status (authenticated only — hides ports, URLs, and framework names) ----
  app.get("/ui/api/status", requireWebSession, apiRateLimit, async (req: SessionRequest, res: Response) => {
    const [core, analytics] = await Promise.all([
      djangoService.client.probeHealth(),
      fastApiService.client.probeHealth(),
    ]);
    const allowedCount = getEssentialActionsForRole(req.webSession!.user.role).length;
    res.status(200).json({
      core_services: core.reachable ? "operational" : "unavailable",
      analytics_engine: analytics.reachable ? "operational" : "unavailable",
      total_tools: allowedCount,
      session: sessionMetadata(req.webSession!),
      idle_minutes: WEB_SESSION_IDLE_MINUTES,
      max_hours: WEB_SESSION_MAX_HOURS,
    });
  });

  // ---- Essential Read-Only Action Catalog (curated per role, ordered by importance!) ----
  app.get("/ui/api/tools", requireWebSession, apiRateLimit, (req: SessionRequest, res: Response) => {
    const role = req.webSession!.user.role;
    const tools = getEssentialActionsForRole(role).map((suffix) => ({
      id: suffix,
      title: humanizeToolTitle(suffix),
      category: categorizeSuffix(suffix),
      access: "read",
    }));
    res.status(200).json({ total: tools.length, tools });
  });

  // ---- Isolated Action Execution (Role-Enforced + Cookie Session + CSRF + Auto-Refresh) ----
  app.post("/ui/api/tools/call", requireWebSession, apiRateLimit, requireCsrf, async (req: SessionRequest, res: Response) => {
    const requestId = getRequestId(req);
    const body = (req.body ?? {}) as Record<string, unknown>;
    const toolId = String(body.tool ?? "").trim();
    const args = body.arguments && typeof body.arguments === "object" && !Array.isArray(body.arguments)
      ? (body.arguments as Record<string, unknown>)
      : {};
    const serviceChoice = body.service === "analytics" ? "analytics" : "core";

    if (!ALL_TOOL_SUFFIXES.includes(toolId as (typeof ALL_TOOL_SUFFIXES)[number])) {
      res.status(400).json({ detail: "The requested action is not available." });
      return;
    }
    if (!isActionAllowedForRole(req.webSession!.user.role, toolId)) {
      res.status(403).json({ detail: "You do not have permission to access this action." });
      return;
    }

    const result = await callMcpToolWithSession(req.webSession!, toolId, args, serviceChoice);
    if (!result.ok) {
      const errObj = result.data && typeof result.data === "object" ? (result.data as Record<string, unknown>) : {};
      const msg = typeof errObj.error === "string" ? errObj.error : typeof errObj.detail === "string" ? errObj.detail : "";
      const safe = friendlyError(result.status, msg, requestId);
      res.status(safe.status).json({ ok: false, detail: safe.detail, latency_ms: result.elapsedMs, request_id: requestId });
      return;
    }

    res.status(200).json({
      ok: true,
      tool: toolId,
      title: humanizeToolTitle(toolId),
      source: result.source,
      latency_ms: result.elapsedMs,
      data: sanitizeDataForUi(result.data),
      request_id: requestId,
    });
  });

  // ---- Built-in English Assistant Chat (strictly read-only auto-execution) ----
  app.post("/ui/api/chat", requireWebSession, apiRateLimit, requireCsrf, async (req: SessionRequest, res: Response) => {
    const requestId = getRequestId(req);
    const body = (req.body ?? {}) as Record<string, unknown>;
    const message = String(body.message ?? "").trim().slice(0, 600);

    if (!message) {
      res.status(400).json({ detail: "Please type a question to continue." });
      return;
    }

    const match = matchChatIntent(message, req.webSession!.user.role);
    if (!match || !isActionAllowedForRole(req.webSession!.user.role, match.suffix)) {
      const suggestions = getSuggestedPromptsForRole(req.webSession!.user.role);
      res.status(200).json({
        reply: match
          ? "You do not have permission to view that section. Here are actions available for your account:"
          : "I can help you explore your authorized workspace data. Try one of the quick options below:",
        suggestions,
        request_id: requestId,
      });
      return;
    }

    const result = await callMcpToolWithSession(req.webSession!, match.suffix, match.args, match.service);
    if (!result.ok) {
      const errObj = result.data && typeof result.data === "object" ? (result.data as Record<string, unknown>) : {};
      const msg = typeof errObj.error === "string" ? errObj.error : typeof errObj.detail === "string" ? errObj.detail : "";
      const safe = friendlyError(result.status, msg, requestId);
      res.status(result.status === 401 ? 401 : 200).json({
        reply: safe.detail,
        error: true,
        title: match.title,
        latency_ms: result.elapsedMs,
        request_id: requestId,
      });
      return;
    }

    const cleanData = sanitizeDataForUi(result.data);
    res.status(200).json({
      reply: summarizeResponseData(match.title, cleanData),
      title: match.title,
      source: result.source,
      latency_ms: result.elapsedMs,
      data: cleanData,
      request_id: requestId,
    });
  });
}
