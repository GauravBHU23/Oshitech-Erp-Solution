import { createHash, randomBytes, timingSafeEqual } from "node:crypto";
import type { Express, Request, Response } from "express";

import { config } from "../config.ts";
import { isValidMcpApiKey, OAUTH_AUTHORIZE_CSP } from "../security/middleware.ts";
import { djangoService } from "../services/djangoService.ts";

interface OAuthClient {
  clientId: string;
  clientName: string;
  redirectUris: string[];
  clientSecret?: string;
  createdAt: number;
}

interface BoundErpSession {
  email?: string;
  accessToken?: string;
  refreshToken?: string;
  csrfToken?: string;
  refreshCookieName?: string;
}

interface AuthorizationCodeRecord {
  code: string;
  clientId: string;
  redirectUri: string;
  codeChallenge: string;
  scope: string;
  resource?: string;
  expiresAt: number;
  erpSession: BoundErpSession;
}

interface OAuthTokenRecord {
  accessToken: string;
  refreshToken: string;
  clientId: string;
  scope: string;
  expiresAt: number;
  refreshExpiresAt: number;
  erpSession: BoundErpSession;
}

const CODE_TTL_MS = 5 * 60 * 1000;
const ACCESS_TTL_MS = 60 * 60 * 1000; // 1 hour
const REFRESH_TTL_MS = 24 * 60 * 60 * 1000; // 24 hours
const MAX_CLIENTS = 200;
const MAX_CODES = 500;
const MAX_TOKENS = 1000;

const clients = new Map<string, OAuthClient>();
const authCodes = new Map<string, AuthorizationCodeRecord>();
const accessTokens = new Map<string, OAuthTokenRecord>();
const refreshTokens = new Map<string, OAuthTokenRecord>();

const cleanupTimer = setInterval(() => {
  const now = Date.now();
  for (const [k, v] of authCodes.entries()) {
    if (v.expiresAt <= now) authCodes.delete(k);
  }
  for (const [k, v] of accessTokens.entries()) {
    if (v.expiresAt <= now && v.refreshExpiresAt <= now) accessTokens.delete(k);
  }
  for (const [k, v] of refreshTokens.entries()) {
    if (v.refreshExpiresAt <= now) refreshTokens.delete(k);
  }
}, 60_000);
cleanupTimer.unref();

function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function getIssuer(req: Request): string {
  if (config.publicUrl) return config.publicUrl;
  const proto = req.header("x-forwarded-proto") || req.protocol || "http";
  const host = req.header("x-forwarded-host") || req.header("host") || `127.0.0.1:${config.port}`;
  return `${proto}://${host}`.replace(/\/+$/, "");
}

function isAllowedRedirectUri(raw: string): boolean {
  try {
    const parsed = new URL(raw);
    if (parsed.protocol === "https:") return true;
    if (
      parsed.protocol === "http:" &&
      (parsed.hostname === "localhost" || parsed.hostname === "127.0.0.1")
    ) {
      return true;
    }
    return false;
  } catch {
    return false;
  }
}

function verifyPkceS256(codeVerifier: string, expectedChallenge: string): boolean {
  if (!codeVerifier || codeVerifier.length < 43 || codeVerifier.length > 128) return false;
  const digest = createHash("sha256").update(codeVerifier, "ascii").digest("base64url");
  const a = Buffer.from(digest, "utf8");
  const b = Buffer.from(expectedChallenge, "utf8");
  return a.length === b.length && timingSafeEqual(a, b);
}

function extractTokensFromAuth(body: unknown): { access?: string; refresh?: string; email?: string } {
  if (!body || typeof body !== "object") return {};
  const rec = body as Record<string, unknown>;
  const tokens = rec.tokens && typeof rec.tokens === "object" ? (rec.tokens as Record<string, unknown>) : {};
  const user = rec.user && typeof rec.user === "object" ? (rec.user as Record<string, unknown>) : {};
  return {
    access: typeof tokens.access === "string" ? tokens.access : undefined,
    refresh: typeof tokens.refresh === "string" ? tokens.refresh : undefined,
    email: typeof user.email === "string" ? user.email : undefined,
  };
}

function extractCookieValue(headers: Headers, pattern: RegExp): { name: string; value: string } | undefined {
  const getSetCookie = (headers as Headers & { getSetCookie?: () => string[] }).getSetCookie;
  const list = typeof getSetCookie === "function" ? getSetCookie.call(headers) : [];
  const all = list.length > 0 ? list : headers.get("set-cookie") ? [headers.get("set-cookie")!] : [];
  for (const cookie of all) {
    const match = cookie.match(pattern);
    if (match?.[1] && match?.[2]) {
      return { name: match[1], value: match[2] };
    }
  }
  return undefined;
}

export function buildWwwAuthenticateHeader(req: Request): string {
  const issuer = getIssuer(req);
  return `Bearer realm="oshitech-mcp", resource_metadata="${issuer}/.well-known/oauth-protected-resource"`;
}

export function resolveOAuthAccessToken(authHeader: string | undefined): OAuthTokenRecord | null {
  if (!authHeader) return null;
  const match = authHeader.match(/^Bearer\s+(osh_at_[A-Za-z0-9_-]+)$/i);
  if (!match?.[1]) return null;
  const record = accessTokens.get(match[1]);
  if (!record) return null;
  if (record.expiresAt <= Date.now()) {
    accessTokens.delete(match[1]);
    return null;
  }
  return record;
}

function issueTokenPair(clientId: string, scope: string, erpSession: BoundErpSession): OAuthTokenRecord {
  if (accessTokens.size >= MAX_TOKENS) {
    const oldest = accessTokens.keys().next().value;
    if (oldest) accessTokens.delete(oldest);
  }
  const now = Date.now();
  const record: OAuthTokenRecord = {
    accessToken: "osh_at_" + randomBytes(24).toString("base64url"),
    refreshToken: "osh_rt_" + randomBytes(24).toString("base64url"),
    clientId,
    scope,
    expiresAt: now + ACCESS_TTL_MS,
    refreshExpiresAt: now + REFRESH_TTL_MS,
    erpSession: { ...erpSession },
  };
  accessTokens.set(record.accessToken, record);
  refreshTokens.set(record.refreshToken, record);
  return record;
}

function renderAuthorizePage(params: {
  clientName: string;
  clientId: string;
  redirectUri: string;
  state: string;
  codeChallenge: string;
  codeChallengeMethod: string;
  scope: string;
  resource: string;
  captchaId: string;
  captchaSvg: string;
  error?: string;
}): string {
  const captchaDataUrl = params.captchaSvg
    ? `data:image/svg+xml;charset=utf-8,${encodeURIComponent(params.captchaSvg)}`
    : "";
  const errBlock = params.error
    ? `<div class="err">${escapeHtml(params.error)}</div>`
    : "";

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Authorize · Oshitech MCP Server</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: "Inter", "Segoe UI", system-ui, sans-serif;
      background: #f1f5f9;
      color: #0f172a;
      min-height: 100vh;
      display: grid;
      place-items: center;
      padding: 18px;
      background-image:
        radial-gradient(circle at 18% 15%, rgba(16, 185, 129, 0.14), transparent 40%),
        radial-gradient(circle at 82% 85%, rgba(6, 182, 212, 0.12), transparent 40%);
    }
    .card {
      width: 100%;
      max-width: 440px;
      background: #ffffff;
      border: 1px solid rgba(15, 23, 42, 0.14);
      border-radius: 18px;
      padding: 24px;
      box-shadow: 0 18px 46px rgba(15, 23, 42, 0.1);
    }
    .logo {
      width: 44px; height: 44px; border-radius: 12px;
      background: linear-gradient(135deg, #059669, #0284c7);
      display: grid; place-items: center; font-weight: 800; color: #fff;
      margin-bottom: 12px;
    }
    h1 { font-size: 19px; font-weight: 700; margin-bottom: 4px; color: #0f172a; }
    .sub { font-size: 13px; color: #334155; margin-bottom: 16px; }
    .client-pill {
      display: inline-block; padding: 4px 10px; border-radius: 999px;
      background: rgba(5, 150, 105, 0.1); border: 1px solid rgba(5, 150, 105, 0.35);
      color: #065f46; font-size: 12px; font-weight: 600; margin-bottom: 14px;
    }
    .tabs { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 14px; }
    .tab {
      padding: 8px; border-radius: 10px; border: 1px solid rgba(15,23,42,.15);
      background: #f1f5f9; color: #334155; font-size: 12.5px; font-weight: 600;
      cursor: pointer; text-align: center;
    }
    .tab.active { background: #059669; border-color: #059669; color: #fff; }
    .field { margin-bottom: 12px; }
    label { display: block; font-size: 12px; font-weight: 600; color: #334155; margin-bottom: 5px; }
    input {
      width: 100%; padding: 10px 12px; border-radius: 10px;
      border: 1px solid rgba(15,23,42,.2); background: #ffffff;
      color: #0f172a; font-size: 13.5px; outline: none;
    }
    input::placeholder { color: #64748b; }
    input:focus { border-color: #059669; box-shadow: 0 0 0 3px rgba(5, 150, 105, 0.16); }
    .captcha {
      background: #fff; border: 1px solid rgba(15,23,42,.14); border-radius: 10px; padding: 6px; margin-bottom: 8px;
      display: flex; align-items: center; justify-content: center;
    }
    .captcha img { height: 54px; max-width: 220px; }
    .err {
      background: rgba(220, 38, 38, 0.1); border: 1px solid rgba(220, 38, 38, 0.4);
      color: #991b1b; padding: 9px 12px; border-radius: 10px; font-size: 12.5px; margin-bottom: 12px;
    }
    .btn {
      width: 100%; padding: 11px; border: none; border-radius: 10px;
      background: linear-gradient(135deg, #10b981, #059669);
      color: #fff; font-size: 14px; font-weight: 700; cursor: pointer; margin-top: 6px;
    }
    .btn:hover { filter: brightness(1.08); }
    .note { font-size: 11.5px; color: #64748b; text-align: center; margin-top: 12px; }
    .hidden { display: none; }
  </style>
</head>
<body>
  <div class="card">
    <div class="logo">OM</div>
    <h1>Authorize Oshitech MCP</h1>
    <p class="sub">Approve secure access to your Oshitech workspace.</p>
    <div class="client-pill">App: ${escapeHtml(params.clientName)}</div>
    ${errBlock}
    <div class="tabs">
      <button type="button" id="tab-erp" class="tab active">ERP Account Login</button>
      <button type="button" id="tab-key" class="tab">MCP API Key</button>
    </div>
    <form method="POST" action="/oauth/authorize">
      <input type="hidden" name="client_id" value="${escapeHtml(params.clientId)}" />
      <input type="hidden" name="redirect_uri" value="${escapeHtml(params.redirectUri)}" />
      <input type="hidden" name="state" value="${escapeHtml(params.state)}" />
      <input type="hidden" name="code_challenge" value="${escapeHtml(params.codeChallenge)}" />
      <input type="hidden" name="code_challenge_method" value="${escapeHtml(params.codeChallengeMethod)}" />
      <input type="hidden" name="scope" value="${escapeHtml(params.scope)}" />
      <input type="hidden" name="resource" value="${escapeHtml(params.resource)}" />
      <input type="hidden" name="captcha_id" value="${escapeHtml(params.captchaId)}" />
      <input type="hidden" id="auth-mode" name="mode" value="erp" />

      <div id="panel-erp">
        <div class="field">
          <label for="email">Oshitech ERP Email</label>
          <input id="email" name="email" type="email" autocomplete="username" placeholder="admin@oshitech.in" />
        </div>
        <div class="field">
          <label for="password">Password</label>
          <input id="password" name="password" type="password" autocomplete="current-password" placeholder="••••••••" />
        </div>
        <div class="field">
          <label for="captcha">Security Captcha</label>
          ${captchaDataUrl ? `<div class="captcha"><img src="${captchaDataUrl}" alt="Captcha" /></div>` : ""}
          <input id="captcha" name="captcha" type="text" placeholder="Enter captcha characters" />
        </div>
        ${
          config.turnstileSiteKey
            ? `<div class="field"><div class="cf-turnstile" data-sitekey="${escapeHtml(config.turnstileSiteKey)}" data-theme="light"></div></div><script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>`
            : `<div class="err">TURNSTILE_SITE_KEY is not set in OshitechMCPServer/.env (required by Django login). Use the MCP API Key tab or configure TURNSTILE_SITE_KEY.</div>`
        }
      </div>

      <div id="panel-key" class="hidden">
        <div class="field">
          <label for="api_key">Oshitech MCP_API_KEY</label>
          <input id="api_key" name="api_key" type="password" autocomplete="off" placeholder="Paste MCP_API_KEY from server .env" />
        </div>
      </div>

      <button class="btn" type="submit">Approve &amp; Connect</button>
    </form>
    <p class="note">Protected · Secure Sign-In</p>
  </div>
  <script>
    const tabErp = document.getElementById("tab-erp");
    const tabKey = document.getElementById("tab-key");
    const panelErp = document.getElementById("panel-erp");
    const panelKey = document.getElementById("panel-key");
    const mode = document.getElementById("auth-mode");
    tabErp.addEventListener("click", () => {
      tabErp.classList.add("active"); tabKey.classList.remove("active");
      panelErp.classList.remove("hidden"); panelKey.classList.add("hidden");
      mode.value = "erp";
    });
    tabKey.addEventListener("click", () => {
      tabKey.classList.add("active"); tabErp.classList.remove("active");
      panelKey.classList.remove("hidden"); panelErp.classList.add("hidden");
      mode.value = "apikey";
    });
  </script>
</body>
</html>`;
}

export function registerOAuthRoutes(app: Express, rateLimiter: (req: Request, res: Response, next: () => void) => void): void {
  // RFC 9728 — OAuth 2.0 Protected Resource Metadata (checked first by Gemini / ChatGPT / Claude Web)
  const protectedResourceMeta = (req: Request, res: Response) => {
    const issuer = getIssuer(req);
    res.status(200).json({
      resource: `${issuer}/mcp`,
      authorization_servers: [issuer],
      bearer_methods_supported: ["header"],
      scopes_supported: ["oshitech:read", "oshitech:write"],
    });
  };
  app.get("/.well-known/oauth-protected-resource", protectedResourceMeta);
  app.get("/.well-known/oauth-protected-resource/mcp", protectedResourceMeta);

  // RFC 8414 — OAuth 2.0 Authorization Server Metadata
  const authServerMeta = (req: Request, res: Response) => {
    const issuer = getIssuer(req);
    res.status(200).json({
      issuer,
      authorization_endpoint: `${issuer}/oauth/authorize`,
      token_endpoint: `${issuer}/oauth/token`,
      registration_endpoint: `${issuer}/oauth/register`,
      response_types_supported: ["code"],
      grant_types_supported: ["authorization_code", "refresh_token"],
      code_challenge_methods_supported: ["S256"],
      token_endpoint_auth_methods_supported: ["none", "client_secret_post"],
      scopes_supported: ["oshitech:read", "oshitech:write"],
    });
  };
  app.get("/.well-known/oauth-authorization-server", authServerMeta);
  app.get("/.well-known/openid-configuration", authServerMeta);

  // RFC 7591 — Dynamic Client Registration (used automatically by Gemini / ChatGPT / Claude)
  app.post("/oauth/register", rateLimiter, (req: Request, res: Response) => {
    const body = (req.body ?? {}) as Record<string, unknown>;
    const rawRedirects = Array.isArray(body.redirect_uris) ? body.redirect_uris : [];
    const redirectUris = rawRedirects
      .filter((u): u is string => typeof u === "string")
      .filter(isAllowedRedirectUri);

    if (redirectUris.length === 0) {
      res.status(400).json({
        error: "invalid_redirect_uri",
        error_description: "At least one valid https (or localhost http) redirect_uri is required.",
      });
      return;
    }

    if (clients.size >= MAX_CLIENTS) {
      const oldest = clients.keys().next().value;
      if (oldest) clients.delete(oldest);
    }

    const clientId = "osh_cli_" + randomBytes(16).toString("base64url");
    const authMethod =
      body.token_endpoint_auth_method === "client_secret_post" ? "client_secret_post" : "none";
    const clientSecret =
      authMethod === "client_secret_post" ? randomBytes(24).toString("base64url") : undefined;
    const clientName =
      typeof body.client_name === "string" && body.client_name.trim()
        ? body.client_name.trim().slice(0, 80)
        : "MCP AI Client";

    const record: OAuthClient = {
      clientId,
      clientName,
      redirectUris,
      clientSecret,
      createdAt: Date.now(),
    };
    clients.set(clientId, record);

    res.status(201).json({
      client_id: record.clientId,
      ...(record.clientSecret ? { client_secret: record.clientSecret } : {}),
      client_name: record.clientName,
      redirect_uris: record.redirectUris,
      token_endpoint_auth_method: authMethod,
      grant_types: ["authorization_code", "refresh_token"],
      response_types: ["code"],
      client_id_issued_at: Math.floor(record.createdAt / 1000),
    });
  });

  // Authorization Screen (GET)
  app.get("/oauth/authorize", rateLimiter, async (req: Request, res: Response) => {
    const clientId = String(req.query.client_id ?? "").trim();
    const redirectUri = String(req.query.redirect_uri ?? "").trim();
    const responseType = String(req.query.response_type ?? "code").trim();
    const codeChallenge = String(req.query.code_challenge ?? "").trim();
    const codeChallengeMethod = String(req.query.code_challenge_method ?? "S256").trim();
    const state = String(req.query.state ?? "");
    const scope = String(req.query.scope ?? "oshitech:read oshitech:write");
    const resource = String(req.query.resource ?? "");

    if (responseType !== "code") {
      res.status(400).send("Unsupported response_type. Use 'code'.");
      return;
    }
    if (!isAllowedRedirectUri(redirectUri)) {
      res.status(400).send("Invalid redirect_uri.");
      return;
    }
    if (codeChallengeMethod !== "S256" || !codeChallenge) {
      res.status(400).send("PKCE S256 code_challenge is required.");
      return;
    }

    const registered = clients.get(clientId);
    if (registered && !registered.redirectUris.includes(redirectUri)) {
      res.status(400).send("redirect_uri does not match registered client.");
      return;
    }

    let captchaId = "";
    let captchaSvg = "";
    try {
      const cap = (await djangoService.getLoginCaptcha()) as { id?: string; svg?: string };
      captchaId = cap.id ?? "";
      captchaSvg = cap.svg ?? "";
    } catch {
      // Allow MCP API Key tab to still work even if backend captcha is temporarily unreachable.
    }

    res.setHeader("Content-Type", "text/html; charset=utf-8");
    res.setHeader("Cache-Control", "no-store");
    res.setHeader("Content-Security-Policy", OAUTH_AUTHORIZE_CSP);
    res.status(200).send(
      renderAuthorizePage({
        clientName: registered?.clientName ?? clientId ?? "AI Client",
        clientId,
        redirectUri,
        state,
        codeChallenge,
        codeChallengeMethod,
        scope,
        resource,
        captchaId,
        captchaSvg,
      }),
    );
  });

  // Authorization Submit (POST) — supports ERP login OR timing-safe MCP_API_KEY
  app.post("/oauth/authorize", rateLimiter, async (req: Request, res: Response) => {
    const body = (req.body ?? {}) as Record<string, unknown>;
    const clientId = String(body.client_id ?? "").trim();
    const redirectUri = String(body.redirect_uri ?? "").trim();
    const state = String(body.state ?? "");
    const codeChallenge = String(body.code_challenge ?? "").trim();
    const codeChallengeMethod = String(body.code_challenge_method ?? "S256").trim();
    const scope = String(body.scope ?? "oshitech:read oshitech:write");
    const resource = String(body.resource ?? "");
    const mode = String(body.mode ?? "erp").trim();

    if (!isAllowedRedirectUri(redirectUri) || codeChallengeMethod !== "S256" || !codeChallenge) {
      res.status(400).send("Invalid OAuth authorization parameters.");
      return;
    }
    const registered = clients.get(clientId);
    if (registered && !registered.redirectUris.includes(redirectUri)) {
      res.status(400).send("redirect_uri mismatch.");
      return;
    }

    const rerenderError = async (error: string) => {
      let captchaId = "";
      let captchaSvg = "";
      try {
        const cap = (await djangoService.getLoginCaptcha()) as { id?: string; svg?: string };
        captchaId = cap.id ?? "";
        captchaSvg = cap.svg ?? "";
      } catch {
        // ignore
      }
      res.setHeader("Content-Type", "text/html; charset=utf-8");
      res.setHeader("Cache-Control", "no-store");
      res.setHeader("Content-Security-Policy", OAUTH_AUTHORIZE_CSP);
      res.status(401).send(
        renderAuthorizePage({
          clientName: registered?.clientName ?? clientId ?? "AI Client",
          clientId,
          redirectUri,
          state,
          codeChallenge,
          codeChallengeMethod,
          scope,
          resource,
          captchaId,
          captchaSvg,
          error,
        }),
      );
    };

    let erpSession: BoundErpSession = {};
    if (mode === "apikey") {
      const apiKey = String(body.api_key ?? "").trim();
      if (!config.mcpApiKey || !isValidMcpApiKey(apiKey)) {
        await rerenderError("Invalid MCP API Key.");
        return;
      }
    } else {
      const email = String(body.email ?? "").trim();
      const password = String(body.password ?? "");
      const captchaId = String(body.captcha_id ?? "").trim();
      const captcha = String(body.captcha ?? "").trim();
      const turnstileToken = String(body["cf-turnstile-response"] ?? body.turnstile_token ?? "").trim();
      if (!email || !password || !captchaId || !captcha) {
        await rerenderError("Please enter email, password, and captcha.");
        return;
      }
      if (!turnstileToken) {
        await rerenderError("Please complete the 'I'm not a robot' Cloudflare Turnstile check.");
        return;
      }
      try {
        const csrfRes = await djangoService.getLoginCsrf();
        const extraHeaders: Record<string, string> = { "X-Client": "mobile" };
        if (csrfRes.csrf_token) {
          extraHeaders["X-CSRFToken"] = csrfRes.csrf_token;
          extraHeaders["Cookie"] = `csrftoken=${csrfRes.csrf_token}`;
        }
        const loginRes = await djangoService.client.requestRaw("/api/v1/auth/login/", {
          method: "POST",
          body: { email, password, captcha_id: captchaId, captcha, turnstile_token: turnstileToken },
          headers: extraHeaders,
          _skipAuthRefresh: true,
        });
        const tokens = extractTokensFromAuth(loginRes.body);
        const refreshCookie = extractCookieValue(
          loginRes.headers,
          /((?:__Secure-)?(?:oshitech_)?refresh(?:_token)?)=([^;]+)/i,
        );
        if (!tokens.access) {
          await rerenderError("Login succeeded but no JWT token returned (check MFA/OTP).");
          return;
        }
        erpSession = {
          email: tokens.email ?? email,
          accessToken: tokens.access,
          refreshToken: tokens.refresh ?? refreshCookie?.value,
          csrfToken: csrfRes.csrf_token ?? undefined,
          refreshCookieName: refreshCookie?.name,
        };
      } catch (err) {
        await rerenderError(err instanceof Error ? err.message : "Invalid ERP login credentials.");
        return;
      }
    }

    if (authCodes.size >= MAX_CODES) {
      const oldest = authCodes.keys().next().value;
      if (oldest) authCodes.delete(oldest);
    }

    const code = "osh_code_" + randomBytes(24).toString("base64url");
    authCodes.set(code, {
      code,
      clientId,
      redirectUri,
      codeChallenge,
      scope,
      resource: resource || undefined,
      expiresAt: Date.now() + CODE_TTL_MS,
      erpSession,
    });

    const target = new URL(redirectUri);
    target.searchParams.set("code", code);
    if (state) target.searchParams.set("state", state);
    res.redirect(302, target.toString());
  });

  // Token Endpoint (POST) — supports authorization_code (PKCE S256) and refresh_token
  app.post("/oauth/token", rateLimiter, (req: Request, res: Response) => {
    const body = (req.body ?? {}) as Record<string, unknown>;
    const grantType = String(body.grant_type ?? "").trim();

    if (grantType === "authorization_code") {
      const code = String(body.code ?? "").trim();
      const redirectUri = String(body.redirect_uri ?? "").trim();
      const clientId = String(body.client_id ?? "").trim();
      const codeVerifier = String(body.code_verifier ?? "").trim();

      const record = authCodes.get(code);
      authCodes.delete(code); // single-use code

      if (!record || record.expiresAt <= Date.now()) {
        res.status(400).json({ error: "invalid_grant", error_description: "Authorization code is invalid or expired." });
        return;
      }
      if (record.clientId && clientId && record.clientId !== clientId) {
        res.status(400).json({ error: "invalid_grant", error_description: "client_id mismatch." });
        return;
      }
      if (redirectUri && record.redirectUri !== redirectUri) {
        res.status(400).json({ error: "invalid_grant", error_description: "redirect_uri mismatch." });
        return;
      }
      if (!verifyPkceS256(codeVerifier, record.codeChallenge)) {
        res.status(400).json({ error: "invalid_grant", error_description: "PKCE code_verifier verification failed." });
        return;
      }

      const issued = issueTokenPair(record.clientId, record.scope, record.erpSession);
      res.status(200).json({
        access_token: issued.accessToken,
        token_type: "Bearer",
        expires_in: Math.floor(ACCESS_TTL_MS / 1000),
        refresh_token: issued.refreshToken,
        scope: issued.scope,
      });
      return;
    }

    if (grantType === "refresh_token") {
      const rt = String(body.refresh_token ?? "").trim();
      const existing = refreshTokens.get(rt);
      if (!existing || existing.refreshExpiresAt <= Date.now()) {
        refreshTokens.delete(rt);
        res.status(400).json({ error: "invalid_grant", error_description: "Refresh token is invalid or expired." });
        return;
      }
      refreshTokens.delete(rt);
      accessTokens.delete(existing.accessToken);
      const issued = issueTokenPair(existing.clientId, existing.scope, existing.erpSession);
      res.status(200).json({
        access_token: issued.accessToken,
        token_type: "Bearer",
        expires_in: Math.floor(ACCESS_TTL_MS / 1000),
        refresh_token: issued.refreshToken,
        scope: issued.scope,
      });
      return;
    }

    res.status(400).json({ error: "unsupported_grant_type" });
  });
}
