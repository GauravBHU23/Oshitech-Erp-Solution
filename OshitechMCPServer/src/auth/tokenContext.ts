import { AsyncLocalStorage } from "node:async_hooks";
import type { IncomingHttpHeaders } from "node:http";

import { config } from "../config.ts";
import { sessionManager } from "./sessionManager.ts";

export interface AuthContext {
  authorization?: string;
  cookie?: string;
  csrfToken?: string;
}

const storage = new AsyncLocalStorage<AuthContext>();

function singleHeader(value: string | string[] | undefined): string | undefined {
  if (typeof value === "string") {
    const trimmed = value.trim();
    return trimmed || undefined;
  }
  if (Array.isArray(value) && value.length > 0) {
    const trimmed = value[0]?.trim();
    return trimmed || undefined;
  }
  return undefined;
}

export function extractAuthContext(headers: IncomingHttpHeaders): AuthContext {
  const rawErpToken = singleHeader(headers["x-erp-token"]);
  const rawAuth = singleHeader(headers["authorization"]);
  const authorization = rawAuth ?? (rawErpToken ? `Bearer ${rawErpToken}` : undefined);

  return {
    authorization,
    cookie: singleHeader(headers["cookie"]),
    csrfToken: singleHeader(headers["x-csrftoken"]),
  };
}

export function runWithAuthContext<T>(ctx: AuthContext, fn: () => T): T {
  return storage.run(ctx, fn);
}

/**
 * Returns true when the incoming MCP HTTP request explicitly brought its own
 * ERP credentials (Bearer token, X-ERP-Token, or Cookie). In that case we never
 * fall back to or mutate the shared in-memory SessionManager.
 */
export function hasPerRequestAuth(): boolean {
  const ctx = storage.getStore();
  return Boolean(ctx?.authorization || ctx?.cookie);
}

export function buildUpstreamAuthHeaders(): Record<string, string> {
  const ctx = storage.getStore();
  const headers: Record<string, string> = {};

  if (ctx?.authorization || ctx?.cookie) {
    if (ctx.authorization) {
      headers["Authorization"] = ctx.authorization;
    }
    if (ctx.cookie) {
      headers["Cookie"] = ctx.cookie;
    }
    if (ctx.csrfToken) {
      headers["X-CSRFToken"] = ctx.csrfToken;
    }
  } else {
    const managedAccess = sessionManager.getAccessToken();
    if (managedAccess) {
      headers["Authorization"] = `Bearer ${managedAccess}`;
    }
  }

  if (config.clientHeader) {
    headers["X-Client"] = config.clientHeader;
  }
  if (config.forwardedProto) {
    headers["X-Forwarded-Proto"] = config.forwardedProto;
  }

  return headers;
}
