/* eslint-disable @typescript-eslint/no-explicit-any */
// Sab requests same-origin /api/v1/... par jati hain (Nginx in production, Next proxy in dev).
// Auth httpOnly cookies me hai; JS ko token kabhi nahi dikhta.
const BASE = "/api/v1";
export const NGROK_SKIP_BROWSER_WARNING_HEADERS = {
  "ngrok-skip-browser-warning": "true",
};

export class ApiError extends Error {
  constructor(public status: number, message: string, public data?: unknown, public retryAfterSeconds?: number) {
    super(message);
  }
}

function getCookie(name: string): string {
  if (typeof document === "undefined") return "";
  const m = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)"));
  return m ? decodeURIComponent(m[1]) : "";
}

let csrfRequest: Promise<void> | null = null;
function deadline(ms: number) {
  // Older WebViews do not implement AbortSignal.timeout.
  if (typeof AbortSignal.timeout === "function") return AbortSignal.timeout(ms);
  const controller = new AbortController();
  setTimeout(() => controller.abort(), ms);
  return controller.signal;
}
async function ensureCsrf() {
  if (getCookie("csrftoken")) return;
  if (!csrfRequest) {
    csrfRequest = fetch(`${BASE}/auth/csrf/`, {
      signal: deadline(12000),
      cache: "no-store",
      credentials: "include",
      headers: NGROK_SKIP_BROWSER_WARNING_HEADERS,
    }).then((response) => {
      if (!response.ok && !getCookie("csrftoken")) throw responseError(response);
    }).finally(() => { csrfRequest = null; });
  }
  await csrfRequest;
}

function flatten(data: any): string {
  if (!data) return "Something went wrong. Please try again.";
  if (typeof data === "string") return data;
  if (Array.isArray(data)) return data.map(flatten).join(" ");
  if (typeof data === "object") {
    if (data.detail) return flatten(data.detail);
    return Object.entries(data)
      .map(([k, v]) => (k === "non_field_errors" ? flatten(v) : `${k}: ${flatten(v)}`))
      .join(" | ");
  }
  return String(data);
}

function friendly(status: number, message: string, retryAfter?: number) {
  if (status === 403 && /permission|credentials/i.test(message)) return "You do not have permission to do this.";
  // Keep infrastructure details (429/Retry-After seconds) out of the UI.
  // The client retries safe reads below; mutations get a short, actionable
  // message instead of exposing an internal throttle window.
  if (status === 429) return "We're seeing unusually high traffic right now. Please wait a moment and try again.";
  if (status === 503) return "Our service is handling heavy demand at the moment. Please try again shortly.";
  if (status >= 500) return "Our service is temporarily unavailable. Our team has been notified — please try again in a few minutes.";
  return message;
}

// Shown for BOTH reads and writes (unlike a normal error toast, which only fires for
// writes) because a full outage leaves a page with no data at all rather than a failed
// action the user can simply retry — silence here would look like a broken product.
const SERVICE_DOWN_MESSAGE = "We're unable to reach our servers right now. Please check your connection, or try again in a few minutes.";
let lastServiceDownNotifyAt = 0;
function notifyServiceDown() {
  const now = Date.now();
  if (now - lastServiceDownNotifyAt < 15000) return; // one notice per outage, not one per failed widget
  lastServiceDownNotifyAt = now;
  notifyError(SERVICE_DOWN_MESSAGE);
}

function responseError(response: Response, data?: unknown) {
  const header = response.headers?.get("Retry-After");
  const seconds = header && /^\d+$/.test(header) ? Number(header) : header ? Math.ceil((Date.parse(header) - Date.now()) / 1000) : 0;
  const retryAfter = seconds > 0 && Number.isFinite(seconds) ? seconds : undefined;
  let message = friendly(response.status, flatten(data), retryAfter);
  // Server errors carry a reference that matches the backend log line, so a user can
  // quote it to support and a developer can find the exact failure.
  if (response.status >= 500) {
    const body = data && typeof data === "object" ? data as { reference?: unknown } : {};
    const reference = typeof body.reference === "string" ? body.reference : response.headers?.get("X-Request-ID");
    if (reference) message = `${message} (Reference: ${reference})`;
  }
  return new ApiError(response.status, message, data, retryAfter);
}

function notifyError(message: string) {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new CustomEvent("oshitech:toast", { detail: { id: Date.now() + Math.random(), kind: "error", message } }));
}

async function doRefresh(): Promise<boolean | ApiError> {
  const sendRefresh = async () => {
    try {
      await ensureCsrf();
      const r = await fetch(`${BASE}/auth/refresh/`, {
        signal: deadline(15000),
        method: "POST",
        credentials: "include",
        headers: {
          ...NGROK_SKIP_BROWSER_WARNING_HEADERS,
          "X-CSRFToken": getCookie("csrftoken"),
        },
      });
      if (r.ok) return true;
      return r.status === 401 ? false : responseError(r);
    } catch (error) {
      if (error instanceof ApiError) return error;
      return new ApiError(0, "Could not reach the server to refresh your session. Please try again.");
    }
  };

  // Refresh tokens rotate. Serialize tabs so two keep-alive requests cannot
  // race, blacklist the same refresh token and clear each other's cookies.
  if (typeof navigator !== "undefined" && navigator.locks) {
    return navigator.locks.request("oshitech-auth-refresh", sendRefresh);
  }
  return sendRefresh();
}

let refreshing: Promise<boolean | ApiError> | null = null;
let refreshCooldown: { error: ApiError; until: number } | undefined;
function refresh() {
  if (refreshCooldown && Date.now() < refreshCooldown.until) {
    const seconds = Math.ceil((refreshCooldown.until - Date.now()) / 1000);
    return Promise.resolve(new ApiError(429, friendly(429, "", seconds), refreshCooldown.error.data, seconds));
  }
  if (!refreshing) refreshing = doRefresh().then((result) => {
    if (result instanceof ApiError && result.status === 429) {
      refreshCooldown = { error: result, until: Date.now() + (result.retryAfterSeconds ?? 10) * 1000 };
    }
    return result;
  }).finally(() => (refreshing = null));
  return refreshing;
}

export async function api<T = any>(
  path: string,
  opts: { method?: string; body?: unknown; headers?: Record<string, string>; retried?: boolean; silent?: boolean; keepalive?: boolean } = {}
): Promise<T> {
  const method = opts.method ?? "GET";
  const unsafe = method !== "GET";
  const headers: Record<string, string> = { ...NGROK_SKIP_BROWSER_WARNING_HEADERS, ...opts.headers };
  const isFormData = typeof FormData !== "undefined" && opts.body instanceof FormData;
  if (opts.body !== undefined && !isFormData) headers["Content-Type"] = "application/json";
  let res: Response;
  let text: string;
  // Bound interactive requests, including the response body. Bulk reports
  // and other long-running operations keep their existing request policy.
  const interactive = /^\/(auth\/(login|me|captcha|register|registration-options|registration-otp)|stre\/(public|register|captcha|otp))\//.test(path);
  try {
    if (unsafe) {
      await ensureCsrf();
      headers["X-CSRFToken"] = getCookie("csrftoken");
    }
    res = await fetch(BASE + path, {
      ...(interactive ? { signal: deadline(unsafe ? 45000 : 15000) } : {}),
      method,
      cache: "no-store",
      credentials: "include",
      keepalive: opts.keepalive,
      headers,
      body: opts.body === undefined ? undefined : isFormData ? opts.body as FormData : JSON.stringify(opts.body),
    });
    text = await res.text();
  } catch (cause) {
    const timeout = cause instanceof Error && ["TimeoutError", "AbortError"].includes(cause.name);
    const message = timeout && unsafe && path.endsWith("/register/")
      ? "We could not confirm submission. Check your email or registration status before submitting again."
      : timeout ? "The server took too long to respond. Please try again."
      : "Could not reach the server. Check your internet connection and try again.";
    const error = cause instanceof ApiError ? cause : new ApiError(0, message);
    if (!opts.silent) {
      if (unsafe) notifyError(error.message);
      else notifyServiceDown();
    }
    throw error;
  }

  // Access token expire hua: ek baar refresh karke dobara try
  // Sign-in style requests carry a one-time captcha: a 401 there means wrong details, and
  // resending would only burn the captcha and hide the real message.
  const oneTime = path.endsWith("/login/") || (opts.body && typeof opts.body === "object" && !(opts.body instanceof FormData)
    && ("captcha_id" in (opts.body as Record<string, unknown>) || "turnstile_token" in (opts.body as Record<string, unknown>)));
  if (res.status === 401 && !opts.retried && !oneTime && !["/auth/login/", "/auth/logout/"].includes(path)) {
    const result = path === "/auth/refresh/" ? false : await refresh();
    if (result === true) return api<T>(path, { ...opts, retried: true });
    if (result instanceof ApiError) {
      if (unsafe && !opts.silent) notifyError(result.message);
      throw result;
    }
    if (path !== "/auth/me/" && typeof window !== "undefined") window.dispatchEvent(new Event("auth:expired"));
  }

  let data: any = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!res.ok) {
    // A read can safely be retried. This absorbs short bursts when several
    // widgets mount together without asking the user to wait 60 seconds.
    // Mutations are never replayed automatically.
    const error = responseError(res, data);
    const retryAfter = error.retryAfterSeconds ?? 0;
    if (!unsafe && !opts.retried && retryAfter <= 2 && [429, 502, 503, 504].includes(res.status)) {
      const delay = retryAfter > 0 ? retryAfter * 1000 : 500 + Math.random() * 250;
      await new Promise((resolve) => setTimeout(resolve, delay));
      return api<T>(path, { ...opts, retried: true });
    }
    if (!opts.silent && !path.startsWith("/auth/refresh/")) {
      // Save / delete / action fail ho to user ko turant toast me batao
      if (unsafe) notifyError(error.message);
      // A read that still failed after the retry above means real demand/outage,
      // not a one-off blip — worth a single, de-duplicated notice even though reads
      // don't normally toast on failure.
      else if (res.status >= 500) notifyServiceDown();
    }
    throw error;
  }
  return data as T;
}
