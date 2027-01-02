/**
 * Oshitech Education ERP — Secure Workspace & AI Assistant Portal
 * - 100% English UI with zero internal infrastructure/port/framework leaks.
 * - Strictly cookie-based (HttpOnly session cookie + double-submit CSRF token).
 * - Zero API keys, JWTs, or secrets stored in browser storage or embedded in HTML.
 * - Strict XSS-safe DOM rendering (textContent + data:image/svg+xml img src).
 */
export function renderDashboardHtml(): string {
  return `<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Oshitech Workspace</title>
  <style>
    :root,
    html[data-theme="light"] {
      --bg: #f4f7fb;
      --bg-elev: rgba(255, 255, 255, 0.96);
      --bg-card: #ffffff;
      --bg-soft: #f8fafc;
      --bg-input: #ffffff;
      --border: rgba(15, 23, 42, 0.11);
      --border-strong: rgba(5, 150, 105, 0.55);
      --text: #0f172a;
      --text-dim: #334155;
      --text-muted: #64748b;
      --primary: #059669;
      --primary-hover: #047857;
      --primary-soft: rgba(5, 150, 105, 0.1);
      --accent: #0284c7;
      --accent-soft: rgba(2, 132, 199, 0.1);
      --indigo: #4f46e5;
      --warn: #d97706;
      --danger: #dc2626;
      --danger-bg: rgba(220, 38, 38, 0.08);
      --danger-text: #991b1b;
      --info-bg: rgba(2, 132, 199, 0.09);
      --info-text: #075985;
      --output-bg: #0f172a;
      --output-text: #f1f5f9;
      --shadow-sm: 0 2px 8px rgba(15, 23, 42, 0.04);
      --shadow: 0 10px 28px rgba(15, 23, 42, 0.07);
      --shadow-lg: 0 18px 44px rgba(15, 23, 42, 0.1);
      --radius: 18px;
      --radius-sm: 11px;
      --font: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
      --mono: "JetBrains Mono", "Cascadia Code", ui-monospace, SFMono-Regular, monospace;
    }

    html[data-theme="dark"] {
      --bg: #060b16;
      --bg-elev: rgba(13, 21, 38, 0.96);
      --bg-card: #0f172a;
      --bg-soft: #152036;
      --bg-input: #0b1220;
      --border: rgba(148, 163, 184, 0.2);
      --border-strong: rgba(16, 185, 129, 0.55);
      --text: #f8fafc;
      --text-dim: #cbd5e1;
      --text-muted: #94a3b8;
      --primary: #10b981;
      --primary-hover: #059669;
      --primary-soft: rgba(16, 185, 129, 0.16);
      --accent: #38bdf8;
      --accent-soft: rgba(56, 189, 248, 0.16);
      --indigo: #818cf8;
      --warn: #fbbf24;
      --danger: #f87171;
      --danger-bg: rgba(239, 68, 68, 0.16);
      --danger-text: #fecaca;
      --info-bg: rgba(56, 189, 248, 0.15);
      --info-text: #bae6fd;
      --output-bg: #020617;
      --output-text: #f8fafc;
      --shadow-sm: 0 2px 10px rgba(0, 0, 0, 0.35);
      --shadow: 0 18px 42px rgba(0, 0, 0, 0.48);
      --shadow-lg: 0 24px 58px rgba(0, 0, 0, 0.58);
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }

    /* Custom subtle scrollbars */
    ::-webkit-scrollbar { width: 8px; height: 8px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: rgba(100, 116, 139, 0.3); border-radius: 999px; }
    ::-webkit-scrollbar-thumb:hover { background: rgba(100, 116, 139, 0.5); }

    body {
      font-family: var(--font);
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      line-height: 1.5;
      overflow-x: hidden;
      font-variant-numeric: tabular-nums;
      background-image:
        radial-gradient(circle at 8% 4%, rgba(16, 185, 129, 0.09), transparent 34%),
        radial-gradient(circle at 92% 6%, rgba(14, 165, 233, 0.09), transparent 34%),
        radial-gradient(circle at 50% 98%, rgba(99, 102, 241, 0.06), transparent 38%);
      transition: background 0.25s ease, color 0.25s ease;
    }

    @keyframes fadeUp {
      from { opacity: 0; transform: translateY(14px); }
      to { opacity: 1; transform: translateY(0); }
    }

    @keyframes pulseDot {
      0%, 100% { transform: scale(1); opacity: 1; }
      50% { transform: scale(1.32); opacity: 0.55; }
    }

    @keyframes spin { to { transform: rotate(360deg); } }

    @keyframes shimmer {
      from { transform: translateX(-100%); }
      to { transform: translateX(100%); }
    }

    @keyframes bounce {
      0%, 80%, 100% { transform: translateY(0); opacity: 0.4; }
      40% { transform: translateY(-4px); opacity: 1; }
    }

    .hidden { display: none !important; }

    /* ---- Buttons & Inputs ---- */
    .btn {
      position: relative;
      overflow: hidden;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 9px 15px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--border);
      background: var(--bg-soft);
      color: var(--text);
      font-size: 13px;
      font-weight: 600;
      font-family: inherit;
      cursor: pointer;
      transition: transform 0.18s ease, border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease;
    }
    .btn:hover:not(:disabled) {
      transform: translateY(-2px);
      border-color: var(--border-strong);
      box-shadow: 0 8px 20px rgba(0, 0, 0, 0.18);
    }
    .btn:active:not(:disabled) { transform: translateY(0) scale(0.98); }
    .btn:disabled { opacity: 0.55; cursor: not-allowed; }

    .btn-primary {
      background: linear-gradient(135deg, var(--primary), var(--primary-hover));
      border-color: rgba(16, 185, 129, 0.5);
      color: #fff;
      box-shadow: 0 8px 22px rgba(16, 185, 129, 0.28);
    }
    .btn-primary::after {
      content: "";
      position: absolute;
      inset: 0;
      background: linear-gradient(120deg, transparent, rgba(255,255,255,0.22), transparent);
      transform: translateX(-100%);
    }
    .btn-primary:hover:not(:disabled)::after { animation: shimmer 0.8s ease; }

    .btn-danger {
      background: var(--danger-bg);
      border-color: rgba(220, 38, 38, 0.4);
      color: var(--danger-text);
    }

    .input, .textarea, .select {
      width: 100%;
      border: 1px solid var(--border);
      background: var(--bg-input);
      color: var(--text);
      border-radius: var(--radius-sm);
      padding: 10px 13px;
      font-size: 13.5px;
      font-family: inherit;
      outline: none;
      transition: border-color 0.2s ease, box-shadow 0.2s ease;
    }
    .input::placeholder, .textarea::placeholder {
      color: var(--text-muted);
      opacity: 1;
    }
    .select option {
      background: var(--bg-card);
      color: var(--text);
    }
    .input:focus, .textarea:focus, .select:focus {
      border-color: var(--primary);
      box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.16);
    }
    .textarea { font-family: var(--mono); font-size: 12.5px; min-height: 120px; resize: vertical; }

    .field { margin-bottom: 13px; }
    .field label {
      display: block;
      font-size: 12.5px;
      font-weight: 600;
      color: var(--text-dim);
      margin-bottom: 6px;
    }

    .spinner {
      width: 14px;
      height: 14px;
      border: 2px solid rgba(255,255,255,0.35);
      border-top-color: #fff;
      border-radius: 50%;
      animation: spin 0.7s linear infinite;
    }

    /* ---- Boot / Split SaaS Auth View ---- */
    .auth-shell {
      min-height: 100vh;
      display: grid;
      place-items: center;
      padding: clamp(16px, 3vw, 32px);
    }

    .auth-card {
      width: 100%;
      max-width: 960px;
      display: grid;
      grid-template-columns: minmax(0, 1.02fr) minmax(0, 1fr);
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 26px;
      overflow: hidden;
      box-shadow: var(--shadow-lg);
      animation: fadeUp 0.4s ease;
    }

    .auth-brand-pane {
      position: relative;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      padding: 36px 34px;
      color: #f8fafc;
      background:
        radial-gradient(circle at 18% 18%, rgba(52, 211, 153, 0.38), transparent 46%),
        radial-gradient(circle at 86% 82%, rgba(56, 189, 248, 0.34), transparent 48%),
        linear-gradient(155deg, #064e3b 0%, #0f172a 58%, #0c4a6e 100%);
      overflow: hidden;
    }
    .auth-brand-pane::before {
      content: "";
      position: absolute;
      inset: 0;
      background-image:
        linear-gradient(rgba(255, 255, 255, 0.05) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255, 255, 255, 0.05) 1px, transparent 1px);
      background-size: 28px 28px;
      mask-image: radial-gradient(circle at 40% 35%, #000 10%, transparent 78%);
      -webkit-mask-image: radial-gradient(circle at 40% 35%, #000 10%, transparent 78%);
      pointer-events: none;
    }
    .auth-brand-pane > * { position: relative; z-index: 1; }

    .auth-brand-mark {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 26px;
    }
    .auth-brand-name { font-size: 16px; font-weight: 800; letter-spacing: -0.01em; color: #fff; }
    .auth-brand-sub { font-size: 12px; color: rgba(226, 232, 240, 0.78); }

    .auth-hero-title {
      font-size: clamp(24px, 2.8vw, 31px);
      font-weight: 800;
      line-height: 1.18;
      letter-spacing: -0.025em;
      color: #fff;
      margin-bottom: 10px;
    }
    .auth-hero-copy {
      font-size: 13.5px;
      line-height: 1.55;
      color: rgba(226, 232, 240, 0.85);
      margin-bottom: 22px;
      max-width: 38ch;
    }

    .auth-form-pane {
      padding: 32px 34px 28px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      background: var(--bg-card);
    }

    .auth-top {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 18px;
    }

    .logo {
      width: 44px;
      height: 44px;
      border-radius: 13px;
      background: linear-gradient(135deg, #10b981, #0ea5e9);
      display: grid;
      place-items: center;
      color: #fff;
      font-weight: 800;
      font-size: 17px;
      box-shadow: 0 8px 24px rgba(16, 185, 129, 0.35);
      flex-shrink: 0;
    }

    .auth-card h1 {
      font-size: 22px;
      font-weight: 800;
      letter-spacing: -0.02em;
      color: var(--text);
    }
    .auth-sub {
      font-size: 13px;
      color: var(--text-muted);
      margin-top: 3px;
    }

    .pw-wrap { position: relative; }
    .pw-wrap .input { padding-right: 62px; }
    .pw-toggle {
      position: absolute;
      right: 8px;
      top: 50%;
      transform: translateY(-50%);
      border: none;
      background: transparent;
      color: var(--text-muted);
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      padding: 5px 8px;
      border-radius: 7px;
    }
    .pw-toggle:hover { background: var(--bg-soft); color: var(--text); }

    /* Soften browser autofill highlight so inputs match theme */
    .input:-webkit-autofill,
    .input:-webkit-autofill:hover,
    .input:-webkit-autofill:focus {
      -webkit-box-shadow: 0 0 0 40px var(--bg-input) inset !important;
      -webkit-text-fill-color: var(--text) !important;
      caret-color: var(--text);
    }

    .captcha-row {
      display: flex;
      align-items: center;
      gap: 10px;
      background: #ffffff;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 6px 8px;
      margin-bottom: 8px;
    }
    .captcha-row img {
      height: 44px;
      flex: 1;
      object-fit: contain;
    }

    .alert-err {
      background: var(--danger-bg);
      border: 1px solid rgba(220, 38, 38, 0.45);
      color: var(--danger-text);
      padding: 10px 12px;
      border-radius: 11px;
      font-size: 12.5px;
      font-weight: 500;
      margin-bottom: 12px;
    }

    .alert-info {
      background: var(--info-bg);
      border: 1px solid rgba(14, 165, 233, 0.45);
      color: var(--info-text);
      padding: 10px 12px;
      border-radius: 11px;
      font-size: 12.5px;
      font-weight: 500;
      margin-bottom: 12px;
    }

    .role-preview {
      padding: 16px 17px;
      border-radius: 16px;
      border: 1px solid rgba(255, 255, 255, 0.16);
      background: rgba(255, 255, 255, 0.08);
      backdrop-filter: blur(12px);
      -webkit-backdrop-filter: blur(12px);
      animation: fadeUp 0.25s ease;
    }
    .role-preview-title {
      font-size: 11.5px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: #6ee7b7;
      margin-bottom: 6px;
    }
    .role-preview-desc {
      font-size: 12.5px;
      color: rgba(241, 245, 249, 0.9);
      margin-bottom: 11px;
      line-height: 1.48;
    }
    .role-preview-tags {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .role-preview-tag {
      font-size: 11px;
      font-weight: 600;
      padding: 4px 9px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.12);
      border: 1px solid rgba(255, 255, 255, 0.16);
      color: #f8fafc;
    }

    .auth-trust {
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
      margin-top: 24px;
      padding-top: 16px;
      border-top: 1px solid rgba(255, 255, 255, 0.14);
      font-size: 12px;
      color: rgba(226, 232, 240, 0.85);
      font-weight: 600;
    }
    .auth-trust span { display: inline-flex; align-items: center; gap: 6px; }
    .auth-trust i {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: #34d399;
      display: inline-block;
    }

    .auth-foot {
      text-align: center;
      font-size: 11.5px;
      color: var(--text-muted);
      margin-top: 14px;
    }

    .auth-card .select {
      appearance: none;
      -webkit-appearance: none;
      padding-right: 36px;
      background-image: linear-gradient(45deg, transparent 50%, var(--text-muted) 50%), linear-gradient(135deg, var(--text-muted) 50%, transparent 50%);
      background-position: calc(100% - 17px) calc(50% - 2px), calc(100% - 12px) calc(50% - 2px);
      background-size: 5px 5px, 5px 5px;
      background-repeat: no-repeat;
      font-weight: 600;
    }

    @media (max-width: 900px) {
      .auth-card { grid-template-columns: 1fr; max-width: 480px; }
      .auth-brand-pane { padding: 24px 22px; }
      .auth-hero-title { font-size: 22px; }
      .auth-hero-copy { margin-bottom: 14px; }
      .auth-trust { margin-top: 16px; padding-top: 12px; gap: 10px; font-size: 11px; }
      .auth-form-pane { padding: 24px 22px; }
    }

    /* ---- Authenticated Workspace ---- */
    .app-shell {
      max-width: 1400px;
      margin: 0 auto;
      padding: 0 clamp(12px, 2.6vw, 28px) 48px;
    }

    .topbar-wrap {
      position: sticky;
      top: 0;
      z-index: 45;
      padding: 12px 0 10px;
      background: linear-gradient(180deg, var(--bg) 72%, transparent);
    }

    .topbar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 11px 18px;
      background: var(--bg-elev);
      backdrop-filter: blur(18px);
      -webkit-backdrop-filter: blur(18px);
      border: 1px solid var(--border);
      border-radius: 16px;
      box-shadow: var(--shadow);
      animation: fadeUp 0.32s ease;
    }

    .brand { display: flex; align-items: center; gap: 11px; }
    .brand h2 { font-size: 16px; font-weight: 700; letter-spacing: -0.01em; }
    .brand span { font-size: 12px; color: var(--text-dim); }

    .top-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }

    .pill {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 6px 12px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--bg-soft);
      font-size: 12px;
      font-weight: 600;
      color: var(--text-dim);
    }
    .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--text-muted); }
    .dot.ok { background: var(--primary); box-shadow: 0 0 10px var(--primary); animation: pulseDot 2s infinite; }
    .dot.bad { background: var(--danger); }

    .nav-tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin: 18px 0 16px;
    }
    .nav-tab {
      padding: 9px 17px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--bg-card);
      color: var(--text-dim);
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.2s ease;
    }
    .nav-tab:hover { border-color: var(--border-strong); color: var(--text); transform: translateY(-1px); }
    .nav-tab.active {
      background: linear-gradient(135deg, var(--primary), var(--primary-hover));
      border-color: transparent;
      color: #fff;
      box-shadow: 0 6px 18px rgba(16, 185, 129, 0.3);
    }

    .card {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px;
      box-shadow: var(--shadow);
      animation: fadeUp 0.35s ease;
    }

    /* ---- Chat View ---- */
    .chat-card {
      display: flex;
      flex-direction: column;
      height: min(74vh, 690px);
      min-height: 460px;
      padding: 0;
      overflow: hidden;
    }

    .chat-head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 15px 20px;
      border-bottom: 1px solid var(--border);
    }

    .chat-messages {
      flex: 1;
      overflow-y: auto;
      padding: 20px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }

    .msg {
      max-width: 88%;
      padding: 13px 16px;
      border-radius: 16px;
      animation: fadeUp 0.25s ease;
      font-size: 13.5px;
    }
    .msg-user {
      align-self: flex-end;
      background: linear-gradient(135deg, var(--primary), var(--primary-hover));
      color: #fff;
      border-bottom-right-radius: 4px;
      box-shadow: 0 8px 20px rgba(16, 185, 129, 0.24);
    }
    .msg-bot {
      align-self: flex-start;
      width: 100%;
      max-width: 860px;
      background: var(--bg-soft);
      border: 1px solid var(--border);
      border-bottom-left-radius: 4px;
    }
    .msg-meta {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      margin-top: 8px;
      font-size: 11px;
      color: var(--text-muted);
    }

    .typing {
      display: inline-flex;
      gap: 5px;
      padding: 4px 2px;
    }
    .typing span {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: var(--primary);
      animation: bounce 1.2s infinite ease-in-out;
    }
    .typing span:nth-child(2) { animation-delay: 0.16s; }
    .typing span:nth-child(3) { animation-delay: 0.32s; }

    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
      padding: 0 20px 12px;
    }
    .chip {
      padding: 6px 12px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--bg-soft);
      color: var(--text-dim);
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.18s ease;
    }
    .chip:hover {
      border-color: var(--primary);
      color: var(--text);
      transform: translateY(-2px);
    }

    .chat-composer {
      display: flex;
      gap: 10px;
      padding: 14px 18px;
      border-top: 1px solid var(--border);
      background: var(--bg-elev);
    }

    /* ---- Structured Data Rendering inside Chat & Actions ---- */
    .kv-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
      gap: 11px;
      margin-top: 12px;
    }
    .kv-card {
      position: relative;
      overflow: hidden;
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 13px;
      padding: 13px 15px;
      box-shadow: var(--shadow-sm);
      transition: transform 0.18s ease, border-color 0.2s ease, box-shadow 0.2s ease;
    }
    .kv-card:hover {
      transform: translateY(-2px);
      border-color: var(--border-strong);
      box-shadow: 0 10px 22px rgba(15, 23, 42, 0.08);
    }
    .kv-card::before {
      content: "";
      position: absolute;
      left: 0; top: 0; bottom: 0;
      width: 3px;
      background: linear-gradient(180deg, var(--primary), var(--accent));
      opacity: 0.78;
    }
    .kv-card.wide {
      grid-column: 1 / -1;
    }
    .kv-k {
      font-size: 10.5px;
      text-transform: uppercase;
      letter-spacing: 0.055em;
      color: var(--text-muted);
      font-weight: 700;
    }
    .kv-v {
      font-size: 16.5px;
      font-weight: 800;
      margin-top: 4px;
      color: var(--text);
      line-height: 1.3;
      word-break: break-word;
    }
    .kv-v.money { color: var(--primary); }
    .kv-v.prose {
      font-size: 13.5px;
      font-weight: 500;
      color: var(--text-dim);
      line-height: 1.65;
      white-space: pre-wrap;
    }

    .bool-strip {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 12px;
    }
    .bool-chip {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 6px 12px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--bg-card);
      font-size: 12px;
      font-weight: 600;
      color: var(--text-dim);
      box-shadow: var(--shadow-sm);
    }
    .bool-chip .dot-sm {
      width: 7px;
      height: 7px;
      border-radius: 50%;
    }
    .bool-chip.is-yes { border-color: rgba(16, 185, 129, 0.35); background: rgba(16, 185, 129, 0.07); color: #065f46; }
    .bool-chip.is-yes .dot-sm { background: #10b981; }
    .bool-chip.is-no { border-color: rgba(217, 119, 6, 0.3); background: rgba(245, 158, 11, 0.08); color: #92400e; }
    .bool-chip.is-no .dot-sm { background: #f59e0b; }
    html[data-theme="dark"] .bool-chip.is-yes { background: rgba(16, 185, 129, 0.16); color: #a7f3d0; }
    html[data-theme="dark"] .bool-chip.is-no { background: rgba(245, 158, 11, 0.16); color: #fde68a; }

    .steps-card {
      margin-top: 12px;
      padding: 15px 17px;
      border-radius: 13px;
      border: 1px solid var(--border);
      border-left: 3px solid var(--primary);
      background: var(--bg-card);
      box-shadow: var(--shadow-sm);
    }
    .steps-list {
      list-style: none;
      display: grid;
      gap: 8px;
      margin-top: 10px;
    }
    .steps-list li {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      font-size: 13px;
      color: var(--text-dim);
      line-height: 1.5;
    }
    .step-num {
      flex-shrink: 0;
      width: 22px;
      height: 22px;
      border-radius: 50%;
      display: grid;
      place-items: center;
      font-size: 11px;
      font-weight: 800;
      color: var(--primary);
      background: var(--primary-soft);
      margin-top: 1px;
    }

    .meta-footer {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 12px;
      padding-top: 10px;
      border-top: 1px dashed var(--border);
    }
    .meta-chip {
      font-size: 11.5px;
      color: var(--text-muted);
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 4px 10px;
    }

    .section-group {
      margin-top: 14px;
      padding: 18px;
      border-radius: 16px;
      border: 1px solid var(--border);
      background: var(--bg-soft);
    }
    .section-group-head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 12px;
    }
    .section-group-title {
      font-size: 14.5px;
      font-weight: 800;
      letter-spacing: -0.01em;
      color: var(--text);
    }
    .status-pill {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 11.5px;
      font-weight: 700;
    }
    .status-yes { background: rgba(16, 185, 129, 0.16); color: #065f46; }
    .status-no { background: rgba(245, 158, 11, 0.18); color: #92400e; }
    html[data-theme="dark"] .status-yes { background: rgba(16, 185, 129, 0.24); color: #a7f3d0; }
    html[data-theme="dark"] .status-no { background: rgba(245, 158, 11, 0.24); color: #fde68a; }

    .table-toolbar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 10px;
    }
    .table-filter-group {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 7px;
    }
    .table-search {
      min-width: 210px;
      max-width: 290px;
      padding: 7px 12px;
      font-size: 12.5px;
    }

    .table-wrap {
      margin-top: 8px;
      overflow-x: auto;
      border: 1px solid var(--border);
      border-radius: 13px;
      background: var(--bg-card);
      box-shadow: var(--shadow-sm);
    }
    table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
    th, td {
      text-align: left;
      padding: 10px 12px;
      border-bottom: 1px solid var(--border);
      white-space: nowrap;
      max-width: 240px;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    tbody tr:nth-child(even) td { background: rgba(148, 163, 184, 0.04); }
    tbody tr:hover td { background: var(--primary-soft); }
    th {
      font-size: 10.5px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-dim);
      font-weight: 700;
      background: var(--bg-soft);
      position: sticky;
      top: 0;
      z-index: 2;
    }
    tr:last-child td { border-bottom: none; }

    /* ---- Overview Hero & Grid ---- */
    .overview-hero {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      margin-bottom: 18px;
      padding: 22px 24px;
      border-radius: var(--radius);
      border: 1px solid rgba(5, 150, 105, 0.25);
      background: linear-gradient(135deg, rgba(5, 150, 105, 0.12), rgba(2, 132, 199, 0.08));
      box-shadow: var(--shadow);
      animation: fadeUp 0.35s ease;
    }
    .overview-hero h3 { font-size: 20px; font-weight: 800; letter-spacing: -0.02em; }
    .overview-hero p { font-size: 13px; color: var(--text-dim); margin-top: 3px; }

    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }
    .kpi-card {
      position: relative;
      overflow: hidden;
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px;
      box-shadow: var(--shadow);
      transition: transform 0.2s ease, border-color 0.2s ease;
    }
    .kpi-card::after {
      content: "";
      position: absolute;
      inset: 0 0 auto 0;
      height: 3px;
      background: linear-gradient(90deg, var(--primary), var(--accent));
    }
    .kpi-card:hover { transform: translateY(-4px); border-color: var(--border-strong); }
    .kpi-label { font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.055em; color: var(--text-muted); font-weight: 700; }
    .kpi-value { font-size: clamp(24px, 3vw, 32px); font-weight: 800; margin-top: 6px; letter-spacing: -0.02em; }
    .kpi-sub { font-size: 12px; color: var(--text-dim); margin-top: 3px; }

    /* ---- Tools Explorer (Sticky Sidebar + Polished Right Panel) ---- */
    .tools-grid {
      display: grid;
      grid-template-columns: minmax(270px, 330px) minmax(0, 1fr);
      gap: 18px;
      align-items: start;
    }
    .tools-sidebar {
      position: sticky;
      top: 90px;
      display: flex;
      flex-direction: column;
      max-height: calc(100vh - 110px);
      padding: 16px;
    }
    .tool-list {
      flex: 1;
      min-height: 180px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 7px;
      margin-top: 12px;
      padding-right: 4px;
    }
    .tool-item {
      width: 100%;
      text-align: left;
      padding: 10px 12px;
      border-radius: 12px;
      border: 1px solid var(--border);
      background: var(--bg-soft);
      color: var(--text);
      cursor: pointer;
      transition: transform 0.16s ease, border-color 0.2s ease, background 0.2s ease;
    }
    .tool-item:hover { transform: translateX(3px); border-color: var(--border-strong); background: var(--bg-card); }
    .tool-item.active {
      border-color: var(--primary);
      background: linear-gradient(135deg, rgba(5, 150, 105, 0.13), rgba(2, 132, 199, 0.08));
      box-shadow: 0 4px 12px rgba(5, 150, 105, 0.12);
    }

    .action-panel-head {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 16px;
      padding-bottom: 14px;
      border-bottom: 1px solid var(--border);
    }
    .action-meta-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 7px;
      margin-top: 6px;
    }

    .skeleton-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 12px;
      margin-top: 10px;
    }
    .skeleton-box {
      height: 76px;
      border-radius: 13px;
      background: linear-gradient(90deg, var(--bg-soft) 25%, rgba(148, 163, 184, 0.18) 50%, var(--bg-soft) 75%);
      background-size: 200% 100%;
      animation: skel 1.25s infinite linear;
    }
    @keyframes skel {
      from { background-position: 200% 0; }
      to { background-position: -200% 0; }
    }

    .tag {
      display: inline-block;
      font-size: 10.5px;
      font-weight: 700;
      padding: 2px 7px;
      border-radius: 6px;
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }
    .tag-read { background: rgba(14, 165, 233, 0.14); color: #0369a1; }
    .tag-write { background: rgba(245, 158, 11, 0.16); color: #92400e; }
    .tag-delete { background: rgba(239, 68, 68, 0.14); color: #991b1b; }
    .tag-cat { background: rgba(99, 102, 241, 0.14); color: #3730a3; }

    html[data-theme="dark"] .tag-read { background: rgba(56, 189, 248, 0.18); color: #bae6fd; }
    html[data-theme="dark"] .tag-write { background: rgba(251, 191, 36, 0.18); color: #fde68a; }
    html[data-theme="dark"] .tag-delete { background: rgba(248, 113, 113, 0.2); color: #fecaca; }
    html[data-theme="dark"] .tag-cat { background: rgba(129, 140, 248, 0.2); color: #e0e7ff; }

    .output-pre {
      margin-top: 12px;
      padding: 14px;
      border-radius: 12px;
      border: 1px solid var(--border);
      background: var(--output-bg);
      color: var(--output-text);
      font-family: var(--mono);
      font-size: 12px;
      max-height: 360px;
      overflow: auto;
      white-space: pre-wrap;
      word-break: break-word;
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
      font-size: 13px;
      font-weight: 600;
      box-shadow: 0 12px 30px rgba(0,0,0,0.4);
      opacity: 0;
      transform: translateY(16px);
      pointer-events: none;
      transition: all 0.25s ease;
    }
    .toast.show { opacity: 1; transform: translateY(0); }

    @media (max-width: 960px) {
      .tools-grid { grid-template-columns: 1fr; }
      .tools-sidebar { position: static; max-height: 360px; }
      .chat-card { height: calc(100vh - 200px); }
    }
    @media (max-width: 600px) {
      .auth-card { padding: 20px; }
      .topbar-wrap { position: static; }
      .msg { max-width: 96%; }
      .chat-composer { flex-direction: column; }
      .table-search { min-width: 100%; max-width: none; }
    }

    @media print {
      body { background: #fff !important; color: #0f172a !important; }
      .topbar-wrap, .nav-tabs, .tools-sidebar, .table-toolbar, #btn-run-tool, #btn-dl-csv, #btn-dl-pdf, #btn-toggle-advanced, #btn-toggle-raw, #tool-advanced, #tool-output, .toast {
        display: none !important;
      }
      .app-shell { max-width: 100%; padding: 0; }
      .tools-grid { display: block !important; }
      .card { box-shadow: none !important; border: 1px solid #cbd5e1 !important; }
      .table-wrap { overflow: visible !important; }
      table { font-size: 11px !important; }
      th, td { white-space: normal !important; max-width: none !important; }
    }
  </style>
</head>
<body>
  <!-- Sign-In Screen (Split SaaS Layout) -->
  <main id="view-auth" class="auth-shell">
    <div class="auth-card">
      <!-- Left Showcase & Live Role Access Panel -->
      <aside class="auth-brand-pane">
        <div>
          <div class="auth-brand-mark">
            <div class="logo">OM</div>
            <div>
              <div class="auth-brand-name">Oshitech ERP</div>
              <div class="auth-brand-sub">Unified Workspace &amp; Assistant</div>
            </div>
          </div>
          <h2 class="auth-hero-title">One secure workspace for every role.</h2>
          <p class="auth-hero-copy">Choose your account type to preview your essential modules, live reports, and role-scoped assistant before signing in.</p>

          <div id="role-preview" class="role-preview">
            <div id="role-preview-title" class="role-preview-title">Automatic Workspace Detection</div>
            <div id="role-preview-desc" class="role-preview-desc">Sign in with any authorized account — your essential dashboard loads automatically based on your role.</div>
            <div id="role-preview-tags" class="role-preview-tags"></div>
          </div>
        </div>

        <div class="auth-trust">
          <span><i></i>Role-Based Access</span>
          <span><i></i>Live Reports &amp; Exports</span>
          <span><i></i>Protected Sign-In</span>
        </div>
      </aside>

      <!-- Right Clean Sign-In Form -->
      <div class="auth-form-pane">
        <div class="auth-top">
          <div>
            <h1>Sign in to Oshitech</h1>
            <p class="auth-sub">Enter your authorized account credentials below.</p>
          </div>
          <button id="btn-theme-auth" class="btn" type="button" style="padding:7px 11px; flex-shrink:0;">🌙 Dark</button>
        </div>

        <div id="auth-error" class="alert-err hidden"></div>
        <div id="auth-info" class="alert-info hidden"></div>

        <!-- Step 1: Account Type + Credentials + Captcha + Turnstile -->
        <form id="form-login">
          <div class="field">
            <label for="login-role">Sign In As</label>
            <select id="login-role" class="select">
              <option value="">Auto-detect (Any Account)</option>
              <option value="stre_admin">Talent Exam Admin</option>
              <option value="school_admin">School Admin</option>
              <option value="super_admin">Platform Admin</option>
              <option value="accountant">Accountant</option>
              <option value="teacher">Teacher</option>
              <option value="exam_controller">Exam Controller</option>
              <option value="student">Student</option>
              <option value="parent">Parent / Guardian</option>
            </select>
          </div>
          <div class="field">
            <label for="login-email">Email Address</label>
            <input id="login-email" class="input" type="email" autocomplete="username" placeholder="you@oshitech.in" required />
          </div>
          <div class="field">
            <label for="login-password">Password</label>
            <div class="pw-wrap">
              <input id="login-password" class="input" type="password" autocomplete="current-password" placeholder="Enter your password" required />
              <button id="btn-toggle-pw" class="pw-toggle" type="button" aria-label="Show password">Show</button>
            </div>
          </div>
          <div class="field">
            <label for="login-captcha">Security Code</label>
            <div class="captcha-row">
              <img id="captcha-img" alt="Security verification image" />
              <button id="btn-captcha-reload" class="btn" type="button" style="padding:6px 10px;">↻ New</button>
            </div>
            <input id="login-captcha" class="input" type="text" autocomplete="off" placeholder="Type the characters shown above" required />
          </div>
          <div id="turnstile-container" class="field" style="display:flex; justify-content:center;"></div>
          <button id="btn-login-submit" class="btn btn-primary" type="submit" style="width:100%; padding:12px; font-size:14px;">
            Sign In Securely
          </button>
        </form>

        <!-- Step 2: Admin Email OTP Verification (shown when required) -->
        <form id="form-otp" class="hidden">
          <div class="field">
            <label for="otp-code">Verification Code (6 Digits)</label>
            <input id="otp-code" class="input" type="text" inputmode="numeric" maxlength="6" placeholder="000000" required />
          </div>
          <button id="btn-otp-submit" class="btn btn-primary" type="submit" style="width:100%; padding:12px;">
            Verify &amp; Continue
          </button>
          <div style="display:flex; gap:8px; margin-top:10px;">
            <button id="btn-otp-resend" class="btn" type="button" style="flex:1;">Resend Code</button>
            <button id="btn-otp-back" class="btn" type="button" style="flex:1;">Back to Sign In</button>
          </div>
        </form>

        <p class="auth-foot">Oshitech Education ERP · Protected Workspace</p>
      </div>
    </div>
  </main>

  <!-- Authenticated Workspace -->
  <div id="view-app" class="app-shell hidden">
    <div class="topbar-wrap">
      <header class="topbar">
        <div class="brand">
          <div class="logo" style="width:38px; height:38px; font-size:15px;">OM</div>
          <div>
            <h2>Oshitech Workspace</h2>
            <span id="user-subtitle">Signed in</span>
          </div>
        </div>
        <div class="top-actions">
          <span id="pill-role" class="pill"><span class="dot ok"></span><span id="role-label">User</span></span>
          <span id="pill-services" class="pill"><span id="dot-core" class="dot"></span><span id="core-label">Checking...</span></span>
          <button id="btn-theme-app" class="btn" type="button">🌙 Dark</button>
          <button id="btn-logout" class="btn btn-danger" type="button">Sign Out</button>
        </div>
      </header>
    </div>

    <nav class="nav-tabs" aria-label="Workspace navigation">
      <button class="nav-tab active" data-tab="chat" type="button">Assistant Chat</button>
      <button class="nav-tab" data-tab="overview" type="button">Overview</button>
      <button class="nav-tab" data-tab="tools" type="button">Actions</button>
    </nav>

    <!-- Tab 1: Built-in AI Assistant Chat -->
    <section id="tab-chat" class="card chat-card">
      <div class="chat-head">
        <div>
          <h3 style="font-size:15px; font-weight:700;">Oshitech ERP Assistant</h3>
          <p style="font-size:12px; color:var(--text-dim);">Ask about your workspace data in plain English — results are strictly scoped to your account role.</p>
        </div>
        <button id="btn-clear-chat" class="btn" type="button" style="padding:6px 12px;">Clear Chat</button>
      </div>

      <div id="chat-messages" class="chat-messages"></div>

      <div id="chat-chips" class="chips"></div>

      <form id="form-chat" class="chat-composer">
        <input id="input-chat" class="input" type="text" placeholder="Ask anything about students, fees, attendance, exams, notices, or reports..." autocomplete="off" />
        <button id="btn-send-chat" class="btn btn-primary" type="submit" style="min-width:110px;">Send</button>
      </form>
    </section>

    <!-- Tab 2: Overview & Service Status -->
    <section id="tab-overview" class="hidden">
      <div class="overview-hero">
        <div>
          <h3 id="overview-welcome">Welcome back</h3>
          <p id="overview-subtitle">Live snapshot of your authorized workspace metrics and operational status.</p>
        </div>
        <div style="display:flex; flex-wrap:wrap; gap:8px;">
          <button id="btn-jump-chat" class="btn" type="button">Open Assistant Chat</button>
          <button id="btn-jump-actions" class="btn btn-primary" type="button">Browse Actions</button>
        </div>
      </div>
      <div id="overview-kpis" class="kpi-grid"></div>
      <div class="card">
        <div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:10px; margin-bottom:14px;">
          <div>
            <h3 style="font-size:16px; font-weight:700;">System &amp; Session Status</h3>
            <p style="font-size:12.5px; color:var(--text-dim);">Live operational health for your authorized workspace.</p>
          </div>
          <button id="btn-refresh-overview" class="btn" type="button">↻ Refresh</button>
        </div>
        <div id="status-grid" class="kv-grid"></div>
      </div>
    </section>

    <!-- Tab 3: Workspace Console (Clean Tool Explorer) -->
    <section id="tab-tools" class="hidden">
      <div class="tools-grid">
        <div class="card tools-sidebar">
          <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:10px;">
            <h3 style="font-size:15px; font-weight:800;">Actions</h3>
            <span id="tools-count" class="pill">0</span>
          </div>
          <input id="tools-search" class="input" type="search" placeholder="Search actions..." style="margin-bottom:9px;" />
          <select id="tools-category" class="select">
            <option value="All">All Categories</option>
          </select>
          <div id="tool-list" class="tool-list"></div>
        </div>

        <div class="card">
          <div class="action-panel-head">
            <div>
              <h3 id="tool-title" style="font-size:20px; font-weight:800; letter-spacing:-0.015em;">Select an action</h3>
              <p id="tool-meta" style="font-size:12.5px; color:var(--text-dim); margin-top:4px;">Click any action on the left to view live data instantly.</p>
            </div>
            <div style="display:flex; flex-wrap:wrap; gap:8px;">
              <button id="btn-dl-csv" class="btn hidden" type="button">⬇ CSV</button>
              <button id="btn-dl-pdf" class="btn hidden" type="button">⬇ PDF</button>
              <button id="btn-run-tool" class="btn btn-primary" type="button" disabled>↻ Refresh</button>
              <button id="btn-toggle-advanced" class="btn hidden" type="button">Filters / Options</button>
              <button id="btn-toggle-raw" class="btn hidden" type="button">Details</button>
            </div>
          </div>

          <div id="tool-advanced" class="hidden" style="margin-bottom:14px; padding:12px; border:1px solid var(--border); border-radius:12px; background:var(--bg-soft);">
            <div class="field" style="margin-bottom:8px;">
              <label for="tool-args">Optional Input Parameters</label>
              <textarea id="tool-args" class="textarea" spellcheck="false" style="min-height:84px;">{}</textarea>
            </div>
            <div style="display:flex; gap:8px;">
              <button id="btn-apply-args" class="btn btn-primary" type="button">Apply &amp; Run</button>
              <button id="btn-copy-tool" class="btn" type="button">Copy Data</button>
            </div>
          </div>

          <div id="tool-visual" style="min-height:180px;">
            <div style="padding:36px 18px; text-align:center; color:var(--text-muted); font-size:13.5px;">
              Select any action on the left to see formatted results right here.
            </div>
          </div>

          <pre id="tool-output" class="output-pre hidden">No output yet.</pre>
        </div>
      </div>
    </section>
  </div>

  <div id="toast" class="toast"></div>

  <script>
    (function () {
      const state = {
        user: null,
        captchaId: "",
        challengeId: "",
        turnstileSiteKey: "",
        turnstileToken: "",
        turnstileWidgetId: null,
        tools: [],
        selectedTool: null,
        lastToolOutput: "",
        lastActionPayload: null,
      };

      const el = (id) => document.getElementById(id);

      function getCookie(name) {
        const m = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)"));
        return m ? decodeURIComponent(m[1]) : "";
      }

      function toast(msg) {
        const t = el("toast");
        t.textContent = msg;
        t.classList.add("show");
        clearTimeout(toast._timer);
        toast._timer = setTimeout(() => t.classList.remove("show"), 2600);
      }

      function showAuthError(msg) {
        const box = el("auth-error");
        box.textContent = msg;
        box.classList.toggle("hidden", !msg);
      }

      function showAuthInfo(msg) {
        const box = el("auth-info");
        box.textContent = msg;
        box.classList.toggle("hidden", !msg);
      }

      async function api(path, options) {
        const opts = Object.assign({ method: "GET", credentials: "same-origin", cache: "no-store" }, options || {});
        const headers = Object.assign({ Accept: "application/json" }, opts.headers || {});
        if (opts.body !== undefined) {
          headers["Content-Type"] = "application/json";
          opts.body = typeof opts.body === "string" ? opts.body : JSON.stringify(opts.body);
        }
        if (opts.method && opts.method !== "GET" && opts.method !== "HEAD") {
          const csrf = getCookie("osh_mcp_csrf");
          if (csrf) headers["X-CSRFToken"] = csrf;
        }
        opts.headers = headers;
        const res = await fetch(path, opts);
        let data = {};
        try { data = await res.json(); } catch (_) {}
        return { ok: res.ok, status: res.status, data };
      }

      function formatRole(role) {
        return String(role || "user").replace(/_/g, " ").replace(/\\b\\w/g, (c) => c.toUpperCase());
      }

      function syncThemeButtons() {
        const isDark = document.documentElement.getAttribute("data-theme") === "dark";
        const label = isDark ? "☀️ Light" : "🌙 Dark";
        el("btn-theme-auth").textContent = label;
        el("btn-theme-app").textContent = label;
      }

      function toggleTheme() {
        const html = document.documentElement;
        const next = html.getAttribute("data-theme") === "dark" ? "light" : "dark";
        html.setAttribute("data-theme", next);
        syncThemeButtons();
        // Re-render Turnstile in matching theme if currently visible on sign-in screen
        if (window.turnstile && state.turnstileSiteKey && !el("view-auth").classList.contains("hidden")) {
          try {
            if (state.turnstileWidgetId !== null) window.turnstile.remove(state.turnstileWidgetId);
          } catch (_) {}
          state.turnstileWidgetId = null;
          state.turnstileToken = "";
          mountTurnstile(state.turnstileSiteKey);
        }
      }

      // ---- Turnstile Widget ----
      function mountTurnstile(siteKey) {
        if (!siteKey) return;
        const container = el("turnstile-container");
        function renderWidget() {
          if (!window.turnstile || state.turnstileWidgetId !== null) return;
          state.turnstileWidgetId = window.turnstile.render(container, {
            sitekey: siteKey,
            theme: document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark",
            callback: (tok) => { state.turnstileToken = tok; },
            "expired-callback": () => { state.turnstileToken = ""; },
            "error-callback": () => { state.turnstileToken = ""; },
          });
        }
        if (window.turnstile) {
          renderWidget();
          return;
        }
        const s = document.createElement("script");
        s.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
        s.async = true;
        s.defer = true;
        s.onload = renderWidget;
        document.head.appendChild(s);
      }

      function resetTurnstile() {
        state.turnstileToken = "";
        if (window.turnstile && state.turnstileWidgetId !== null) {
          try { window.turnstile.reset(state.turnstileWidgetId); } catch (_) {}
        }
      }

      async function loadCaptcha() {
        const r = await api("/ui/api/auth/captcha");
        if (r.ok && r.data.svg) {
          state.captchaId = r.data.id || "";
          el("captcha-img").src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(r.data.svg);
        } else {
          showAuthError(r.data.detail || "Unable to load security code.");
        }
      }

      function showSignInView() {
        el("view-app").classList.add("hidden");
        el("view-auth").classList.remove("hidden");
        el("form-login").classList.remove("hidden");
        el("form-otp").classList.add("hidden");
        state.challengeId = "";
        showAuthInfo("");
        loadCaptcha();
        if (state.turnstileSiteKey) mountTurnstile(state.turnstileSiteKey);
      }

      function renderChatChips(suggestions) {
        const box = el("chat-chips");
        box.textContent = "";
        (suggestions || ["My profile", "Public overview"]).forEach((text) => {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "chip";
          btn.textContent = text;
          btn.addEventListener("click", () => sendChat(text));
          box.appendChild(btn);
        });
      }

      function showWorkspaceView(user, extra) {
        state.user = user;
        state.suggestions = (extra && extra.suggestions) || [];
        state.overviewAction = (extra && extra.overview_action) || null;
        el("view-auth").classList.add("hidden");
        el("view-app").classList.remove("hidden");
        const fullName = ((user.first_name || "") + " " + (user.last_name || "")).trim() || user.email;
        el("user-subtitle").textContent = fullName + " · " + user.email;
        el("role-label").textContent = formatRole(user.role);
        el("overview-welcome").textContent = "Welcome back, " + fullName;
        el("overview-subtitle").textContent = formatRole(user.role) + " · Live snapshot of your authorized workspace.";
        renderChatChips(state.suggestions);

        if (el("chat-messages").children.length === 0) {
          addBotMessage(
            "Welcome back, " + fullName + ". Ask me anything about your authorized workspace data using the quick buttons below or by typing a question.",
          );
        }
        loadStatus();
        loadTools();
      }

      // ---- Smart Premium Visual Rendering (strictly XSS-safe, hides raw UUIDs & internal paths) ----
      function formatLabel(key) {
        return String(key || "")
          .replace(/_/g, " ")
          .replace(/\\bstre\\b/gi, "STRE")
          .replace(/\\bqr\\b/gi, "QR")
          .replace(/\\bid\\b/gi, "ID")
          .replace(/\\b\\w/g, (c) => c.toUpperCase());
      }

      function isHiddenIdKey(key, val) {
        const k = String(key || "").toLowerCase();
        if (k === "id" || k.endsWith("_id") || k === "label" || k === "profile_photo" || k === "attachment") return true;
        if (typeof val === "string" && val.startsWith("/api/")) return true;
        return false;
      }

      function parseCsvToRows(text) {
        const lines = [];
        let row = [];
        let cur = "";
        let inQuotes = false;
        for (let i = 0; i < text.length; i++) {
          const ch = text[i];
          const next = text[i + 1];
          if (ch === '"') {
            if (inQuotes && next === '"') { cur += '"'; i++; }
            else inQuotes = !inQuotes;
          } else if (ch === "," && !inQuotes) {
            row.push(cur); cur = "";
          } else if ((ch === "\\n" || ch === "\\r") && !inQuotes) {
            if (ch === "\\r" && next === "\\n") i++;
            row.push(cur); cur = "";
            if (row.some((c) => c.trim() !== "")) lines.push(row);
            row = [];
          } else {
            cur += ch;
          }
        }
        row.push(cur);
        if (row.some((c) => c.trim() !== "")) lines.push(row);
        if (lines.length < 2) return null;
        const headers = lines[0];
        return lines.slice(1).map((cols) => {
          const obj = {};
          headers.forEach((h, idx) => { obj[h || ("Col " + (idx + 1))] = cols[idx] ?? ""; });
          return obj;
        });
      }

      const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

      function formatHumanDateTime(raw) {
        if (typeof raw !== "string") return null;
        // Full ISO datetime: 2026-11-24T08:30:21.579893+05:30
        if (/^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}/.test(raw)) {
          const d = new Date(raw);
          if (!isNaN(d.getTime())) {
            const dd = String(d.getDate()).padStart(2, "0");
            const mmm = MONTHS[d.getMonth()];
            const yyyy = d.getFullYear();
            let hh = d.getHours();
            const min = String(d.getMinutes()).padStart(2, "0");
            const ap = hh >= 12 ? "PM" : "AM";
            hh = hh % 12 || 12;
            return dd + " " + mmm + " " + yyyy + ", " + hh + ":" + min + " " + ap;
          }
        }
        // Date only: 2027-01-31
        const dm = raw.match(/^(\\d{4})-(\\d{2})-(\\d{2})$/);
        if (dm) {
          const mi = Number(dm[2]) - 1;
          if (mi >= 0 && mi < 12) return dm[3] + " " + MONTHS[mi] + " " + dm[1];
        }
        // 24h time: 09:00:00 or 22:00:00
        const tm = raw.match(/^(\\d{2}):(\\d{2}):\\d{2}$/);
        if (tm) {
          let hh = Number(tm[1]);
          const ap = hh >= 12 ? "PM" : "AM";
          hh = hh % 12 || 12;
          return hh + ":" + tm[2] + " " + ap;
        }
        return null;
      }

      function formatCellValue(v) {
        if (v === null || v === undefined || v === "") return "—";
        if (typeof v === "boolean") return v ? "Yes" : "No";
        if (typeof v === "object") return JSON.stringify(v);
        const s = String(v);
        return formatHumanDateTime(s) || s;
      }

      function isTimestampKey(k) {
        return /^(created_at|updated_at|published_at|results_published_at|last_login|submitted_at)$/i.test(String(k || ""));
      }

      function appendStepsCard(container, titleText, rawText) {
        const lines = String(rawText || "")
          .split(/\\n+|(?=\\b\\d+\\.\\s)/)
          .map((s) => s.trim())
          .filter(Boolean);
        const box = document.createElement("div");
        box.className = "steps-card";
        const heading = document.createElement("div");
        heading.className = "kv-k";
        heading.textContent = titleText;
        box.appendChild(heading);

        const ul = document.createElement("ul");
        ul.className = "steps-list";
        lines.forEach((line, idx) => {
          const cleaned = line.replace(/^\\d+\\.\\s*/, "");
          const li = document.createElement("li");
          const badge = document.createElement("span");
          badge.className = "step-num";
          badge.textContent = String(idx + 1);
          const span = document.createElement("span");
          span.textContent = cleaned;
          li.appendChild(badge);
          li.appendChild(span);
          ul.appendChild(li);
        });
        box.appendChild(ul);
        container.appendChild(box);
      }

      function appendKvCard(grid, key, val) {
        const card = document.createElement("div");
        const isLongText = typeof val === "string" && (val.length > 68 || val.includes("\\n"));
        card.className = "kv-card" + (isLongText ? " wide" : "");

        const kk = document.createElement("div");
        kk.className = "kv-k";
        kk.textContent = formatLabel(key);
        card.appendChild(kk);

        if (typeof val === "boolean") {
          const wrap = document.createElement("div");
          wrap.style.marginTop = "6px";
          const pill = document.createElement("span");
          pill.className = "status-pill " + (val ? "status-yes" : "status-no");
          pill.textContent = val ? "Yes · Active" : "No";
          wrap.appendChild(pill);
          card.appendChild(wrap);
        } else {
          const kv = document.createElement("div");
          const isMoney = typeof val === "string" && /fee|amount|total|collected|due|balance/i.test(key) && /^\\d+(\\.\\d+)?$/.test(val);
          kv.className = "kv-v" + (isLongText ? " prose" : "") + (isMoney ? " money" : "");
          if (isMoney) {
            kv.textContent = "₹ " + val;
          } else {
            kv.textContent = formatCellValue(val);
          }
          card.appendChild(kv);
        }
        grid.appendChild(card);
      }

      function renderDataBlock(container, data) {
        if (!data || typeof data !== "object") return;

        // If response includes summary stats (counts or totals) alongside results,
        // render the summary KPI cards FIRST, then the filterable table!
        if (!Array.isArray(data) && Array.isArray(data.results) && ((data.counts && typeof data.counts === "object") || (data.totals && typeof data.totals === "object"))) {
          const summaryGrid = document.createElement("div");
          summaryGrid.className = "kv-grid";
          summaryGrid.style.marginBottom = "14px";
          if (data.counts && typeof data.counts === "object") {
            Object.entries(data.counts).forEach(([ck, cv]) => {
              if (cv === null || typeof cv === "object") return;
              appendKvCard(summaryGrid, ck, cv);
            });
          }
          if (data.totals && typeof data.totals === "object") {
            Object.entries(data.totals).forEach(([tk, tv]) => {
              if (tv === null || typeof tv === "object") return;
              appendKvCard(summaryGrid, "total_" + tk, tv);
            });
          }
          if (data.by_method && typeof data.by_method === "object") {
            Object.entries(data.by_method).forEach(([mk, mv]) => {
              if (mv && typeof mv === "object") {
                const count = mv.count ?? 0;
                const amount = mv.amount ?? 0;
                appendKvCard(summaryGrid, mk, amount + " (" + count + ")");
              }
            });
          }
          if (summaryGrid.children.length > 0) {
            container.appendChild(summaryGrid);
          }
          renderDataBlock(container, data.results);
          return;
        }

        // Paginated list or plain array -> clean responsive table with live search + optional Online/Offline filter pills
        const rows = Array.isArray(data) ? data : (Array.isArray(data.results) ? data.results : null);
        if (rows) {
          if (rows.length === 0) return;

          const hasMode = rows.some((r) => r && typeof r.exam_mode === "string");
          let activeMode = "all";
          let searchQuery = "";

          const tableHost = document.createElement("div");
          const keys = Object.keys(rows[0]).filter((k) => !isHiddenIdKey(k, rows[0][k]) && typeof rows[0][k] !== "object").slice(0, 8);
          if (keys.length === 0) return;

          const toolbar = document.createElement("div");
          toolbar.className = "table-toolbar";
          const filterGroup = document.createElement("div");
          filterGroup.className = "table-filter-group";

          if (hasMode) {
            const onlineCount = rows.filter((r) => String(r.exam_mode || "").toLowerCase() === "online").length;
            const offlineCount = rows.filter((r) => String(r.exam_mode || "").toLowerCase() === "offline").length;
            [
              ["all", "All (" + rows.length + ")"],
              ["online", "Online (" + onlineCount + ")"],
              ["offline", "Offline (" + offlineCount + ")"],
            ].forEach(([modeKey, label]) => {
              const btn = document.createElement("button");
              btn.type = "button";
              btn.className = "btn" + (modeKey === activeMode ? " btn-primary" : "");
              btn.style.cssText = "padding:6px 12px;font-size:12px;";
              btn.textContent = label;
              btn.addEventListener("click", () => {
                activeMode = modeKey;
                Array.from(filterGroup.querySelectorAll("button")).forEach((c) => c.classList.remove("btn-primary"));
                btn.classList.add("btn-primary");
                drawTable();
              });
              filterGroup.appendChild(btn);
            });
          }

          const countBadge = document.createElement("span");
          countBadge.className = "pill";
          countBadge.style.fontSize = "11.5px";
          filterGroup.appendChild(countBadge);
          toolbar.appendChild(filterGroup);

          const searchInput = document.createElement("input");
          searchInput.type = "search";
          searchInput.className = "input table-search";
          searchInput.placeholder = "Search in table...";
          searchInput.addEventListener("input", () => {
            searchQuery = searchInput.value.trim().toLowerCase();
            drawTable();
          });
          toolbar.appendChild(searchInput);

          function drawTable() {
            tableHost.textContent = "";
            const shown = rows.filter((r) => {
              if (activeMode !== "all" && String(r.exam_mode || "").toLowerCase() !== activeMode) return false;
              if (searchQuery) {
                const hay = keys.map((k) => String(r[k] ?? "")).join(" ").toLowerCase();
                if (!hay.includes(searchQuery)) return false;
              }
              return true;
            });

            countBadge.textContent = "Showing " + shown.length + " of " + rows.length;
            if (shown.length === 0) {
              const empty = document.createElement("div");
              empty.className = "alert-info";
              empty.style.marginTop = "8px";
              empty.textContent = "No matching rows found.";
              tableHost.appendChild(empty);
              return;
            }

            const wrap = document.createElement("div");
            wrap.className = "table-wrap";
            const table = document.createElement("table");
            const thead = document.createElement("thead");
            const hr = document.createElement("tr");
            keys.forEach((k) => {
              const th = document.createElement("th");
              th.textContent = formatLabel(k);
              hr.appendChild(th);
            });
            thead.appendChild(hr);
            table.appendChild(thead);

            const tbody = document.createElement("tbody");
            shown.slice(0, 150).forEach((row) => {
              const tr = document.createElement("tr");
              keys.forEach((k) => {
                const td = document.createElement("td");
                const rv = row[k];
                if (typeof rv === "boolean") {
                  const sp = document.createElement("span");
                  sp.className = "status-pill " + (rv ? "status-yes" : "status-no");
                  sp.textContent = rv ? "Yes" : "No";
                  td.appendChild(sp);
                } else if (k === "exam_mode" && typeof rv === "string") {
                  const m = rv.toLowerCase();
                  const sp = document.createElement("span");
                  sp.className = "status-pill " + (m === "online" ? "status-yes" : "status-no");
                  sp.textContent = m === "online" ? "Online" : m === "offline" ? "Offline" : formatLabel(rv);
                  td.appendChild(sp);
                } else if ((k === "status" || k === "registration_status" || k === "attendance") && typeof rv === "string") {
                  const low = rv.toLowerCase();
                  const sp = document.createElement("span");
                  const isGood = /paid|confirmed|present|active|approved|submitted|sent|resolved/.test(low);
                  const isBad = /cancel|reject|absent|fail|overdue/.test(low);
                  sp.className = "tag " + (isGood ? "tag-read" : isBad ? "tag-delete" : "tag-write");
                  sp.textContent = formatLabel(rv);
                  td.appendChild(sp);
                } else {
                  const formatted = formatCellValue(rv);
                  td.textContent = formatted;
                  td.title = formatted;
                }
                tr.appendChild(td);
              });
              tbody.appendChild(tr);
            });
            table.appendChild(tbody);
            wrap.appendChild(table);
            tableHost.appendChild(wrap);
          }

          container.appendChild(toolbar);
          drawTable();
          container.appendChild(tableHost);
          return;
        }

        // Top-level scalar metrics first
        const entries = Object.entries(data);
        const scalars = entries.filter(([k, v]) => !isHiddenIdKey(k, v) && (v === null || typeof v !== "object"));
        const groups = entries.filter(([k, v]) => !isHiddenIdKey(k, v) && v !== null && typeof v === "object" && !Array.isArray(v));
        const arrays = entries.filter(([k, v]) => Array.isArray(v) && v.length > 0);

        if (scalars.length > 0) {
          const grid = document.createElement("div");
          grid.className = "kv-grid";
          scalars.forEach(([k, v]) => appendKvCard(grid, k, v));
          container.appendChild(grid);
        }

        // Nested objects rendered as clean executive section cards (status pills strip + balanced KPI grid + numbered steps + compact timestamps)!
        groups.forEach(([groupKey, groupObj]) => {
          const section = document.createElement("div");
          section.className = "section-group";

          const head = document.createElement("div");
          head.className = "section-group-head";
          const title = document.createElement("div");
          title.className = "section-group-title";
          title.textContent = (groupObj.title && String(groupObj.title).length < 70)
            ? String(groupObj.title) + (groupObj.code ? " (" + groupObj.code + ")" : "")
            : formatLabel(groupKey) + (groupObj.code ? " · " + groupObj.code : "");
          head.appendChild(title);

          if (typeof groupObj.is_accepting === "boolean" || typeof groupObj.registration_open === "boolean") {
            const isOpen = Boolean(groupObj.is_accepting ?? groupObj.registration_open);
            const badge = document.createElement("span");
            badge.className = "status-pill " + (isOpen ? "status-yes" : "status-no");
            badge.textContent = isOpen ? "● Open" : "● Closed";
            head.appendChild(badge);
          }
          section.appendChild(head);

          const boolItems = [];
          const metricItems = [];
          const longItems = [];
          const timeItems = [];

          Object.entries(groupObj).forEach(([sk, sv]) => {
            if (isHiddenIdKey(sk, sv) || (sv !== null && typeof sv === "object")) return;
            if (sv === null || sv === "") return;
            if (typeof sv === "boolean") boolItems.push([sk, sv]);
            else if (isTimestampKey(sk)) timeItems.push([sk, sv]);
            else if (typeof sv === "string" && (sv.length > 75 || sv.includes("\\n"))) longItems.push([sk, sv]);
            else metricItems.push([sk, sv]);
          });

          if (boolItems.length > 0) {
            const strip = document.createElement("div");
            strip.className = "bool-strip";
            boolItems.forEach(([bk, bv]) => {
              const chip = document.createElement("span");
              chip.className = "bool-chip " + (bv ? "is-yes" : "is-no");
              const d = document.createElement("span");
              d.className = "dot-sm";
              const txt = document.createElement("span");
              txt.textContent = formatLabel(bk) + ": " + (bv ? "Yes" : "No");
              chip.appendChild(d);
              chip.appendChild(txt);
              strip.appendChild(chip);
            });
            section.appendChild(strip);
          }

          if (metricItems.length > 0) {
            const subGrid = document.createElement("div");
            subGrid.className = "kv-grid";
            subGrid.style.marginTop = "0";
            metricItems.forEach(([sk, sv]) => appendKvCard(subGrid, sk, sv));
            section.appendChild(subGrid);
          }

          longItems.forEach(([lk, lv]) => {
            if (/instruction|rule|guideline|note/i.test(lk) && (/\\b1\\.\\s/.test(lv) || lv.includes("\\n"))) {
              appendStepsCard(section, formatLabel(lk), lv);
            } else {
              const grid = document.createElement("div");
              grid.className = "kv-grid";
              appendKvCard(grid, lk, lv);
              section.appendChild(grid);
            }
          });

          if (timeItems.length > 0) {
            const footer = document.createElement("div");
            footer.className = "meta-footer";
            timeItems.forEach(([tk, tv]) => {
              const chip = document.createElement("span");
              chip.className = "meta-chip";
              chip.textContent = formatLabel(tk) + ": " + formatCellValue(tv);
              footer.appendChild(chip);
            });
            section.appendChild(footer);
          }

          if (section.children.length > 1) {
            container.appendChild(section);
          }
        });

        // Nested arrays rendered as clean tables
        arrays.forEach(([arrKey, arrVal]) => {
          const section = document.createElement("div");
          section.className = "section-group";
          const title = document.createElement("div");
          title.className = "section-group-title";
          title.style.marginBottom = "8px";
          title.textContent = formatLabel(arrKey) + " (" + arrVal.length + ")";
          section.appendChild(title);
          renderDataBlock(section, arrVal);
          container.appendChild(section);
        });
      }

      function scrollChatBottom() {
        const box = el("chat-messages");
        box.scrollTop = box.scrollHeight;
      }

      function addUserMessage(text) {
        const m = document.createElement("div");
        m.className = "msg msg-user";
        m.textContent = text;
        el("chat-messages").appendChild(m);
        scrollChatBottom();
      }

      function addBotMessage(text, opts) {
        const o = opts || {};
        const m = document.createElement("div");
        m.className = "msg msg-bot";
        const p = document.createElement("div");
        p.textContent = text;
        m.appendChild(p);
        if (o.data) renderDataBlock(m, o.data);
        if (o.meta) {
          const meta = document.createElement("div");
          meta.className = "msg-meta";
          meta.textContent = o.meta;
          m.appendChild(meta);
        }
        el("chat-messages").appendChild(m);
        scrollChatBottom();
        return m;
      }

      async function sendChat(text) {
        const q = text.trim();
        if (!q) return;
        addUserMessage(q);
        el("input-chat").value = "";

        const typing = document.createElement("div");
        typing.className = "msg msg-bot";
        const dots = document.createElement("div");
        dots.className = "typing";
        dots.appendChild(document.createElement("span"));
        dots.appendChild(document.createElement("span"));
        dots.appendChild(document.createElement("span"));
        typing.appendChild(dots);
        el("chat-messages").appendChild(typing);
        scrollChatBottom();

        const btn = el("btn-send-chat");
        btn.disabled = true;
        try {
          const r = await api("/ui/api/chat", { method: "POST", body: { message: q } });
          typing.remove();
          if (r.status === 401) {
            toast("Your session expired. Please sign in again.");
            showSignInView();
            return;
          }
          const parts = [];
          if (r.data.source) parts.push(r.data.source);
          if (typeof r.data.latency_ms === "number") parts.push(r.data.latency_ms + " ms");
          if (r.data.request_id) parts.push("Ref: " + r.data.request_id);
          addBotMessage(r.data.reply || r.data.detail || "Unable to fetch data.", {
            data: r.data.data,
            meta: parts.join(" · "),
          });
        } catch (_) {
          typing.remove();
          addBotMessage("Unable to reach the service right now. Please try again shortly.");
        } finally {
          btn.disabled = false;
        }
      }

      // ---- Overview & Status ----
      async function loadStatus() {
        const r = await api("/ui/api/status");
        if (r.status === 401) { showSignInView(); return; }
        if (!r.ok) return;

        const coreOk = r.data.core_services === "operational";
        const anOk = r.data.analytics_engine === "operational";
        el("dot-core").className = "dot " + (coreOk ? "ok" : "bad");
        el("core-label").textContent = coreOk ? "Services Online" : "Services Degraded";

        const grid = el("status-grid");
        grid.textContent = "";
        const items = [
          ["Core Services", coreOk ? "Operational" : "Unavailable"],
          ["Analytics Engine", anOk ? "Operational" : "Standby"],
          ["Available Actions", String(r.data.total_tools || 0)],
          ["Idle Timeout", (r.data.idle_minutes || 30) + " minutes"],
          ["Max Session", (r.data.max_hours || 12) + " hours"],
          ["Security", "Protected"],
        ];
        items.forEach(([k, v]) => {
          const card = document.createElement("div");
          card.className = "kv-card";
          const kk = document.createElement("div");
          kk.className = "kv-k";
          kk.textContent = k;
          const kv = document.createElement("div");
          kv.className = "kv-v";
          kv.style.fontSize = "14px";
          kv.textContent = v;
          card.appendChild(kk);
          card.appendChild(kv);
          grid.appendChild(card);
        });
      }

      async function loadOverviewKpis() {
        const box = el("overview-kpis");
        box.textContent = "";
        const target = state.overviewAction || { tool: "get_public_overview", service: "core", title: "Overview" };
        const r = await api("/ui/api/tools/call", {
          method: "POST",
          body: { tool: target.tool, arguments: {}, service: target.service },
        });
        if (!r.ok || !r.data.data) return;
        const d = r.data.data || {};
        if (target.tool === "get_stre_dashboard_analytics") {
          const oe = d.open_exam || {};
          renderKpiCards(box, [
            ["Exams", d.exams ?? "—", "Configured exams"],
            ["Registrations", oe.registration_count ?? d.registrations ?? "—", oe.code || "Active exam"],
            ["Accepting Entries", oe.is_accepting ? "Open" : "Closed", oe.exam_date || "Schedule"],
            ["Title", oe.code || "—", oe.title || "Talent Exam"],
          ]);
          return;
        }
        if (d.students && d.teachers) {
          renderKpiCards(box, [
            ["Total Students", d.students.total, (d.students.active || 0) + " active"],
            ["Total Teachers", d.teachers.total, (d.teachers.active || 0) + " active"],
            ["Attendance (30d)", d.analytics && d.analytics.attendance_last_30_days ? d.analytics.attendance_last_30_days.rate + "%" : "—", "Last 30 days"],
            ["Fees Collected", d.analytics && d.analytics.fees ? d.analytics.fees.collected : "—", "Invoiced: " + (d.analytics && d.analytics.fees ? d.analytics.fees.invoiced : "—")],
          ]);
          return;
        }
        if ("schools" in d) {
          renderKpiCards(box, [
            ["Schools", d.schools, "Active institutions"],
            ["Students", d.students, "Enrolled records"],
            ["Teachers", d.teachers, "Faculty profiles"],
            ["Exam Registrations", d.stre_registrations, "Talent exam entries"],
          ]);
          return;
        }
        const pairs = Object.entries(d)
          .filter(([, v]) => v !== null && typeof v !== "object")
          .slice(0, 4)
          .map(([k, v]) => [k.replace(/_/g, " "), v, target.title]);
        if (pairs.length > 0) renderKpiCards(box, pairs);
      }

      function renderKpiCards(box, list) {
        list.forEach(([label, val, sub]) => {
          const c = document.createElement("div");
          c.className = "kpi-card";
          const l = document.createElement("div");
          l.className = "kpi-label";
          l.textContent = label;
          const v = document.createElement("div");
          v.className = "kpi-value";
          v.textContent = String(val ?? "—");
          const s = document.createElement("div");
          s.className = "kpi-sub";
          s.textContent = sub;
          c.appendChild(l);
          c.appendChild(v);
          c.appendChild(s);
          box.appendChild(c);
        });
      }

      // ---- Tools Explorer ----
      async function loadTools() {
        const r = await api("/ui/api/tools");
        if (!r.ok) return;
        state.tools = r.data.tools || [];
        const cats = Array.from(new Set(state.tools.map((t) => t.category))).sort();
        const sel = el("tools-category");
        sel.textContent = "";
        ["All"].concat(cats).forEach((c) => {
          const opt = document.createElement("option");
          opt.value = c;
          opt.textContent = c === "All" ? "All Categories" : c;
          sel.appendChild(opt);
        });
        renderToolList();
      }

      function renderActionVisual(container, payload) {
        container.textContent = "";
        if (!payload || payload.ok === false) {
          const err = document.createElement("div");
          err.className = "alert-err";
          err.textContent = (payload && payload.detail) || "Unable to load data for this action.";
          container.appendChild(err);
          return;
        }

        const data = payload.data;
        if (typeof data === "string") {
          const parsedRows = parseCsvToRows(data);
          if (parsedRows && parsedRows.length > 0) {
            renderDataBlock(container, parsedRows);
            return;
          }
          const pre = document.createElement("pre");
          pre.className = "output-pre";
          pre.textContent = data;
          container.appendChild(pre);
          return;
        }

        if (data && typeof data === "object") {
          const rows = Array.isArray(data) ? data : (Array.isArray(data.results) ? data.results : null);
          if (rows) {
            const countBar = document.createElement("div");
            countBar.style.cssText = "display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;font-size:12.5px;color:var(--text-dim);";
            const total = !Array.isArray(data) && typeof data.count === "number" ? data.count : rows.length;
            countBar.textContent = total + " record" + (total === 1 ? "" : "s") + (rows.length < total ? " (showing " + rows.length + ")" : "");
            container.appendChild(countBar);
            if (rows.length === 0) {
              const empty = document.createElement("div");
              empty.className = "alert-info";
              empty.textContent = "No records found right now.";
              container.appendChild(empty);
              return;
            }
          }
          renderDataBlock(container, data);
          if (container.children.length === 0) {
            const ok = document.createElement("div");
            ok.className = "alert-info";
            ok.textContent = "Action completed successfully.";
            container.appendChild(ok);
          }
        }
      }

      async function executeSelectedAction() {
        if (!state.selectedTool) return;
        let args = {};
        try {
          const txt = el("tool-args").value.trim();
          args = txt ? JSON.parse(txt) : {};
        } catch (_) {
          toast("Please enter valid JSON parameters.");
          return;
        }

        const visual = el("tool-visual");
        visual.textContent = "";
        const skel = document.createElement("div");
        skel.className = "skeleton-grid";
        for (let i = 0; i < 6; i++) {
          const b = document.createElement("div");
          b.className = "skeleton-box";
          skel.appendChild(b);
        }
        visual.appendChild(skel);

        const btn = el("btn-run-tool");
        btn.disabled = true;
        try {
          const r = await api("/ui/api/tools/call", {
            method: "POST",
            body: { tool: state.selectedTool.id, arguments: args },
          });
          if (r.status === 401) { showSignInView(); return; }
          const formatted = JSON.stringify(r.data, null, 2);
          state.lastToolOutput = formatted;
          state.lastActionPayload = r.ok ? r.data : null;
          el("tool-output").textContent = formatted;
          el("btn-toggle-raw").classList.remove("hidden");
          el("btn-dl-csv").classList.toggle("hidden", !r.ok);
          el("btn-dl-pdf").classList.toggle("hidden", !r.ok);
          renderActionVisual(visual, r.data);
          if (typeof r.data.latency_ms === "number") {
            el("tool-meta").textContent = state.selectedTool.category + " · " + state.selectedTool.access.toUpperCase() + " · Loaded in " + r.data.latency_ms + " ms";
          }
        } finally {
          btn.disabled = !state.selectedTool;
        }
      }

      function selectAction(t) {
        state.selectedTool = t;
        el("tool-title").textContent = t.title;
        el("tool-meta").textContent = t.category + " · " + t.access.toUpperCase() + " access";
        el("tool-args").value = "{}";
        el("btn-run-tool").disabled = false;
        el("btn-run-tool").textContent = t.access === "read" ? "↻ Refresh" : "Run Action";
        el("tool-output").classList.add("hidden");
        el("btn-toggle-raw").textContent = "Details";
        renderToolList();
        if (window.innerWidth <= 960) {
          el("tool-title").scrollIntoView({ behavior: "smooth", block: "start" });
        }

        if (t.access === "read") {
          el("tool-advanced").classList.add("hidden");
          executeSelectedAction();
        } else {
          el("tool-advanced").classList.remove("hidden");
          const visual = el("tool-visual");
          visual.textContent = "";
          const info = document.createElement("div");
          info.className = "alert-info";
          info.textContent = "Fill in any required parameters above, then click Run Action.";
          visual.appendChild(info);
        }
      }

      function renderToolList() {
        const q = el("tools-search").value.trim().toLowerCase();
        const cat = el("tools-category").value;
        const filtered = state.tools.filter((t) => {
          if (cat !== "All" && t.category !== cat) return false;
          if (q && !t.title.toLowerCase().includes(q) && !t.category.toLowerCase().includes(q)) return false;
          return true;
        });
        el("tools-count").textContent = filtered.length + " actions";
        const list = el("tool-list");
        list.textContent = "";
        filtered.forEach((t) => {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "tool-item" + (state.selectedTool && state.selectedTool.id === t.id ? " active" : "");
          const title = document.createElement("div");
          title.style.fontWeight = "700";
          title.style.fontSize = "13px";
          title.textContent = t.title;
          const tags = document.createElement("div");
          tags.style.cssText = "display:flex;gap:6px;margin-top:5px;flex-wrap:wrap;";
          const ct = document.createElement("span");
          ct.className = "tag tag-cat";
          ct.textContent = t.category;
          const at = document.createElement("span");
          at.className = "tag " + (t.access === "delete" ? "tag-delete" : t.access === "write" ? "tag-write" : "tag-read");
          at.textContent = t.access;
          tags.appendChild(ct);
          tags.appendChild(at);
          b.appendChild(title);
          b.appendChild(tags);
          b.addEventListener("click", () => selectAction(t));
          list.appendChild(b);
        });
        if (!state.selectedTool && filtered.length > 0) {
          const firstRead = filtered.find((x) => x.access === "read") || filtered[0];
          selectAction(firstRead);
        }
      }

      const ROLE_ACCESS_PREVIEW = {
        "": {
          title: "Automatic Workspace Detection",
          desc: "Sign in with any authorized account — only your role's essential read-only data views load automatically.",
          tags: ["Essential Views Only", "Assistant Chat", "Live Reports"],
        },
        stre_admin: {
          title: "Talent Exam Admin · 16 Essential Views",
          desc: "Focused visibility over exam operations, online & offline candidates, payments, results, and support.",
          tags: ["Exam Overview", "Online & Offline", "Registrations", "Payments Ledger", "Live Monitor", "Exam Slots", "Question Bank", "Results", "Support", "Notices", "Feedback", "Email Logs"],
        },
        school_admin: {
          title: "School Admin · 16 Essential Views",
          desc: "Core school oversight across students, teachers, fees, attendance, exams, notices, and support.",
          tags: ["Overview", "Students", "Pending Requests", "Teachers", "Classrooms", "Fees", "Attendance", "Exams", "Results", "Notices", "Leave", "Support", "Users"],
        },
        super_admin: {
          title: "Platform Admin · 20 Essential Views",
          desc: "Essential organization-wide view across schools, Talent Exam operations, security alerts, and audit logs.",
          tags: ["Overview", "Schools", "Students", "Teachers", "Fee Summary", "Security Alerts", "Audit Logs", "Talent Exam", "Live Monitor", "Payments", "Results"],
        },
        accountant: {
          title: "Accountant · 6 Essential Views",
          desc: "Focused finance view for billing, collections, overdue invoices, payments, and fee structures.",
          tags: ["Fee Summary", "Fee Collection", "Fee Invoices", "Fee Payments", "Fee Structures", "My Account"],
        },
        teacher: {
          title: "Teacher · 10 Essential Views",
          desc: "Essential daily view for students, attendance, classrooms, timetable, homework, and exams.",
          tags: ["Students", "Attendance", "Classrooms", "Timetable", "Homework", "Exams", "Results", "Leave", "Notices"],
        },
        exam_controller: {
          title: "Exam Controller · 8 Essential Views",
          desc: "Focused exam operations view for schedules, admit cards, results, and student lists.",
          tags: ["Exams", "Schedules", "Admit Cards", "Results", "Students", "Classrooms", "Notices"],
        },
        student: {
          title: "Student · 10 Essential Views",
          desc: "Clean student view with attendance, timetable, homework, fees, admit cards, and exam results.",
          tags: ["Attendance", "Timetable", "Homework", "Fee Invoices", "Exams", "Admit Cards", "Results", "Notices", "Leave"],
        },
        parent: {
          title: "Parent / Guardian · 7 Essential Views",
          desc: "Focused view for your child's fee status, payments, exam results, admit cards, and appointments.",
          tags: ["My Children", "Fee Invoices", "Fee Payments", "Exam Results", "Admit Cards", "Appointments"],
        },
      };

      function renderRolePreview() {
        const key = el("login-role").value || "";
        const info = ROLE_ACCESS_PREVIEW[key] || ROLE_ACCESS_PREVIEW[""];
        el("role-preview-title").textContent = info.title;
        el("role-preview-desc").textContent = info.desc;
        const box = el("role-preview-tags");
        box.textContent = "";
        info.tags.forEach((label) => {
          const sp = document.createElement("span");
          sp.className = "role-preview-tag";
          sp.textContent = label;
          box.appendChild(sp);
        });
      }

      // ---- Event Wiring ----
      el("login-role").addEventListener("change", renderRolePreview);
      el("btn-toggle-pw").addEventListener("click", () => {
        const pw = el("login-password");
        const isPw = pw.type === "password";
        pw.type = isPw ? "text" : "password";
        el("btn-toggle-pw").textContent = isPw ? "Hide" : "Show";
      });
      el("btn-theme-auth").addEventListener("click", toggleTheme);
      el("btn-theme-app").addEventListener("click", toggleTheme);
      el("btn-captcha-reload").addEventListener("click", loadCaptcha);

      el("form-login").addEventListener("submit", async (e) => {
        e.preventDefault();
        showAuthError("");
        showAuthInfo("");
        const portal_role = el("login-role").value.trim();
        const email = el("login-email").value.trim();
        const password = el("login-password").value;
        const captcha = el("login-captcha").value.trim();
        if (!state.turnstileToken && state.turnstileSiteKey) {
          showAuthError("Please complete the human verification check.");
          return;
        }
        const btn = el("btn-login-submit");
        btn.disabled = true;
        try {
          const payload = {
            email,
            password,
            captcha_id: state.captchaId,
            captcha,
            turnstile_token: state.turnstileToken,
          };
          if (portal_role) payload.portal_role = portal_role;
          const r = await api("/ui/api/auth/login", {
            method: "POST",
            body: payload,
          });
          if (r.status === 202 && r.data.code === "admin_email_otp_required") {
            state.challengeId = r.data.challenge_id;
            el("form-login").classList.add("hidden");
            el("form-otp").classList.remove("hidden");
            showAuthInfo(r.data.detail || "Enter the 6-digit code sent to your email.");
            return;
          }
          if (!r.ok) {
            showAuthError(r.data.detail || "Invalid email or password.");
            el("login-captcha").value = "";
            loadCaptcha();
            resetTurnstile();
            return;
          }
          el("login-password").value = "";
          el("login-captcha").value = "";
          showWorkspaceView(r.data.user, r.data);
        } catch (_) {
          showAuthError("Unable to sign in right now. Please try again.");
          resetTurnstile();
        } finally {
          btn.disabled = false;
        }
      });

      el("form-otp").addEventListener("submit", async (e) => {
        e.preventDefault();
        showAuthError("");
        const code = el("otp-code").value.trim();
        const r = await api("/ui/api/auth/login/verify-otp", {
          method: "POST",
          body: { challenge_id: state.challengeId, code },
        });
        if (!r.ok) {
          showAuthError(r.data.detail || "Invalid verification code.");
          return;
        }
        el("otp-code").value = "";
        showWorkspaceView(r.data.user, r.data);
      });

      el("btn-otp-resend").addEventListener("click", async () => {
        showAuthError("");
        const r = await api("/ui/api/auth/login/resend-otp", {
          method: "POST",
          body: { challenge_id: state.challengeId },
        });
        if (!r.ok) showAuthError(r.data.detail || "Could not resend code.");
        else showAuthInfo(r.data.detail || "A new verification code has been sent.");
      });

      el("btn-otp-back").addEventListener("click", () => {
        showSignInView();
      });

      el("btn-logout").addEventListener("click", async () => {
        await api("/ui/api/auth/logout", { method: "POST" });
        state.user = null;
        el("chat-messages").textContent = "";
        showSignInView();
        toast("Signed out safely.");
      });

      document.querySelectorAll(".nav-tab").forEach((tab) => {
        tab.addEventListener("click", () => {
          const target = tab.getAttribute("data-tab");
          document.querySelectorAll(".nav-tab").forEach((t) => t.classList.remove("active"));
          tab.classList.add("active");
          el("tab-chat").classList.toggle("hidden", target !== "chat");
          el("tab-overview").classList.toggle("hidden", target !== "overview");
          el("tab-tools").classList.toggle("hidden", target !== "tools");
          if (target === "overview") {
            loadStatus();
            loadOverviewKpis();
          }
        });
      });

      el("form-chat").addEventListener("submit", (e) => {
        e.preventDefault();
        sendChat(el("input-chat").value);
      });
      el("btn-clear-chat").addEventListener("click", () => {
        el("chat-messages").textContent = "";
        addBotMessage("Chat cleared. What would you like to check next?");
      });

      el("btn-jump-chat").addEventListener("click", () => {
        document.querySelector('.nav-tab[data-tab="chat"]').click();
      });
      el("btn-jump-actions").addEventListener("click", () => {
        document.querySelector('.nav-tab[data-tab="tools"]').click();
      });

      el("btn-refresh-overview").addEventListener("click", () => {
        loadStatus();
        loadOverviewKpis();
        toast("Overview refreshed.");
      });

      el("tools-search").addEventListener("input", renderToolList);
      el("tools-category").addEventListener("change", renderToolList);

      el("btn-run-tool").addEventListener("click", executeSelectedAction);
      el("btn-apply-args").addEventListener("click", executeSelectedAction);
      el("btn-toggle-advanced").addEventListener("click", () => {
        el("tool-advanced").classList.toggle("hidden");
      });
      el("btn-toggle-raw").addEventListener("click", () => {
        const isHidden = el("tool-output").classList.toggle("hidden");
        el("btn-toggle-raw").textContent = isHidden ? "Details" : "Hide Details";
      });

      function csvCell(val) {
        let s = formatCellValue(val);
        // Prevent CSV formula injection when opened in Excel / Google Sheets
        if (/^[=+@\\t\\r-]/.test(s)) s = "'" + s;
        if (/[",\\r\\n]/.test(s)) s = '"' + s.replace(/"/g, '""') + '"';
        return s;
      }

      function buildExportCsv(payload) {
        if (!payload || !payload.data) return "";
        const data = payload.data;
        if (typeof data === "string") return data;

        const list = Array.isArray(data)
          ? data
          : Array.isArray(data.results)
            ? data.results
            : Object.values(data).find((v) => Array.isArray(v) && v.length > 0 && typeof v[0] === "object") || null;

        if (list && list.length > 0) {
          const cols = Object.keys(list[0]).filter((k) => !isHiddenIdKey(k, list[0][k]) && (list[0][k] === null || typeof list[0][k] !== "object"));
          const header = cols.map((c) => csvCell(formatLabel(c))).join(",");
          const rows = list.map((row) => cols.map((c) => csvCell(row[c])).join(","));
          return [header, ...rows].join("\\r\\n");
        }

        const lines = ["Field,Value"];
        function flattenObj(obj, prefix) {
          Object.entries(obj || {}).forEach(([k, v]) => {
            if (isHiddenIdKey(k, v)) return;
            const label = prefix ? prefix + " " + formatLabel(k) : formatLabel(k);
            if (v !== null && typeof v === "object" && !Array.isArray(v)) {
              flattenObj(v, label);
            } else {
              lines.push(csvCell(label) + "," + csvCell(v));
            }
          });
        }
        flattenObj(data, "");
        return lines.join("\\r\\n");
      }

      el("btn-dl-csv").addEventListener("click", () => {
        if (!state.lastActionPayload || !state.selectedTool) return;
        const csv = buildExportCsv(state.lastActionPayload);
        if (!csv) { toast("No exportable data found."); return; }
        const slug = state.selectedTool.title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
        const day = new Date().toISOString().slice(0, 10);
        const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = (slug || "oshitech-report") + "-" + day + ".csv";
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        toast("CSV downloaded.");
      });

      el("btn-dl-pdf").addEventListener("click", () => {
        if (!state.lastActionPayload || !state.selectedTool) return;
        // Uses clean @media print layout — works in every browser with zero popup blockers.
        const prevTitle = document.title;
        document.title = state.selectedTool.title + " - Oshitech Report";
        window.print();
        document.title = prevTitle;
      });

      el("btn-copy-tool").addEventListener("click", async () => {
        if (!state.lastToolOutput) return;
        await navigator.clipboard.writeText(state.lastToolOutput);
        toast("Data copied.");
      });

      syncThemeButtons();
      renderRolePreview();
      // ---- Boot ----
      async function boot() {
        const csrfRes = await api("/ui/api/auth/csrf");
        state.turnstileSiteKey = csrfRes.data.turnstile_site_key || "";
        const me = await api("/ui/api/auth/me");
        if (me.ok && me.data.user) {
          showWorkspaceView(me.data.user, me.data);
        } else {
          showSignInView();
        }
      }
      boot();
    })();
  </script>
</body>
</html>`;
}
