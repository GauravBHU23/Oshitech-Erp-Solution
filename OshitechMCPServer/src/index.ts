import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import express, { type NextFunction, type Request, type Response } from "express";

import {
  buildWwwAuthenticateHeader,
  registerOAuthRoutes,
  resolveOAuthAccessToken,
} from "./auth/oauthServer.ts";
import { sessionManager } from "./auth/sessionManager.ts";
import { extractAuthContext, runWithAuthContext } from "./auth/tokenContext.ts";
import { config } from "./config.ts";
import {
  applySecurityHeaders,
  attachRequestId,
  createRateLimiter,
  DASHBOARD_CSP,
  isValidMcpApiKey,
} from "./security/middleware.ts";
import { createOshitechMcpServer, SERVICE_ROUTING_MAP } from "./server.ts";
import { djangoService } from "./services/djangoService.ts";
import { fastApiService } from "./services/fastapiService.ts";
import { renderDashboardHtml } from "./ui/dashboard.ts";
import { registerWebApiRoutes } from "./ui/webApiRoutes.ts";

interface AuthedRequest extends Request {
  oauthErpAccessToken?: string;
  oauthAuthenticated?: boolean;
}

function requireMcpAuth(req: AuthedRequest, res: Response, next: NextFunction): void {
  // 1. Existing X-MCP-API-Key flow (Cursor, Dashboard, PowerShell, scripts)
  if (config.mcpApiKey && isValidMcpApiKey(req.header("x-mcp-api-key"))) {
    next();
    return;
  }

  // 2. OAuth 2.1 Bearer token flow (Gemini, ChatGPT, Claude Web)
  const oauthRecord = resolveOAuthAccessToken(req.header("authorization"));
  if (oauthRecord) {
    req.oauthAuthenticated = true;
    req.oauthErpAccessToken = oauthRecord.erpSession.accessToken;
    next();
    return;
  }

  // 3. No API key configured (open local dev only)
  if (!config.mcpApiKey) {
    next();
    return;
  }

  res.setHeader("WWW-Authenticate", buildWwwAuthenticateHeader(req));
  res.status(401).json({
    error: "Unauthorized: valid OAuth Bearer token or x-mcp-api-key header required.",
  });
}

function requireMcpApiKeyOnly(req: Request, res: Response, next: NextFunction): void {
  if (isValidMcpApiKey(req.header("x-mcp-api-key"))) {
    next();
    return;
  }
  res.status(401).json({ error: "Unauthorized: valid x-mcp-api-key header required." });
}

function applyCors(req: Request, res: Response, next: NextFunction): void {
  if (config.corsOrigins.length === 0) {
    next();
    return;
  }
  const origin = req.header("origin");
  if (origin && (config.corsOrigins.includes("*") || config.corsOrigins.includes(origin))) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Vary", "Origin");
    res.setHeader("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS");
    res.setHeader(
      "Access-Control-Allow-Headers",
      "Content-Type, Authorization, X-CSRFToken, X-ERP-Token, X-MCP-API-Key, Mcp-Session-Id",
    );
  }
  if (req.method === "OPTIONS") {
    res.status(204).end();
    return;
  }
  next();
}

async function startHttpServer(): Promise<void> {
  const app = express();
  app.disable("x-powered-by");
  app.use(attachRequestId);
  app.use(applySecurityHeaders);
  app.use(express.json({ limit: "2mb" }));
  app.use(express.urlencoded({ extended: false, limit: "256kb" }));
  app.use(applyCors);

  // Cookie + CSRF secured workspace APIs (Sign-in, OTP, Chat, Overview, Console)
  registerWebApiRoutes(app);

  const mcpRateLimiter = createRateLimiter({
    name: "mcp",
    maxRequests: config.rateLimitMax,
    windowMs: config.rateLimitWindowMs,
  });

  const publicRateLimiter = createRateLimiter({
    name: "public",
    maxRequests: Math.min(config.rateLimitMax, 60),
    windowMs: config.rateLimitWindowMs,
  });

  const oauthRateLimiter = createRateLimiter({
    name: "oauth",
    maxRequests: 40,
    windowMs: config.rateLimitWindowMs,
  });

  // Register standard MCP OAuth 2.1 discovery, dynamic registration, authorize, and token endpoints
  registerOAuthRoutes(app, oauthRateLimiter);

  const sendDashboard = (_req: Request, res: Response) => {
    res.setHeader("Content-Type", "text/html; charset=utf-8");
    res.setHeader("Cache-Control", "no-store");
    res.setHeader("Content-Security-Policy", DASHBOARD_CSP);
    res.status(200).send(renderDashboardHtml());
  };
  app.get("/", publicRateLimiter, sendDashboard);
  app.get("/dashboard", publicRateLimiter, sendDashboard);

  // Public /health returns strictly {"status":"ok"} (no internal URLs, backend names, or session info).
  // Callers presenting a valid X-MCP-API-Key receive full diagnostic details.
  app.get("/health", publicRateLimiter, async (req: Request, res: Response) => {
    const authenticated = Boolean(config.mcpApiKey) && isValidMcpApiKey(req.header("x-mcp-api-key"));
    if (!authenticated && config.mcpApiKey) {
      res.status(200).json({ status: "ok" });
      return;
    }

    const [django, fastapi] = await Promise.all([
      djangoService.client.probeHealth(),
      fastApiService.client.probeHealth(),
    ]);

    res.status(200).json({
      status: "ok",
      service: "oshitech-mcp-server",
      version: "1.0.0",
      port: config.port,
      session: sessionManager.getStatus(),
      backends: { django, fastapi },
    });
  });

  // Protected /info endpoint (prevents unauthenticated inventory enumeration of all 280 tools).
  app.get("/info", mcpRateLimiter, requireMcpApiKeyOnly, (_req: Request, res: Response) => {
    res.status(200).json({
      service: "oshitech-mcp-server",
      version: "1.0.0",
      transport: "streamable-http",
      mcpEndpoint: "/mcp",
      services: SERVICE_ROUTING_MAP,
    });
  });

  // Stateless Streamable HTTP MCP endpoint — accepts OAuth 2.1 Bearer OR X-MCP-API-Key.
  app.post("/mcp", mcpRateLimiter, requireMcpAuth, async (req: AuthedRequest, res: Response) => {
    const server = createOshitechMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: undefined,
    });

    res.on("close", () => {
      void transport.close();
      void server.close();
    });

    // When authenticated via OAuth 2.1, strictly bind ONLY that user's own ERP JWT (never leak the OAuth token upstream).
    const authCtx = req.oauthAuthenticated
      ? { authorization: req.oauthErpAccessToken ? `Bearer ${req.oauthErpAccessToken}` : undefined }
      : extractAuthContext(req.headers);

    try {
      await runWithAuthContext(authCtx, async () => {
        await server.connect(transport);
        await transport.handleRequest(req, res, req.body);
      });
    } catch (error) {
      console.error("[OshitechMCPServer] Error handling /mcp request:", error);
      if (!res.headersSent) {
        res.status(500).json({
          jsonrpc: "2.0",
          error: {
            code: -32603,
            message: "Internal server error",
          },
          id: null,
        });
      }
    }
  });

  app.get("/mcp", mcpRateLimiter, requireMcpAuth, (_req: Request, res: Response) => {
    res.status(405).json({
      jsonrpc: "2.0",
      error: {
        code: -32000,
        message: "Method not allowed. Use POST /mcp for stateless MCP requests.",
      },
      id: null,
    });
  });

  app.delete("/mcp", mcpRateLimiter, requireMcpAuth, (_req: Request, res: Response) => {
    res.status(405).json({
      jsonrpc: "2.0",
      error: {
        code: -32000,
        message: "Method not allowed in stateless mode.",
      },
      id: null,
    });
  });

  app.listen(config.port, config.host, () => {
    console.log(
      [
        `Oshitech MCP Server running at http://${config.host}:${config.port}`,
        `  Dashboard UI : http://${config.host}:${config.port}/`,
        `  MCP endpoint : http://${config.host}:${config.port}/mcp`,
        `  Health check : http://${config.host}:${config.port}/health`,
        `  Routing info : http://${config.host}:${config.port}/info (auth required)`,
        `  API Key Auth : ${config.mcpApiKey ? "ENABLED (timing-safe)" : "DISABLED"}`,
        `  OAuth 2.1    : ENABLED (PKCE S256 · /.well-known/oauth-protected-resource)`,
        `  Shared Sess  : ${sessionManager.isEnabled() ? "ENABLED (solo/local mode)" : "DISABLED (multi-user safe)"}`,
        `  Rate Limit   : ${config.rateLimitMax} req / ${Math.round(config.rateLimitWindowMs / 1000)}s per IP`,
        `  Django API   : ${config.djangoApiUrl} (${SERVICE_ROUTING_MAP.django.tools.length} tools)`,
        `  FastAPI      : ${config.fastapiApiUrl} (${SERVICE_ROUTING_MAP.fastapi.tools.length} tools)`,
      ].join("\n"),
    );
  });
}

async function startStdioServer(): Promise<void> {
  // Stdio mode is inherently single-user local desktop transport; enable managed auto-refresh.
  sessionManager.setEnabled(true);
  const server = createOshitechMcpServer();
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error("Oshitech MCP Server running in stdio mode (auto-refresh enabled).");
}

const isStdio = process.argv.includes("--stdio");
const runner = isStdio ? startStdioServer : startHttpServer;

runner().catch((error) => {
  console.error("[OshitechMCPServer] Fatal startup error:", error);
  process.exit(1);
});
