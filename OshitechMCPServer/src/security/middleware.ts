import { createHash, randomBytes, timingSafeEqual } from "node:crypto";
import type { NextFunction, Request, Response } from "express";

import { config } from "../config.ts";

/**
 * Constant-time string comparison using fixed-length SHA-256 digests so neither
 * length nor prefix matching leaks timing information.
 */
export function safeEqualStrings(expected: string, provided: string | undefined): boolean {
  if (!expected || !provided) return false;
  const trimmed = provided.trim();
  if (!trimmed) return false;
  const expectedHash = createHash("sha256").update(expected, "utf8").digest();
  const providedHash = createHash("sha256").update(trimmed, "utf8").digest();
  return timingSafeEqual(expectedHash, providedHash);
}

export function isValidMcpApiKey(provided: string | undefined): boolean {
  if (!config.mcpApiKey) return true;
  return safeEqualStrings(config.mcpApiKey, provided);
}

/**
 * Tags every request with a short alphanumeric reference ID matching the ERP
 * backend's X-Request-ID convention so incidents can be traced without leaking internals.
 */
export function attachRequestId(req: Request, res: Response, next: NextFunction): void {
  const incoming = req.header("x-request-id")?.trim() ?? "";
  const id =
    incoming.length >= 8 && incoming.length <= 32 && /^[A-Za-z0-9]+$/.test(incoming)
      ? incoming
      : randomBytes(4).toString("hex").toUpperCase();
  (req as Request & { requestId?: string }).requestId = id;
  res.setHeader("X-Request-ID", id);
  next();
}

export function getRequestId(req: Request): string {
  return (req as Request & { requestId?: string }).requestId ?? randomBytes(4).toString("hex").toUpperCase();
}

/**
 * Security headers applied to every response.
 */
export function applySecurityHeaders(req: Request, res: Response, next: NextFunction): void {
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("X-Frame-Options", "DENY");
  res.setHeader("Referrer-Policy", "no-referrer");
  res.setHeader("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
  res.setHeader("Cross-Origin-Opener-Policy", "same-origin");
  if (isHttpsRequest(req)) {
    res.setHeader("Strict-Transport-Security", "max-age=31536000; includeSubDomains; preload");
  }
  next();
}

export function isHttpsRequest(req: Request): boolean {
  return req.secure || req.header("x-forwarded-proto") === "https";
}

export const DASHBOARD_CSP = [
  "default-src 'self'",
  "img-src 'self' data:",
  "style-src 'unsafe-inline'",
  "script-src 'unsafe-inline' https://challenges.cloudflare.com",
  "frame-src https://challenges.cloudflare.com",
  "connect-src 'self' https://challenges.cloudflare.com",
  "frame-ancestors 'none'",
  "base-uri 'none'",
  "form-action 'none'",
].join("; ");

export const OAUTH_AUTHORIZE_CSP = [
  "default-src 'self'",
  "img-src 'self' data:",
  "style-src 'unsafe-inline'",
  "script-src 'unsafe-inline' https://challenges.cloudflare.com",
  "frame-src https://challenges.cloudflare.com",
  "connect-src 'self' https://challenges.cloudflare.com",
  "frame-ancestors 'none'",
  "base-uri 'none'",
  "form-action 'self' https: http://localhost:* http://127.0.0.1:*",
].join("; ");

export function parseCookies(cookieHeader: string | undefined): Record<string, string> {
  const out: Record<string, string> = {};
  if (!cookieHeader) return out;
  for (const part of cookieHeader.split(";")) {
    const idx = part.indexOf("=");
    if (idx <= 0) continue;
    const key = part.slice(0, idx).trim();
    const val = part.slice(idx + 1).trim();
    try {
      out[key] = decodeURIComponent(val);
    } catch {
      out[key] = val;
    }
  }
  return out;
}

export function verifySameOrigin(req: Request): boolean {
  const expectedHost = (req.header("x-forwarded-host") || req.header("host") || "").split(",")[0]?.trim().toLowerCase();
  if (!expectedHost) return false;

  const origin = req.header("origin");
  if (origin) {
    try {
      return new URL(origin).host.toLowerCase() === expectedHost;
    } catch {
      return false;
    }
  }

  const referer = req.header("referer");
  if (referer) {
    try {
      return new URL(referer).host.toLowerCase() === expectedHost;
    } catch {
      return false;
    }
  }

  // Browser fetch calls always include Origin or Referer for same-origin POSTs.
  // Allow only if Sec-Fetch-Site explicitly confirms same-origin.
  const fetchSite = req.header("sec-fetch-site")?.toLowerCase();
  if (fetchSite) return fetchSite === "same-origin";

  return false;
}

interface RateBucket {
  count: number;
  resetAt: number;
}

const LOOPBACK_IPS = new Set(["127.0.0.1", "::1", "::ffff:127.0.0.1"]);

export function resolveClientIp(req: Request): string {
  const remote = req.socket.remoteAddress ?? "unknown";
  if (LOOPBACK_IPS.has(remote)) {
    const cfIp = req.header("cf-connecting-ip")?.trim();
    if (cfIp) return cfIp;
    const forwarded = req.header("x-forwarded-for")?.split(",")[0]?.trim();
    if (forwarded) return forwarded;
  }
  return remote;
}

export function createRateLimiter(options: {
  name: string;
  maxRequests: number;
  windowMs: number;
  keyFn?: (req: Request) => string;
  message?: string;
}) {
  const buckets = new Map<string, RateBucket>();

  const cleanupTimer = setInterval(() => {
    const now = Date.now();
    for (const [key, bucket] of buckets.entries()) {
      if (bucket.resetAt <= now) {
        buckets.delete(key);
      }
    }
  }, Math.max(options.windowMs, 30_000));
  cleanupTimer.unref();

  return (req: Request, res: Response, next: NextFunction): void => {
    const now = Date.now();
    const id = options.keyFn ? options.keyFn(req) : resolveClientIp(req);
    const key = `${options.name}:${id}`;
    const existing = buckets.get(key);

    if (!existing || existing.resetAt <= now) {
      buckets.set(key, { count: 1, resetAt: now + options.windowMs });
      res.setHeader("X-RateLimit-Limit", String(options.maxRequests));
      res.setHeader("X-RateLimit-Remaining", String(Math.max(0, options.maxRequests - 1)));
      next();
      return;
    }

    existing.count += 1;
    const remaining = Math.max(0, options.maxRequests - existing.count);
    res.setHeader("X-RateLimit-Limit", String(options.maxRequests));
    res.setHeader("X-RateLimit-Remaining", String(remaining));

    if (existing.count > options.maxRequests) {
      const retryAfterSec = Math.max(1, Math.ceil((existing.resetAt - now) / 1000));
      res.setHeader("Retry-After", String(retryAfterSec));
      res.status(429).json({
        detail: options.message ?? "Too many requests. Please wait a moment and try again.",
      });
      return;
    }

    next();
  };
}
