import dotenv from "dotenv";

dotenv.config();

function normalizeBaseUrl(raw: string, fallback: string): string {
  const value = (raw || fallback).trim().replace(/\/+$/, "");
  const parsed = new URL(value);
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new Error(`Invalid backend URL protocol: ${value}`);
  }
  return value;
}

function parsePositiveInt(raw: string | undefined, fallback: number): number {
  const parsed = Number.parseInt(raw ?? "", 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback;
}

function parseList(raw: string | undefined): string[] {
  if (!raw) return [];
  return raw
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function parseBoolean(raw: string | undefined, fallback: boolean): boolean {
  if (raw === undefined || raw.trim() === "") return fallback;
  return ["1", "true", "yes", "on"].includes(raw.trim().toLowerCase());
}

export const config = {
  host: (process.env.MCP_HOST ?? "127.0.0.1").trim() || "127.0.0.1",
  port: parsePositiveInt(process.env.MCP_PORT ?? process.env.PORT, 8100),
  mcpApiKey: (process.env.MCP_API_KEY ?? "").trim(),
  corsOrigins: parseList(process.env.MCP_CORS_ORIGINS),
  djangoApiUrl: normalizeBaseUrl(process.env.DJANGO_API_URL ?? "", "http://localhost:8000"),
  fastapiApiUrl: normalizeBaseUrl(process.env.FASTAPI_API_URL ?? "", "http://localhost:8001"),
  requestTimeoutMs: parsePositiveInt(process.env.REQUEST_TIMEOUT_MS, 15000),
  defaultAccessToken: (process.env.OSHITECH_ACCESS_TOKEN ?? "").trim(),
  defaultRefreshToken: (process.env.OSHITECH_REFRESH_TOKEN ?? "").trim(),
  clientHeader: (process.env.OSHITECH_CLIENT_HEADER ?? "mobile").trim(),
  forwardedProto: (process.env.OSHITECH_FORWARDED_PROTO ?? "").trim(),
  // Secure-by-default: disabled so public multi-user deployments cannot leak one user's
  // cached session to another caller holding the same X-MCP-API-Key.
  // Set ALLOW_SHARED_SESSION=true only for solo/local testing or stdio mode.
  allowSharedSession: parseBoolean(process.env.ALLOW_SHARED_SESSION, false),
  rateLimitMax: parsePositiveInt(process.env.MCP_RATE_LIMIT_MAX, 120),
  rateLimitWindowMs: parsePositiveInt(process.env.MCP_RATE_LIMIT_WINDOW_MS, 60_000),
  // Public base URL used in OAuth 2.1 discovery metadata (e.g., https://mcp.oshitech.in)
  publicUrl: (process.env.MCP_PUBLIC_URL ?? "").trim().replace(/\/+$/, ""),
  // Public Cloudflare Turnstile site key (browser widget key — NOT the secret key)
  turnstileSiteKey: (process.env.TURNSTILE_SITE_KEY ?? "").trim(),
} as const;
