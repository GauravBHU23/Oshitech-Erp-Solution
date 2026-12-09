import { API_BASE_URL } from "./config";
import { captureSetCookie, fetchAndStoreCsrfCookie, getCookieHeader, getCsrfToken } from "./cookieJar";
import { clearTokens, getAccessToken, getRefreshToken, saveTokens } from "../auth/tokenStorage";

const CSRF_HEADER_NAME = "X-CSRFToken";
const REQUEST_TIMEOUT_MS = 15000;

export class ApiError extends Error {
  status: number;
  body: unknown;

  constructor(status: number, body: unknown) {
    super(typeof body === "string" ? body : JSON.stringify(body));
    this.status = status;
    this.body = body;
  }
}

export interface LoginParams {
  email: string;
  password: string;
  captchaId: string;
  captcha: string;
  turnstileToken: string;
  authenticatorCode?: string;
  portalRole?: string;
}

async function parseBody(res: Response): Promise<unknown> {
  const text = await res.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

/** Ensures a fresh CSRF cookie is in the jar before a CSRF-enforced call. */
async function ensureCsrfCookie(): Promise<void> {
  if (getCsrfToken(API_BASE_URL)) return;
  await fetchAndStoreCsrfCookie(`${API_BASE_URL}/api/v1/auth/csrf/`);
}

/** POST to one of the 4 CSRF-enforced auth routes (csrf/login/refresh/logout). */
async function csrfProtectedPost(path: string, body: unknown): Promise<Response> {
  await ensureCsrfCookie();
  const res = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Client": "mobile",
      [CSRF_HEADER_NAME]: getCsrfToken(API_BASE_URL) ?? "",
      Cookie: getCookieHeader(API_BASE_URL),
    },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  captureSetCookie(API_BASE_URL, res.headers.get("set-cookie"));
  return res;
}

export interface LoginResult {
  user: Record<string, unknown>;
  session: Record<string, unknown>;
}

export async function login(params: LoginParams): Promise<LoginResult> {
  const res = await csrfProtectedPost("/api/v1/auth/login/", {
    email: params.email,
    password: params.password,
    portal_role: params.portalRole ?? null,
    captcha_id: params.captchaId,
    captcha: params.captcha,
    turnstile_token: params.turnstileToken,
    authenticator_code: params.authenticatorCode ?? "",
  });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);

  const payload = data as { user: Record<string, unknown>; session: Record<string, unknown>; tokens?: { access: string; refresh: string } };
  if (payload.tokens) {
    await saveTokens(payload.tokens.access, payload.tokens.refresh);
  }
  return { user: payload.user, session: payload.session };
}

export async function fetchCaptcha(): Promise<{ id: string; svg: string }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/auth/captcha/`, {
    headers: { "X-Client": "mobile" },
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  const data = (await parseBody(res)) as { id: string; svg: string };
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

/** Returns the new access token, or null if there was no valid refresh token. */
export async function refreshSession(): Promise<string | null> {
  const refreshToken = await getRefreshToken();
  if (!refreshToken) return null;

  const res = await csrfProtectedPost("/api/v1/auth/refresh/", { refresh: refreshToken });
  if (!res.ok) {
    await clearTokens();
    return null;
  }
  const data = (await parseBody(res)) as { tokens?: { access: string; refresh: string } };
  if (!data.tokens) {
    await clearTokens();
    return null;
  }
  await saveTokens(data.tokens.access, data.tokens.refresh);
  return data.tokens.access;
}

/** Always clears local tokens, even if the network call fails (offline, timeout,
 * backend down) — a failed logout request must not leave the UI stuck showing
 * a signed-in state with no way back to the login screen. */
export async function logout(): Promise<void> {
  try {
    await csrfProtectedPost("/api/v1/auth/logout/", {});
  } catch {
    // best-effort: the server-side session may still be revoked server-side via
    // its own expiry; the important part locally is that the tokens are gone.
  } finally {
    await clearTokens();
  }
}

/** Generic authenticated request: attaches Authorization: Bearer, retries once via refresh on 401. */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const makeRequest = async (): Promise<Response> => {
    const accessToken = await getAccessToken();
    const headers = new Headers(init.headers);
    headers.set("X-Client", "mobile");
    if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
    return fetch(`${API_BASE_URL}${path}`, { ...init, headers, signal: init.signal ?? AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
  };

  let res = await makeRequest();
  if (res.status === 401) {
    const newAccess = await refreshSession();
    if (newAccess) {
      res = await makeRequest();
    }
  }
  return res;
}

/** Used on app launch to turn a stored access token into a verified session —
 * returns null (and leaves token cleanup to the caller) if there is no valid
 * session, rather than trusting the mere presence of a stored token. */
export async function fetchCurrentUser(): Promise<Record<string, unknown> | null> {
  const res = await apiFetch("/api/v1/auth/me/");
  if (!res.ok) return null;
  return (await parseBody(res)) as Record<string, unknown>;
}
