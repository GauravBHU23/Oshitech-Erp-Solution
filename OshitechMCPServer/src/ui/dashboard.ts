/**
 * Oshitech MCP Server — Interactive, Responsive & Animated Control Center UI
 * Served directly from http://127.0.0.1:8100/ (and /dashboard) with zero external
 * CDN dependencies and zero embedded secrets.
 *
 * Security notes:
 * - Never embeds MCP_API_KEY or ERP tokens into the HTML.
 * - API key stays in browser sessionStorage only.
 * - Renders JSON and backend text exclusively with textContent (XSS-safe).
 * - Renders login captcha SVGs via <img src="data:image/svg+xml,..."> (XSS-safe).
 */
export function renderDashboardHtml(port: number): string {
  return `<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Oshitech MCP Control Center · Port ${port}</title>
  <style>
    :root {
      --bg: #070b14;
      --bg-elev: rgba(15, 23, 42, 0.78);
      --bg-card: rgba(17, 25, 43, 0.9);
      --bg-soft: rgba(30, 41, 59, 0.55);
      --border: rgba(148, 163, 184, 0.16);
      --border-strong: rgba(56, 189, 248, 0.45);
      --text: #e2e8f0;
      --text-dim: #94a3b8;
      --text-muted: #64748b;
      --primary: #10b981;
      --primary-glow: rgba(16, 185, 129, 0.35);
      --django: #22c55e;
      --fastapi: #06b6d4;
      --accent: #6366f1;
      --warn: #f59e0b;
      --danger: #ef4444;
      --shadow: 0 20px 50px rgba(0, 0, 0, 0.45);
      --radius: 16px;
      --radius-sm: 10px;
      --font: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
      --mono: "JetBrains Mono", "Cascadia Code", ui-monospace, SFMono-Regular, monospace;
    }

    html[data-theme="light"] {
      --bg: #f1f5f9;
      --bg-elev: rgba(255, 255, 255, 0.9);
      --bg-card: #ffffff;
      --bg-soft: #f8fafc;
      --border: rgba(15, 23, 42, 0.1);
      --border-strong: rgba(16, 185, 129, 0.45);
      --text: #0f172a;
      --text-dim: #475569;
      --text-muted: #64748b;
      --shadow: 0 12px 32px rgba(15, 23, 42, 0.08);
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: var(--font);
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      line-height: 1.5;
      overflow-x: hidden;
      background-image:
        radial-gradient(circle at 12% 10%, rgba(16, 185, 129, 0.12), transparent 38%),
        radial-gradient(circle at 88% 12%, rgba(6, 182, 212, 0.12), transparent 36%),
        radial-gradient(circle at 50% 90%, rgba(99, 102, 241, 0.08), transparent 40%);
      transition: background 0.3s ease, color 0.3s ease;
    }

    @keyframes pulseDot {
      0%, 100% { transform: scale(1); opacity: 1; }
      50% { transform: scale(1.35); opacity: 0.55; }
    }

    @keyframes floatIn {
      from { opacity: 0; transform: translateY(14px); }
      to { opacity: 1; transform: translateY(0); }
    }

    @keyframes flowDown {
      0% { background-position: 0 0; }
      100% { background-position: 0 28px; }
    }

    @keyframes shimmer {
      0% { transform: translateX(-100%); }
      100% { transform: translateX(100%); }
    }

    @keyframes spin {
      to { transform: rotate(360deg); }
    }

    .container {
      max-width: 1440px;
      margin: 0 auto;
      padding: 20px clamp(14px, 3vw, 28px) 48px;
    }

    /* ---- Top Bar ---- */
    .topbar {
      position: sticky;
      top: 12px;
      z-index: 40;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      padding: 14px 20px;
      background: var(--bg-elev);
      backdrop-filter: blur(16px);
      -webkit-backdrop-filter: blur(16px);
      border: 1px solid var(--border);
      border-radius: 18px;
      box-shadow: var(--shadow);
      animation: floatIn 0.45s ease;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
    }

    .brand-logo {
      width: 42px;
      height: 42px;
      border-radius: 12px;
      background: linear-gradient(135deg, var(--primary), var(--fastapi));
      display: grid;
      place-items: center;
      color: #fff;
      font-weight: 800;
      font-size: 16px;
      box-shadow: 0 0 24px var(--primary-glow);
      flex-shrink: 0;
    }

    .brand h1 {
      font-size: clamp(16px, 2vw, 19px);
      font-weight: 700;
      letter-spacing: -0.02em;
    }

    .brand p {
      font-size: 12px;
      color: var(--text-dim);
    }

    .status-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }

    .pill {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 6px 11px;
      font-size: 12px;
      font-weight: 600;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--bg-soft);
      color: var(--text-dim);
      transition: all 0.25s ease;
    }

    .pill .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--text-muted);
    }

    .pill.online {
      border-color: rgba(34, 197, 94, 0.35);
      color: var(--text);
    }

    .pill.online .dot {
      background: var(--django);
      box-shadow: 0 0 10px var(--django);
      animation: pulseDot 2s infinite ease-in-out;
    }

    .pill.offline {
      border-color: rgba(239, 68, 68, 0.35);
      color: #fca5a5;
    }

    .pill.offline .dot {
      background: var(--danger);
    }

    .icon-btn, .btn {
      position: relative;
      overflow: hidden;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      border: 1px solid var(--border);
      background: var(--bg-soft);
      color: var(--text);
      border-radius: var(--radius-sm);
      padding: 8px 14px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      transition: transform 0.18s ease, border-color 0.2s ease, background 0.2s ease, box-shadow 0.2s ease;
      font-family: inherit;
    }

    .icon-btn:hover, .btn:hover {
      transform: translateY(-2px);
      border-color: var(--border-strong);
      box-shadow: 0 8px 20px rgba(0, 0, 0, 0.2);
    }

    .icon-btn:active, .btn:active {
      transform: translateY(0) scale(0.98);
    }

    .btn-primary {
      background: linear-gradient(135deg, #10b981, #059669);
      border-color: rgba(16, 185, 129, 0.5);
      color: #fff;
      box-shadow: 0 6px 20px rgba(16, 185, 129, 0.28);
    }

    .btn-primary::after {
      content: "";
      position: absolute;
      inset: 0;
      background: linear-gradient(120deg, transparent, rgba(255, 255, 255, 0.24), transparent);
      transform: translateX(-100%);
    }

    .btn-primary:hover::after {
      animation: shimmer 0.8s ease;
    }

    .btn-cyan {
      background: linear-gradient(135deg, #06b6d4, #0284c7);
      border-color: rgba(6, 182, 212, 0.5);
      color: #fff;
    }

    .btn-danger {
      background: rgba(239, 68, 68, 0.15);
      border-color: rgba(239, 68, 68, 0.38);
      color: #fca5a5;
    }

    .btn:disabled {
      opacity: 0.55;
      cursor: not-allowed;
      transform: none !important;
    }

    /* ---- Metrics ---- */
    .metrics {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 14px;
      margin-top: 20px;
    }

    .metric-card {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px 20px;
      box-shadow: var(--shadow);
      animation: floatIn 0.5s ease backwards;
      transition: transform 0.22s ease, border-color 0.22s ease;
    }

    .metric-card:hover {
      transform: translateY(-4px);
      border-color: var(--border-strong);
    }

    .metric-label {
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-dim);
      font-weight: 600;
    }

    .metric-value {
      font-size: clamp(26px, 3vw, 34px);
      font-weight: 800;
      margin-top: 6px;
      letter-spacing: -0.03em;
    }

    .metric-sub {
      font-size: 12px;
      color: var(--text-muted);
      margin-top: 2px;
    }

    /* ---- Live Architecture Diagram ---- */
    .section {
      margin-top: 20px;
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px;
      box-shadow: var(--shadow);
      animation: floatIn 0.55s ease backwards;
    }

    .section-head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 16px;
    }

    .section-head h2 {
      font-size: 16px;
      font-weight: 700;
      letter-spacing: -0.01em;
    }

    .arch {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 6px;
    }

    .arch-node {
      width: 100%;
      max-width: 720px;
      text-align: center;
      padding: 15px 18px;
      border-radius: 14px;
      border: 1px solid var(--border);
      background: var(--bg-soft);
      transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
    }

    .arch-node.mcp {
      border-color: rgba(16, 185, 129, 0.5);
      background: linear-gradient(135deg, rgba(16, 185, 129, 0.14), rgba(6, 182, 212, 0.08));
      box-shadow: 0 0 32px rgba(16, 185, 129, 0.14);
    }

    .arch-node h3 {
      font-size: 15px;
      font-weight: 700;
    }

    .arch-node p {
      font-size: 12px;
      color: var(--text-dim);
      margin-top: 2px;
    }

    .arch-connector {
      width: 3px;
      height: 24px;
      border-radius: 99px;
      background: repeating-linear-gradient(
        to bottom,
        var(--primary) 0px,
        var(--primary) 7px,
        transparent 7px,
        transparent 14px
      );
      background-size: 3px 28px;
      animation: flowDown 1.1s linear infinite;
    }

    .arch-backends {
      width: 100%;
      max-width: 720px;
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }

    .arch-backend {
      cursor: pointer;
      text-align: left;
      padding: 14px 16px;
    }

    .arch-backend:hover {
      transform: translateY(-3px);
      border-color: var(--border-strong);
      box-shadow: 0 12px 24px rgba(0, 0, 0, 0.22);
    }

    .arch-backend.active-django {
      border-color: var(--django);
      box-shadow: 0 0 22px rgba(34, 197, 94, 0.22);
    }

    .arch-backend.active-fastapi {
      border-color: var(--fastapi);
      box-shadow: 0 0 22px rgba(6, 182, 212, 0.22);
    }

    .arch-backend .badge {
      display: inline-block;
      font-size: 11px;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 999px;
      margin-top: 6px;
    }

    /* ---- Auth & Quick Demo ---- */
    .auth-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 12px;
      align-items: end;
    }

    .field label {
      display: block;
      font-size: 12px;
      font-weight: 600;
      color: var(--text-dim);
      margin-bottom: 6px;
    }

    .input, .textarea, .select {
      width: 100%;
      border: 1px solid var(--border);
      background: var(--bg-soft);
      color: var(--text);
      border-radius: var(--radius-sm);
      padding: 9px 12px;
      font-size: 13px;
      font-family: inherit;
      outline: none;
      transition: border-color 0.2s ease, box-shadow 0.2s ease;
    }

    .input:focus, .textarea:focus, .select:focus {
      border-color: var(--primary);
      box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.16);
    }

    .quick-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 14px;
    }

    /* ---- Workspace Grid ---- */
    .workspace {
      display: grid;
      grid-template-columns: minmax(300px, 410px) minmax(0, 1fr);
      gap: 18px;
      margin-top: 20px;
      align-items: start;
    }

    .panel {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px;
      box-shadow: var(--shadow);
    }

    .tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-bottom: 12px;
    }

    .tab {
      border: 1px solid var(--border);
      background: var(--bg-soft);
      color: var(--text-dim);
      padding: 6px 11px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.2s ease;
    }

    .tab.active {
      background: var(--primary);
      border-color: var(--primary);
      color: #fff;
      box-shadow: 0 4px 14px var(--primary-glow);
    }

    .tool-list {
      max-height: 540px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 8px;
      padding-right: 4px;
      margin-top: 12px;
    }

    .tool-list::-webkit-scrollbar { width: 6px; }
    .tool-list::-webkit-scrollbar-thumb {
      background: rgba(148, 163, 184, 0.28);
      border-radius: 999px;
    }

    .tool-item {
      width: 100%;
      text-align: left;
      background: var(--bg-soft);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 11px 12px;
      cursor: pointer;
      color: var(--text);
      transition: transform 0.16s ease, border-color 0.2s ease, background 0.2s ease;
    }

    .tool-item:hover {
      transform: translateX(4px);
      border-color: var(--border-strong);
    }

    .tool-item.selected {
      border-color: var(--primary);
      background: linear-gradient(135deg, rgba(16, 185, 129, 0.16), rgba(6, 182, 212, 0.08));
    }

    .tool-name {
      font-family: var(--mono);
      font-size: 12.5px;
      font-weight: 700;
      word-break: break-word;
    }

    .tool-meta {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: 5px;
    }

    .tag {
      font-size: 10.5px;
      font-weight: 700;
      padding: 2px 7px;
      border-radius: 6px;
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }

    .tag-django { background: rgba(34, 197, 94, 0.16); color: #86efac; }
    .tag-fastapi { background: rgba(6, 182, 212, 0.16); color: #67e8f9; }
    .tag-read { background: rgba(99, 102, 241, 0.16); color: #a5b4fc; }
    .tag-write { background: rgba(245, 158, 11, 0.16); color: #fcd34d; }
    .tag-danger { background: rgba(239, 68, 68, 0.16); color: #fca5a5; }

    html[data-theme="light"] .tag-django { color: #15803d; }
    html[data-theme="light"] .tag-fastapi { color: #0e7490; }
    html[data-theme="light"] .tag-read { color: #4338ca; }
    html[data-theme="light"] .tag-write { color: #b45309; }
    html[data-theme="light"] .tag-danger { color: #b91c1c; }

    .tool-desc {
      font-size: 12px;
      color: var(--text-dim);
      margin-top: 5px;
    }

    .textarea {
      font-family: var(--mono);
      min-height: 125px;
      resize: vertical;
    }

    .output-box {
      margin-top: 14px;
      border: 1px solid var(--border);
      border-radius: 12px;
      background: rgba(2, 6, 23, 0.72);
      overflow: hidden;
    }

    html[data-theme="light"] .output-box {
      background: #0f172a;
      color: #e2e8f0;
    }

    .output-head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 10px 14px;
      border-bottom: 1px solid rgba(148, 163, 184, 0.16);
      font-size: 12px;
      color: #cbd5e1;
    }

    .output-pre {
      font-family: var(--mono);
      font-size: 12px;
      padding: 14px;
      max-height: 390px;
      overflow: auto;
      white-space: pre-wrap;
      word-break: break-word;
      color: #e2e8f0;
    }

    .spinner {
      width: 14px;
      height: 14px;
      border: 2px solid rgba(255, 255, 255, 0.35);
      border-top-color: #fff;
      border-radius: 50%;
      animation: spin 0.7s linear infinite;
    }

    .history-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
      max-height: 220px;
      overflow-y: auto;
      margin-top: 12px;
    }

    .history-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 9px 12px;
      border-radius: 10px;
      background: var(--bg-soft);
      border: 1px solid var(--border);
      font-size: 12px;
      cursor: pointer;
      transition: border-color 0.2s ease, transform 0.16s ease;
    }

    .history-row:hover {
      border-color: var(--border-strong);
      transform: translateX(3px);
    }

    /* ---- Login Modal ---- */
    .modal-backdrop {
      position: fixed;
      inset: 0;
      z-index: 90;
      background: rgba(2, 6, 23, 0.72);
      backdrop-filter: blur(8px);
      display: none;
      align-items: center;
      justify-content: center;
      padding: 16px;
    }

    .modal-backdrop.open { display: flex; }

    .modal {
      width: 100%;
      max-width: 440px;
      background: var(--bg-card);
      border: 1px solid var(--border-strong);
      border-radius: 18px;
      padding: 22px;
      box-shadow: var(--shadow);
      animation: floatIn 0.25s ease;
    }

    .captcha-box {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 8px;
      background: #fff;
      border-radius: 10px;
      margin: 10px 0;
    }

    .captcha-box img {
      height: 54px;
      max-width: 210px;
      border-radius: 6px;
    }

    .toast {
      position: fixed;
      right: 18px;
      bottom: 18px;
      z-index: 100;
      padding: 11px 16px;
      border-radius: 12px;
      background: #0f172a;
      color: #fff;
      border: 1px solid rgba(16, 185, 129, 0.45);
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.4);
      font-size: 13px;
      font-weight: 600;
      transform: translateY(20px);
      opacity: 0;
      pointer-events: none;
      transition: all 0.25s ease;
    }

    .toast.show {
      transform: translateY(0);
      opacity: 1;
    }

    @media (max-width: 960px) {
      .workspace { grid-template-columns: 1fr; }
      .arch-backends { grid-template-columns: 1fr; }
    }

    @media (max-width: 560px) {
      .topbar { position: static; }
      .container { padding: 12px 12px 36px; }
    }
  </style>
</head>
<body>
  <div class="container">
    <!-- Top Sticky Bar -->
    <header class="topbar">
      <div class="brand">
        <div class="brand-logo">OM</div>
        <div>
          <h1>Oshitech MCP Control Center</h1>
          <p>Interactive Playground · Node.js + Pure TypeScript · Port ${port}</p>
        </div>
      </div>
      <div class="status-row">
        <span id="pill-mcp" class="pill online"><span class="dot"></span>MCP :${port}</span>
        <span id="pill-django" class="pill"><span class="dot"></span>Django :8000</span>
        <span id="pill-fastapi" class="pill"><span class="dot"></span>FastAPI :8001</span>
        <span id="pill-session" class="pill"><span class="dot"></span>Session: None</span>
        <button id="btn-refresh-health" class="icon-btn" type="button" title="Refresh live health">↻ Health</button>
        <button id="btn-theme" class="icon-btn" type="button" title="Toggle Dark/Light theme">◐ Theme</button>
      </div>
    </header>

    <!-- Animated Metric Strip -->
    <section class="metrics">
      <div class="metric-card">
        <div class="metric-label">Total MCP Tools</div>
        <div id="metric-total" class="metric-value" style="color: var(--primary);">0</div>
        <div class="metric-sub">Exact 1:1 parity across both backends</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Django Service (:8000)</div>
        <div id="metric-django" class="metric-value" style="color: var(--django);">0</div>
        <div id="metric-django-sub" class="metric-sub">Checking Traefik proxy...</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">FastAPI Service (:8001)</div>
        <div id="metric-fastapi" class="metric-value" style="color: var(--fastapi);">0</div>
        <div id="metric-fastapi-sub" class="metric-sub">Checking status...</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Live Calls Made</div>
        <div id="metric-calls" class="metric-value" style="color: var(--accent);">0</div>
        <div id="metric-latency" class="metric-sub">Last latency: —</div>
      </div>
    </section>

    <!-- Interactive Architecture Flow -->
    <section class="section">
      <div class="section-head">
        <h2>Live Architecture Flow</h2>
        <span style="font-size:12px;color:var(--text-dim);">Click a backend card to filter tools</span>
      </div>
      <div class="arch">
        <div class="arch-node">
          <h3>AI Clients &amp; This Playground</h3>
          <p>ChatGPT · Claude Desktop · Cursor · Streamable HTTP (/mcp) · Stdio</p>
        </div>
        <div class="arch-connector"></div>
        <div class="arch-node mcp">
          <h3>Oshitech MCP Server · Port ${port}</h3>
          <p>Pure TypeScript · Per-Request Auth Isolation · Auto-Refresh Session Manager</p>
        </div>
        <div class="arch-connector"></div>
        <div class="arch-backends">
          <div id="card-django" class="arch-node arch-backend">
            <h3>Django Backend · Port 8000</h3>
            <p id="arch-django-desc">Traefik Web-Cluster · ERP, Students, Fees, Users, Attendance, Analytics</p>
            <span id="arch-django-badge" class="badge tag-django">Checking...</span>
          </div>
          <div id="card-fastapi" class="arch-node arch-backend">
            <h3>FastAPI Backend · Port 8001</h3>
            <p id="arch-fastapi-desc">Mirrored Async API · Analytics, Reports, Processing, STRE</p>
            <span id="arch-fastapi-badge" class="badge tag-fastapi">Checking...</span>
          </div>
        </div>
      </div>
    </section>

    <!-- Auth & Quick Actions -->
    <section class="section">
      <div class="section-head">
        <h2>Connection &amp; Quick Demo Actions</h2>
        <button id="btn-open-login" class="btn btn-primary" type="button">🔐 Sign In (Auto-Refresh)</button>
      </div>
      <div class="auth-grid">
        <div class="field">
          <label for="input-api-key">X-MCP-API-Key (saved only in this browser tab)</label>
          <input id="input-api-key" class="input" type="password" placeholder="Paste MCP_API_KEY from .env" autocomplete="off" />
        </div>
        <div class="field">
          <label for="input-bearer">Optional Per-Request Bearer JWT (multi-user mode)</label>
          <input id="input-bearer" class="input" type="password" placeholder="Leave empty to use auto-refresh session" autocomplete="off" />
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button id="btn-connect" class="btn btn-primary" type="button">⚡ Load Live Tools</button>
          <button id="btn-clear-key" class="btn btn-danger" type="button">Clear Keys</button>
        </div>
      </div>
      <div class="quick-row">
        <button class="btn quick-btn" data-tool="django_health_check" type="button">🩺 Django Health</button>
        <button class="btn quick-btn" data-tool="django_get_public_overview" type="button">📊 Public Overview (Live DB)</button>
        <button class="btn quick-btn" data-tool="django_get_subscription_catalog" type="button">💳 Subscription Plans</button>
        <button class="btn quick-btn" data-tool="django_session_status" type="button">🔑 Session Status</button>
        <button class="btn quick-btn" data-tool="fastapi_health_check" type="button">⚡ FastAPI Health</button>
        <button class="btn quick-btn" data-tool="django_get_current_user" type="button">👤 My Profile (/me)</button>
      </div>
    </section>

    <!-- Main Explorer & Playground -->
    <section class="workspace">
      <div class="panel">
        <div class="section-head" style="margin-bottom:10px;">
          <h2>Tool Explorer</h2>
          <span id="filtered-count" class="pill">0 tools</span>
        </div>
        <div class="tabs">
          <button class="tab active" data-filter="all" type="button">All</button>
          <button class="tab" data-filter="django" type="button">Django :8000</button>
          <button class="tab" data-filter="fastapi" type="button">FastAPI :8001</button>
          <button class="tab" data-filter="read" type="button">Read-Only</button>
          <button class="tab" data-filter="write" type="button">Write / CRUD</button>
        </div>
        <input id="input-search" class="input" type="search" placeholder="Search tools (students, fee, attendance, stre, audit...)" />
        <div id="tool-list" class="tool-list">
          <div style="padding:18px; text-align:center; color:var(--text-dim); font-size:13px;">
            Enter your <strong>X-MCP-API-Key</strong> and click <strong>Load Live Tools</strong> to explore all tools.
          </div>
        </div>
      </div>

      <div class="panel">
        <div class="section-head" style="margin-bottom:10px;">
          <div>
            <h2 id="selected-tool-name" style="font-family:var(--mono); font-size:15px;">Select a tool to execute</h2>
            <p id="selected-tool-desc" style="font-size:12.5px; color:var(--text-dim); margin-top:3px;">
              Pick any tool from the explorer or click a quick demo button above.
            </p>
          </div>
          <div id="selected-tool-tags" class="tool-meta"></div>
        </div>

        <div class="field" style="margin-top:12px;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
            <label for="input-args" style="margin:0;">Tool Arguments (JSON)</label>
            <button id="btn-sample-args" class="icon-btn" type="button" style="padding:4px 9px; font-size:11.5px;">✨ Fill Sample</button>
          </div>
          <textarea id="input-args" class="textarea" spellcheck="false">{}</textarea>
        </div>

        <div style="display:flex; flex-wrap:wrap; gap:10px; margin-top:12px; align-items:center;">
          <button id="btn-run-tool" class="btn btn-primary" type="button" disabled>▶ Execute Tool</button>
          <button id="btn-copy-output" class="btn" type="button">⧉ Copy Response</button>
          <button id="btn-clear-output" class="btn" type="button">Clear Output</button>
        </div>

        <div class="output-box">
          <div class="output-head">
            <span id="output-status">Waiting for execution...</span>
            <span id="output-meta">—</span>
          </div>
          <pre id="output-pre" class="output-pre">Response JSON will appear here.</pre>
        </div>

        <div style="margin-top:18px;">
          <div class="section-head" style="margin-bottom:6px;">
            <h2 style="font-size:14px;">Recent Executions</h2>
            <button id="btn-clear-history" class="icon-btn" type="button" style="padding:4px 9px; font-size:11.5px;">Clear</button>
          </div>
          <div id="history-list" class="history-list">
            <div style="font-size:12px; color:var(--text-muted); padding:6px;">No calls yet.</div>
          </div>
        </div>
      </div>
    </section>
  </div>

  <!-- Interactive Login Modal -->
  <div id="login-modal" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="login-title">
    <div class="modal">
      <div class="section-head" style="margin-bottom:10px;">
        <h2 id="login-title">Sign In to Oshitech ERP</h2>
        <button id="btn-close-login" class="icon-btn" type="button" style="padding:4px 10px;">✕</button>
      </div>
      <p style="font-size:12px; color:var(--text-dim); margin-bottom:12px;">
        Tokens are cached in MCP Server memory only and auto-refresh every 15 min on 401.
      </p>
      <div class="field" style="margin-bottom:10px;">
        <label for="login-email">Email</label>
        <input id="login-email" class="input" type="email" placeholder="admin@oshitech.in" />
      </div>
      <div class="field" style="margin-bottom:10px;">
        <label for="login-password">Password</label>
        <input id="login-password" class="input" type="password" placeholder="••••••••" />
      </div>
      <div class="field">
        <label>Security Captcha</label>
        <div class="captcha-box">
          <img id="captcha-img" alt="Login captcha" />
          <button id="btn-reload-captcha" class="btn btn-cyan" type="button" style="padding:6px 10px; font-size:12px;">↻ New</button>
        </div>
        <input id="login-captcha" class="input" type="text" placeholder="Type characters shown above" />
      </div>
      <p id="login-error" style="font-size:12px; color:var(--danger); margin-top:8px; min-height:18px;"></p>
      <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:12px;">
        <button id="btn-cancel-login" class="btn" type="button">Cancel</button>
        <button id="btn-submit-login" class="btn btn-primary" type="button">Sign In</button>
      </div>
    </div>
  </div>

  <div id="toast" class="toast"></div>

  <script>
    (function () {
      const state = {
        tools: [],
        filter: "all",
        search: "",
        selected: null,
        history: [],
        callsCount: 0,
        captchaId: "",
        lastOutput: "",
      };

      const el = (id) => document.getElementById(id);

      function showToast(msg) {
        const t = el("toast");
        t.textContent = msg;
        t.classList.add("show");
        clearTimeout(showToast._timer);
        showToast._timer = setTimeout(() => t.classList.remove("show"), 2600);
      }

      function animateNumber(node, target) {
        const start = Number.parseInt(node.textContent || "0", 10) || 0;
        const duration = 450;
        const startedAt = performance.now();
        function frame(now) {
          const p = Math.min(1, (now - startedAt) / duration);
          const eased = 1 - Math.pow(1 - p, 3);
          node.textContent = String(Math.round(start + (target - start) * eased));
          if (p < 1) requestAnimationFrame(frame);
        }
        requestAnimationFrame(frame);
      }

      function getApiKey() {
        return el("input-api-key").value.trim();
      }

      function getHeaders() {
        const h = {
          "Content-Type": "application/json",
          "Accept": "application/json, text/event-stream",
        };
        const apiKey = getApiKey();
        if (apiKey) h["X-MCP-API-Key"] = apiKey;
        const bearer = el("input-bearer").value.trim();
        if (bearer) h["Authorization"] = bearer.startsWith("Bearer ") ? bearer : "Bearer " + bearer;
        return h;
      }

      function parseMcpResponse(raw) {
        const trimmed = raw.trim();
        if (trimmed.startsWith("{")) return JSON.parse(trimmed);
        const line = trimmed.split("\\n").find((l) => l.startsWith("data: "));
        if (line) return JSON.parse(line.slice(6));
        return { raw };
      }

      async function mcpRequest(method, params) {
        const started = performance.now();
        const res = await fetch("/mcp", {
          method: "POST",
          headers: getHeaders(),
          body: JSON.stringify({ jsonrpc: "2.0", id: Date.now(), method, params: params || {} }),
        });
        const elapsed = Math.round(performance.now() - started);
        const text = await res.text();
        if (!res.ok) {
          let errMsg = "HTTP " + res.status;
          try {
            const j = JSON.parse(text);
            if (j.error) errMsg = typeof j.error === "string" ? j.error : j.error.message || errMsg;
          } catch (_) {}
          throw new Error(errMsg);
        }
        return { payload: parseMcpResponse(text), elapsed };
      }

      async function refreshHealth() {
        try {
          const headers = {};
          const apiKey = getApiKey();
          if (apiKey) headers["X-MCP-API-Key"] = apiKey;
          const res = await fetch("/health", { headers });
          const data = await res.json();
          const dj = data.backends && data.backends.django;
          const fa = data.backends && data.backends.fastapi;
          const sess = data.session || {};

          const djOnline = Boolean(dj && dj.reachable);
          const faOnline = Boolean(fa && fa.reachable);

          el("pill-django").className = "pill " + (djOnline ? "online" : "offline");
          el("pill-fastapi").className = "pill " + (faOnline ? "online" : "offline");
          el("pill-session").className = "pill " + (sess.has_access_token ? "online" : "");
          el("pill-session").lastChild.textContent = sess.enabled === false
            ? "Session: Isolated"
            : sess.has_access_token
              ? "Session: " + sess.source
              : "Session: None";

          el("arch-django-badge").textContent = djOnline
            ? (dj.url ? "ONLINE · DB & Cache Ready" : "ONLINE")
            : "OFFLINE";
          el("arch-django-badge").className = "badge " + (djOnline ? "tag-django" : "tag-danger");
          el("metric-django-sub").textContent = djOnline
            ? (dj.url ? "Online via " + dj.url : "Online")
            : "Offline";

          el("arch-fastapi-badge").textContent = faOnline
            ? (fa.url ? "ONLINE · DB & Cache Ready" : "ONLINE")
            : "OFFLINE (Optional)";
          el("arch-fastapi-badge").className = "badge " + (faOnline ? "tag-fastapi" : "tag-write");
          el("metric-fastapi-sub").textContent = faOnline
            ? (fa.url ? "Online via " + fa.url : "Online")
            : "Not started yet";
        } catch (err) {
          showToast("Health check failed: " + err.message);
        }
      }

      async function loadInfoCounts() {
        const apiKey = getApiKey();
        if (!apiKey) return;
        try {
          const res = await fetch("/info", { headers: { "X-MCP-API-Key": apiKey } });
          if (!res.ok) return;
          const info = await res.json();
          const djCount = info.services.django.tools.length;
          const faCount = info.services.fastapi.tools.length;
          animateNumber(el("metric-django"), djCount);
          animateNumber(el("metric-fastapi"), faCount);
          animateNumber(el("metric-total"), djCount + faCount);
        } catch (_) {}
      }

      function toolMeta(tool) {
        const isDjango = tool.name.startsWith("django_");
        const isRead = Boolean(tool.annotations && tool.annotations.readOnlyHint);
        const isDestructive = Boolean(tool.annotations && tool.annotations.destructiveHint);
        return { isDjango, isRead, isDestructive };
      }

      function getFilteredTools() {
        const q = state.search.trim().toLowerCase();
        return state.tools.filter((t) => {
          const m = toolMeta(t);
          if (state.filter === "django" && !m.isDjango) return false;
          if (state.filter === "fastapi" && m.isDjango) return false;
          if (state.filter === "read" && !m.isRead) return false;
          if (state.filter === "write" && m.isRead) return false;
          if (q && !t.name.toLowerCase().includes(q) && !(t.description || "").toLowerCase().includes(q)) return false;
          return true;
        });
      }

      function renderToolList() {
        const list = el("tool-list");
        const filtered = getFilteredTools();
        el("filtered-count").textContent = filtered.length + " tools";
        list.textContent = "";

        if (filtered.length === 0) {
          const empty = document.createElement("div");
          empty.style.cssText = "padding:18px;text-align:center;color:var(--text-dim);font-size:13px;";
          empty.textContent = state.tools.length === 0
            ? "Paste X-MCP-API-Key and click Load Live Tools."
            : "No tools match your search/filter.";
          list.appendChild(empty);
          return;
        }

        filtered.forEach((tool) => {
          const m = toolMeta(tool);
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "tool-item" + (state.selected && state.selected.name === tool.name ? " selected" : "");

          const nm = document.createElement("div");
          nm.className = "tool-name";
          nm.textContent = tool.name;

          const meta = document.createElement("div");
          meta.className = "tool-meta";

          const bTag = document.createElement("span");
          bTag.className = "tag " + (m.isDjango ? "tag-django" : "tag-fastapi");
          bTag.textContent = m.isDjango ? "Django" : "FastAPI";
          meta.appendChild(bTag);

          const aTag = document.createElement("span");
          aTag.className = "tag " + (m.isDestructive ? "tag-danger" : m.isRead ? "tag-read" : "tag-write");
          aTag.textContent = m.isDestructive ? "Delete" : m.isRead ? "Read" : "Write";
          meta.appendChild(aTag);

          const desc = document.createElement("div");
          desc.className = "tool-desc";
          desc.textContent = (tool.description || "").replace(/^\\[[^\\]]+\\]\\s*/, "");

          btn.appendChild(nm);
          btn.appendChild(meta);
          btn.appendChild(desc);
          btn.addEventListener("click", () => selectTool(tool));
          list.appendChild(btn);
        });
      }

      function buildSampleArgs(tool) {
        const props = (tool.inputSchema && tool.inputSchema.properties) || {};
        const req = new Set((tool.inputSchema && tool.inputSchema.required) || []);
        const out = {};
        Object.entries(props).forEach(([key, schema]) => {
          if (!req.has(key) && key !== "search" && key !== "page") return;
          if (schema.type === "integer" || schema.type === "number") out[key] = 1;
          else if (schema.type === "boolean") out[key] = true;
          else if (schema.type === "array") out[key] = [];
          else if (schema.type === "object") out[key] = {};
          else if (Array.isArray(schema.enum) && schema.enum.length > 0) out[key] = schema.enum[0];
          else out[key] = "";
        });
        return JSON.stringify(out, null, 2);
      }

      function selectTool(tool) {
        state.selected = tool;
        el("selected-tool-name").textContent = tool.name;
        el("selected-tool-desc").textContent = tool.description || "";
        el("btn-run-tool").disabled = false;

        const tags = el("selected-tool-tags");
        tags.textContent = "";
        const m = toolMeta(tool);
        const sTag = document.createElement("span");
        sTag.className = "tag " + (m.isDjango ? "tag-django" : "tag-fastapi");
        sTag.textContent = m.isDjango ? "Django :8000" : "FastAPI :8001";
        tags.appendChild(sTag);

        const rTag = document.createElement("span");
        rTag.className = "tag " + (m.isDestructive ? "tag-danger" : m.isRead ? "tag-read" : "tag-write");
        rTag.textContent = m.isDestructive ? "Destructive" : m.isRead ? "Read-Only" : "Write";
        tags.appendChild(rTag);

        el("input-args").value = buildSampleArgs(tool);
        renderToolList();
      }

      function renderHistory() {
        const box = el("history-list");
        box.textContent = "";
        if (state.history.length === 0) {
          const empty = document.createElement("div");
          empty.style.cssText = "font-size:12px;color:var(--text-muted);padding:6px;";
          empty.textContent = "No calls yet.";
          box.appendChild(empty);
          return;
        }
        state.history.forEach((entry) => {
          const row = document.createElement("div");
          row.className = "history-row";

          const left = document.createElement("span");
          left.style.fontFamily = "var(--mono)";
          left.textContent = entry.name;

          const right = document.createElement("span");
          right.className = "tag " + (entry.isError ? "tag-danger" : "tag-django");
          right.textContent = (entry.isError ? "ERR" : "OK") + " · " + entry.elapsed + "ms";

          row.appendChild(left);
          row.appendChild(right);
          row.addEventListener("click", () => {
            el("output-status").textContent = entry.name + (entry.isError ? " · Error" : " · Success");
            el("output-meta").textContent = entry.elapsed + " ms · " + entry.time;
            el("output-pre").textContent = entry.output;
            state.lastOutput = entry.output;
          });
          box.appendChild(row);
        });
      }

      async function executeTool(toolName, args) {
        if (!getApiKey()) {
          showToast("Please paste your X-MCP-API-Key first");
          el("input-api-key").focus();
          return;
        }
        const btn = el("btn-run-tool");
        const prevText = btn.textContent;
        btn.disabled = true;
        btn.textContent = "";
        const sp = document.createElement("span");
        sp.className = "spinner";
        btn.appendChild(sp);
        btn.appendChild(document.createTextNode(" Running..."));

        el("output-status").textContent = "Calling " + toolName + "...";
        try {
          const { payload, elapsed } = await mcpRequest("tools/call", { name: toolName, arguments: args || {} });
          const isError = Boolean(payload.error || (payload.result && payload.result.isError));
          let displayText = "";
          if (payload.result && Array.isArray(payload.result.content) && payload.result.content[0]) {
            const raw = payload.result.content[0].text || "";
            try { displayText = JSON.stringify(JSON.parse(raw), null, 2); }
            catch (_) { displayText = raw; }
          } else {
            displayText = JSON.stringify(payload, null, 2);
          }

          state.callsCount += 1;
          state.lastOutput = displayText;
          el("metric-calls").textContent = String(state.callsCount);
          el("metric-latency").textContent = "Last latency: " + elapsed + " ms";
          el("output-status").textContent = toolName + (isError ? " · Error" : " · 200 OK");
          el("output-meta").textContent = elapsed + " ms · " + new Date().toLocaleTimeString();
          el("output-pre").textContent = displayText;

          state.history.unshift({
            name: toolName,
            elapsed,
            isError,
            output: displayText,
            time: new Date().toLocaleTimeString(),
          });
          state.history = state.history.slice(0, 15);
          renderHistory();
          refreshHealth();
        } catch (err) {
          el("output-status").textContent = toolName + " · Failed";
          el("output-meta").textContent = "Error";
          el("output-pre").textContent = err.message;
          showToast(err.message);
        } finally {
          btn.disabled = !state.selected;
          btn.textContent = prevText || "▶ Execute Tool";
        }
      }

      async function loadTools() {
        const key = getApiKey();
        if (key) sessionStorage.setItem("oshitech_mcp_key", key);
        try {
          const { payload, elapsed } = await mcpRequest("tools/list", {});
          state.tools = (payload.result && payload.result.tools) || [];
          renderToolList();
          loadInfoCounts();
          refreshHealth();
          showToast("Loaded " + state.tools.length + " tools in " + elapsed + "ms");
          if (state.tools.length > 0 && !state.selected) {
            const starter = state.tools.find((t) => t.name === "django_get_public_overview") || state.tools[0];
            selectTool(starter);
          }
        } catch (err) {
          showToast("Could not load tools: " + err.message);
          el("output-status").textContent = "Auth / Connection Error";
          el("output-pre").textContent = err.message + "\\n\\nTip: Paste the exact MCP_API_KEY from OshitechMCPServer/.env";
        }
      }

      async function loadCaptcha() {
        el("login-error").textContent = "";
        try {
          const { payload } = await mcpRequest("tools/call", { name: "django_get_login_captcha", arguments: {} });
          const raw = payload.result.content[0].text;
          const parsed = JSON.parse(raw);
          state.captchaId = parsed.data.id;
          el("captcha-img").src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(parsed.data.svg);
        } catch (err) {
          el("login-error").textContent = "Captcha error: " + err.message;
        }
      }

      // ---- Wire Events ----
      const savedKey = sessionStorage.getItem("oshitech_mcp_key");
      if (savedKey) el("input-api-key").value = savedKey;

      el("btn-theme").addEventListener("click", () => {
        const html = document.documentElement;
        html.setAttribute("data-theme", html.getAttribute("data-theme") === "dark" ? "light" : "dark");
      });

      el("btn-refresh-health").addEventListener("click", () => {
        refreshHealth();
        showToast("Health refreshed");
      });

      el("btn-connect").addEventListener("click", loadTools);
      el("btn-clear-key").addEventListener("click", () => {
        sessionStorage.removeItem("oshitech_mcp_key");
        el("input-api-key").value = "";
        el("input-bearer").value = "";
        showToast("Keys cleared from this tab");
      });

      el("input-search").addEventListener("input", (e) => {
        state.search = e.target.value;
        renderToolList();
      });

      document.querySelectorAll(".tab").forEach((tab) => {
        tab.addEventListener("click", () => {
          document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
          tab.classList.add("active");
          state.filter = tab.getAttribute("data-filter");
          el("card-django").classList.toggle("active-django", state.filter === "django");
          el("card-fastapi").classList.toggle("active-fastapi", state.filter === "fastapi");
          renderToolList();
        });
      });

      el("card-django").addEventListener("click", () => {
        document.querySelector('.tab[data-filter="django"]').click();
      });
      el("card-fastapi").addEventListener("click", () => {
        document.querySelector('.tab[data-filter="fastapi"]').click();
      });

      document.querySelectorAll(".quick-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const toolName = btn.getAttribute("data-tool");
          const found = state.tools.find((t) => t.name === toolName);
          if (found) selectTool(found);
          executeTool(toolName, {});
        });
      });

      el("btn-sample-args").addEventListener("click", () => {
        if (state.selected) el("input-args").value = buildSampleArgs(state.selected);
      });

      el("btn-run-tool").addEventListener("click", () => {
        if (!state.selected) return;
        let args = {};
        try {
          const txt = el("input-args").value.trim();
          args = txt ? JSON.parse(txt) : {};
        } catch (err) {
          showToast("Invalid JSON arguments");
          return;
        }
        executeTool(state.selected.name, args);
      });

      el("btn-copy-output").addEventListener("click", async () => {
        if (!state.lastOutput) return;
        await navigator.clipboard.writeText(state.lastOutput);
        showToast("Response copied!");
      });

      el("btn-clear-output").addEventListener("click", () => {
        state.lastOutput = "";
        el("output-status").textContent = "Cleared";
        el("output-meta").textContent = "—";
        el("output-pre").textContent = "Response JSON will appear here.";
      });

      el("btn-clear-history").addEventListener("click", () => {
        state.history = [];
        renderHistory();
      });

      el("btn-open-login").addEventListener("click", () => {
        if (!getApiKey()) {
          showToast("Paste X-MCP-API-Key first");
          return;
        }
        el("login-modal").classList.add("open");
        loadCaptcha();
      });

      const closeModal = () => el("login-modal").classList.remove("open");
      el("btn-close-login").addEventListener("click", closeModal);
      el("btn-cancel-login").addEventListener("click", closeModal);
      el("btn-reload-captcha").addEventListener("click", loadCaptcha);

      el("btn-submit-login").addEventListener("click", async () => {
        el("login-error").textContent = "";
        const email = el("login-email").value.trim();
        const password = el("login-password").value;
        const captcha = el("login-captcha").value.trim();
        if (!email || !password || !captcha) {
          el("login-error").textContent = "Enter email, password, and captcha.";
          return;
        }
        try {
          const { payload } = await mcpRequest("tools/call", {
            name: "django_login",
            arguments: { email, password, captcha_id: state.captchaId, captcha },
          });
          if (payload.result && payload.result.isError) {
            el("login-error").textContent = payload.result.content[0].text;
            loadCaptcha();
            return;
          }
          closeModal();
          el("login-password").value = "";
          el("login-captcha").value = "";
          showToast("Signed in! Auto-refresh session active.");
          refreshHealth();
        } catch (err) {
          el("login-error").textContent = err.message;
        }
      });

      // Boot
      loadInfoCounts();
      refreshHealth();
      setInterval(refreshHealth, 15000);
      if (savedKey) loadTools();
    })();
  </script>
</body>
</html>`;
}
