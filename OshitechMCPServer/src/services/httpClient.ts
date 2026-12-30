import { sessionManager } from "../auth/sessionManager.ts";
import { buildUpstreamAuthHeaders, hasPerRequestAuth } from "../auth/tokenContext.ts";
import { config } from "../config.ts";

export type QueryValue = string | number | boolean | undefined | null;
export type QueryParams = Record<string, QueryValue>;

export class BackendApiError extends Error {
  public readonly status: number;
  public readonly endpoint: string;
  public readonly details: unknown;

  constructor(message: string, status: number, endpoint: string, details: unknown) {
    super(message);
    this.name = "BackendApiError";
    this.status = status;
    this.endpoint = endpoint;
    this.details = details;
  }
}

function formatBackendErrorMessage(serviceName: string, status: number, parsedBody: unknown): string {
  if (parsedBody && typeof parsedBody === "object") {
    const record = parsedBody as Record<string, unknown>;
    if ("detail" in record && record.detail !== undefined) {
      return String(record.detail);
    }
    const parts: string[] = [];
    for (const [field, value] of Object.entries(record)) {
      if (Array.isArray(value)) {
        parts.push(`${field}: ${value.map(String).join(", ")}`);
      } else if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
        parts.push(`${field}: ${String(value)}`);
      }
    }
    if (parts.length > 0) {
      return parts.join(" | ");
    }
  }
  return `${serviceName} API request failed with HTTP ${status}`;
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  query?: QueryParams;
  body?: unknown;
  responseType?: "json" | "text";
  headers?: Record<string, string>;
  timeoutMs?: number;
  _skipAuthRefresh?: boolean;
  _retried?: boolean;
}

const AUTH_NO_REFRESH_PATHS = new Set([
  "/api/v1/auth/csrf/",
  "/api/v1/auth/captcha/",
  "/api/v1/auth/login/",
  "/api/v1/auth/login/verify-otp/",
  "/api/v1/auth/login/resend-otp/",
  "/api/v1/auth/refresh/",
  "/api/v1/auth/logout/",
]);

export class BackendHttpClient {
  public readonly serviceName: "django" | "fastapi";
  public readonly baseUrl: string;
  private refreshHandler: (() => Promise<string | null>) | null = null;

  constructor(serviceName: "django" | "fastapi", baseUrl: string) {
    this.serviceName = serviceName;
    this.baseUrl = baseUrl.replace(/\/+$/, "");
  }

  setRefreshHandler(handler: () => Promise<string | null>): void {
    this.refreshHandler = handler;
  }

  private buildUrl(path: string, query?: QueryParams): string {
    const normalizedPath = path.startsWith("/") ? path : `/${path}`;
    const url = new URL(`${this.baseUrl}${normalizedPath}`);

    if (query) {
      for (const [key, value] of Object.entries(query)) {
        if (value === undefined || value === null || value === "") continue;
        url.searchParams.set(key, String(value));
      }
    }

    return url.toString();
  }

  async request<T = unknown>(path: string, options: RequestOptions = {}): Promise<T> {
    const method = options.method ?? "GET";
    const responseType = options.responseType ?? "json";
    const timeoutMs = options.timeoutMs ?? config.requestTimeoutMs;
    const url = this.buildUrl(path, options.query);

    const headers: Record<string, string> = {
      Accept: responseType === "text" ? "text/csv, text/plain, */*" : "application/json",
      ...buildUpstreamAuthHeaders(),
      ...(options.headers ?? {}),
    };

    let body: string | undefined;
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(options.body);
    }

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const response = await fetch(url, {
        method,
        headers,
        body,
        signal: controller.signal,
      });

      const contentType = response.headers.get("content-type") ?? "";
      const rawText = await response.text();

      let parsedBody: unknown = rawText;
      if (rawText && (responseType === "json" || contentType.includes("application/json"))) {
        try {
          parsedBody = JSON.parse(rawText);
        } catch {
          parsedBody = rawText;
        }
      }

      if (!response.ok) {
        // Automatic single-flight refresh for managed in-memory/env sessions only.
        // Per-request multi-user Bearer/Cookie credentials are NEVER overridden.
        const canAutoRefresh =
          response.status === 401 &&
          !options._retried &&
          !options._skipAuthRefresh &&
          !hasPerRequestAuth() &&
          sessionManager.isEnabled() &&
          !AUTH_NO_REFRESH_PATHS.has(path) &&
          this.refreshHandler !== null &&
          Boolean(sessionManager.getRefreshToken());

        if (canAutoRefresh) {
          clearTimeout(timer);
          const refreshedAccess = await sessionManager.refreshWithLock(async () => {
            try {
              return await this.refreshHandler!();
            } catch {
              sessionManager.clearSession();
              return null;
            }
          });
          if (refreshedAccess) {
            return this.request<T>(path, { ...options, _retried: true });
          }
        }

        const message = formatBackendErrorMessage(this.serviceName, response.status, parsedBody);

        throw new BackendApiError(message, response.status, path, parsedBody);
      }

      if (responseType === "text") {
        return rawText as T;
      }

      return parsedBody as T;
    } catch (error) {
      if (error instanceof BackendApiError) {
        throw error;
      }
      if (error instanceof Error && error.name === "AbortError") {
        throw new BackendApiError(
          `${this.serviceName} API timed out after ${timeoutMs}ms (${this.baseUrl})`,
          504,
          path,
          null,
        );
      }
      const message = error instanceof Error ? error.message : String(error);
      throw new BackendApiError(
        `Could not reach ${this.serviceName} backend at ${this.baseUrl}: ${message}`,
        503,
        path,
        null,
      );
    } finally {
      clearTimeout(timer);
    }
  }

  get<T = unknown>(path: string, query?: QueryParams, options?: Omit<RequestOptions, "method" | "query">): Promise<T> {
    return this.request<T>(path, { ...options, method: "GET", query });
  }

  getText(path: string, query?: QueryParams): Promise<string> {
    return this.request<string>(path, { method: "GET", query, responseType: "text" });
  }

  post<T = unknown>(
    path: string,
    body?: unknown,
    query?: QueryParams,
    options?: Omit<RequestOptions, "method" | "body" | "query">,
  ): Promise<T> {
    return this.request<T>(path, { ...options, method: "POST", body, query });
  }

  patch<T = unknown>(path: string, body?: unknown, query?: QueryParams): Promise<T> {
    return this.request<T>(path, { method: "PATCH", body, query });
  }

  delete<T = unknown>(path: string, query?: QueryParams): Promise<T> {
    return this.request<T>(path, { method: "DELETE", query });
  }

  async requestRaw(path: string, options: RequestOptions = {}): Promise<{
    status: number;
    headers: Headers;
    body: unknown;
  }> {
    const method = options.method ?? "GET";
    const timeoutMs = options.timeoutMs ?? config.requestTimeoutMs;
    const url = this.buildUrl(path, options.query);
    const headers: Record<string, string> = {
      Accept: "application/json",
      ...buildUpstreamAuthHeaders(),
      ...(options.headers ?? {}),
    };
    let body: string | undefined;
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(options.body);
    }

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(url, { method, headers, body, signal: controller.signal });
      const rawText = await response.text();
      let parsedBody: unknown = rawText;
      if (rawText) {
        try {
          parsedBody = JSON.parse(rawText);
        } catch {
          parsedBody = rawText;
        }
      }
      if (!response.ok) {
        const message = formatBackendErrorMessage(this.serviceName, response.status, parsedBody);
        throw new BackendApiError(message, response.status, path, parsedBody);
      }
      return { status: response.status, headers: response.headers, body: parsedBody };
    } finally {
      clearTimeout(timer);
    }
  }

  async probeHealth(): Promise<{ url: string; reachable: boolean; status: number | null; body: unknown }> {
    try {
      const body = await this.get("/api/health/", undefined, { timeoutMs: 4000 });
      return { url: this.baseUrl, reachable: true, status: 200, body };
    } catch (error) {
      if (error instanceof BackendApiError) {
        return {
          url: this.baseUrl,
          reachable: error.status !== 503 && error.status !== 504,
          status: error.status,
          body: error.details ?? error.message,
        };
      }
      return {
        url: this.baseUrl,
        reachable: false,
        status: null,
        body: error instanceof Error ? error.message : String(error),
      };
    }
  }
}
