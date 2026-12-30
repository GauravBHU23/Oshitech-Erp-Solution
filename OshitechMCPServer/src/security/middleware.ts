import { timingSafeEqual, createHash } from "node:crypto";
import type { NextFunction, Request, Response } from "express";

import { config } from "../config.ts";

/**
 * Constant-time API key comparison using fixed-length SHA-256 digests so neither
 * length nor prefix matching leaks timing information.
 */
export function isValidMcpApiKey(provided: string | undefined): boolean {
  if (!config.mcpApiKey) return true;
  if (!provided) return false;
  const trimmed = provided.trim();
  if (!trimmed) return false;

  const expectedHash = createHash("sha256").update(config.mcpApiKey, "utf8").digest();
  const providedHash = createHash("sha256").update(trimmed, "utf8").digest();
  return timingSafeEqual(expectedHash, providedHash);
}

/**
 * Security headers applied to every response.
 */
export function applySecurityHeaders(req: Request, res: Response, next: NextFunction): void {
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("X-Frame-Options", "DENY");
  res.setHeader("Referrer-Policy", "no-referrer");
  res.setHeader("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
  if (req.header("x-forwarded-proto") === "https" || req.secure) {
    res.setHeader("Strict-Transport-Security", "max-age=31536000; includeSubDomains");
  }
  next();
}

export const DASHBOARD_CSP = [
  "default-src 'self'",
  "img-src 'self' data:",
  "style-src 'unsafe-inline'",
  "script-src 'unsafe-inline'",
  "connect-src 'self'",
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
  // Required so the browser can POST /oauth/authorize and follow the 302 OAuth callback redirect
  "form-action 'self' https: http://localhost:* http://127.0.0.1:*",
].join("; ");

interface RateBucket {
  count: number;
  resetAt: number;
}

const LOOPBACK_IPS = new Set(["127.0.0.1", "::1", "::ffff:127.0.0.1"]);

function resolveClientIp(req: Request): string {
  const remote = req.socket.remoteAddress ?? "unknown";
  // Only trust proxy headers when the direct peer is loopback (Cloudflare Tunnel / local proxy).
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
    const ip = resolveClientIp(req);
    const key = `${options.name}:${ip}`;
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
        error: `Too many requests. Please retry after ${retryAfterSec}s.`,
      });
      return;
    }

    next();
  };
}
