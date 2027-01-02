from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["UI"])

_HTML = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Oshitech AI Studio — Chatbot &amp; ERP Copilot</title>
<style>
  :root {
    --bg: #0b1020;
    --panel: #11182c;
    --panel-2: #161f38;
    --border: rgba(148, 163, 184, 0.16);
    --text: #e5ecf7;
    --muted: #93a3bd;
    --accent: #6366f1;
    --accent-2: #8b5cf6;
    --accent-soft: rgba(99, 102, 241, 0.16);
    --ok: #10b981;
    --warn: #f59e0b;
    --err: #ef4444;
    --user-bubble: linear-gradient(135deg, #4f46e5, #7c3aed);
    --bot-bubble: #16203a;
    --shadow: 0 20px 50px rgba(0, 0, 0, 0.35);
    --radius: 14px;
  }
  [data-theme="light"] {
    --bg: #f3f6fb;
    --panel: #ffffff;
    --panel-2: #f8fafc;
    --border: rgba(15, 23, 42, 0.10);
    --text: #0f172a;
    --muted: #64748b;
    --accent-soft: rgba(79, 70, 229, 0.10);
    --bot-bubble: #f1f5f9;
    --shadow: 0 12px 32px rgba(15, 23, 42, 0.08);
  }
  * { box-sizing: border-box; }
  html, body { height: 100%; margin: 0; font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); }
  body { display: flex; flex-direction: column; overflow: hidden; }

  /* Top Bar */
  .topbar {
    height: 60px; flex-shrink: 0;
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    padding: 0 16px; background: var(--panel); border-bottom: 1px solid var(--border);
  }
  .brand { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 15px; letter-spacing: -0.01em; }
  .logo {
    width: 34px; height: 34px; border-radius: 10px;
    background: linear-gradient(135deg, var(--accent), var(--accent-2));
    display: grid; place-items: center; color: #fff; font-size: 16px; font-weight: 800;
    box-shadow: 0 6px 18px rgba(99, 102, 241, 0.35);
  }
  .brand small { display: block; font-size: 11px; font-weight: 500; color: var(--muted); }
  .top-actions { display: flex; align-items: center; gap: 8px; flex-wrap: nowrap; }
  .pill {
    display: inline-flex; align-items: center; gap: 6px; padding: 5px 10px;
    border-radius: 999px; font-size: 12px; font-weight: 600;
    background: var(--panel-2); border: 1px solid var(--border); color: var(--muted); white-space: nowrap;
  }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--warn); }
  .dot.ok { background: var(--ok); box-shadow: 0 0 8px rgba(16,185,129,0.6); }
  .dot.err { background: var(--err); }

  button, .btn {
    font: inherit; cursor: pointer; border-radius: 10px; border: 1px solid var(--border);
    background: var(--panel-2); color: var(--text); padding: 7px 12px; font-size: 13px; font-weight: 600;
    transition: transform .08s ease, background .15s ease, border-color .15s ease;
  }
  button:hover { border-color: rgba(99, 102, 241, 0.55); }
  button:active { transform: translateY(1px); }
  .btn-primary {
    background: linear-gradient(135deg, var(--accent), var(--accent-2));
    border-color: transparent; color: #fff; box-shadow: 0 6px 16px rgba(99, 102, 241, 0.3);
  }
  .btn-primary:disabled { opacity: 0.6; cursor: not-allowed; }
  .menu-btn { display: none; }

  /* Layout */
  .layout { flex: 1; display: flex; min-height: 0; position: relative; }
  .sidebar {
    width: 248px; flex-shrink: 0; background: var(--panel); border-right: 1px solid var(--border);
    display: flex; flex-direction: column; padding: 14px 10px; gap: 6px; overflow-y: auto;
  }
  .nav-label { font-size: 10px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); padding: 8px 10px 4px; font-weight: 700; }
  .nav-btn {
    width: 100%; text-align: left; display: flex; align-items: center; gap: 10px;
    padding: 10px 12px; border-radius: 10px; background: transparent; border: 1px solid transparent;
    color: var(--muted); font-size: 13.5px; font-weight: 600;
  }
  .nav-btn:hover { background: var(--panel-2); color: var(--text); }
  .nav-btn.active { background: var(--accent-soft); color: var(--text); border-color: rgba(99, 102, 241, 0.35); }
  .nav-icon { width: 22px; text-align: center; font-size: 15px; }

  .sidebar-footer {
    margin-top: auto; padding: 10px; border-radius: 12px;
    background: var(--panel-2); border: 1px solid var(--border); font-size: 11.5px; color: var(--muted); line-height: 1.5;
  }
  .sidebar-footer strong { color: var(--text); }

  /* Main Area */
  .main { flex: 1; display: flex; flex-direction: column; min-width: 0; min-height: 0; }
  .view { display: none; flex: 1; min-height: 0; flex-direction: column; }
  .view.active { display: flex; }

  /* Chat View */
  .chat-controls {
    display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
    padding: 10px 18px; border-bottom: 1px solid var(--border); background: var(--panel);
  }
  .chat-controls select {
    background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
    border-radius: 8px; padding: 6px 10px; font-size: 12.5px; font-weight: 600;
  }
  .chat-controls label { font-size: 12px; color: var(--muted); display: inline-flex; align-items: center; gap: 6px; }

  .messages {
    flex: 1; overflow-y: auto; padding: 20px 18px; display: flex; flex-direction: column; gap: 16px;
  }
  .empty-state {
    margin: auto; max-width: 640px; text-align: center; padding: 28px 18px;
  }
  .empty-state h1 { margin: 12px 0 6px; font-size: 26px; letter-spacing: -0.02em; }
  .empty-state p { margin: 0 0 20px; color: var(--muted); font-size: 14px; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; }
  .chip {
    background: var(--panel); border: 1px solid var(--border); color: var(--text);
    padding: 9px 14px; border-radius: 999px; font-size: 12.5px; font-weight: 500;
  }
  .chip:hover { border-color: var(--accent); background: var(--accent-soft); }

  .msg-row { display: flex; gap: 10px; max-width: 860px; width: 100%; margin: 0 auto; }
  .msg-row.user { justify-content: flex-end; }
  .avatar {
    width: 32px; height: 32px; border-radius: 10px; flex-shrink: 0;
    display: grid; place-items: center; font-size: 14px; font-weight: 700;
    background: linear-gradient(135deg, var(--accent), var(--accent-2)); color: #fff;
  }
  .bubble-wrap { max-width: 80%; display: flex; flex-direction: column; gap: 6px; }
  .msg-row.user .bubble-wrap { align-items: flex-end; }
  .bubble {
    padding: 12px 15px; border-radius: 16px; font-size: 14px; line-height: 1.55;
    white-space: pre-wrap; word-break: break-word; border: 1px solid var(--border);
  }
  .msg-row.user .bubble { background: var(--user-bubble); color: #fff; border-color: transparent; border-bottom-right-radius: 4px; }
  .msg-row.assistant .bubble { background: var(--bot-bubble); color: var(--text); border-bottom-left-radius: 4px; }
  .meta-line { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 11px; color: var(--muted); }
  .badge {
    padding: 2px 8px; border-radius: 999px; background: var(--panel-2);
    border: 1px solid var(--border); font-size: 10.5px; font-weight: 600; color: var(--muted);
  }
  .badge.cf { color: #fb923c; border-color: rgba(251,146,60,.35); background: rgba(251,146,60,.10); }
  .badge.ollama { color: #34d399; border-color: rgba(52,211,153,.35); background: rgba(52,211,153,.10); }
  .badge.pii { color: #60a5fa; border-color: rgba(96,165,250,.35); background: rgba(96,165,250,.10); }
  .badge.high { color: #f87171; border-color: rgba(248,113,113,.35); background: rgba(248,113,113,.10); }
  .copy-mini { padding: 2px 7px; font-size: 10.5px; border-radius: 6px; }

  .composer {
    padding: 12px 18px 16px; border-top: 1px solid var(--border); background: var(--panel);
  }
  .composer-box {
    max-width: 860px; margin: 0 auto; display: flex; gap: 10px; align-items: flex-end;
    background: var(--panel-2); border: 1px solid var(--border); border-radius: 14px; padding: 8px 10px;
  }
  .composer-box:focus-within { border-color: rgba(99, 102, 241, 0.7); box-shadow: 0 0 0 3px var(--accent-soft); }
  .composer-box textarea {
    flex: 1; resize: none; border: none; outline: none; background: transparent; color: var(--text);
    font: inherit; font-size: 14px; max-height: 150px; min-height: 24px; line-height: 1.45; padding: 4px;
  }
  .composer-hint { max-width: 860px; margin: 6px auto 0; font-size: 11px; color: var(--muted); text-align: center; }

  /* Tool Views */
  .tool-scroll { flex: 1; overflow-y: auto; padding: 22px; }
  .tool-card {
    max-width: 860px; margin: 0 auto 18px; background: var(--panel);
    border: 1px solid var(--border); border-radius: var(--radius); padding: 20px; box-shadow: var(--shadow);
  }
  .tool-card h2 { margin: 0 0 4px; font-size: 19px; }
  .tool-card .sub { margin: 0 0 16px; color: var(--muted); font-size: 13px; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
  .field { display: flex; flex-direction: column; gap: 5px; margin-bottom: 12px; }
  .field label { font-size: 12px; font-weight: 600; color: var(--muted); }
  .field input, .field select, .field textarea {
    width: 100%; background: var(--panel-2); color: var(--text);
    border: 1px solid var(--border); border-radius: 10px; padding: 9px 11px; font: inherit; font-size: 13.5px;
  }
  .field textarea { min-height: 92px; resize: vertical; }
  .field input:focus, .field select:focus, .field textarea:focus {
    outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft);
  }
  .result-box {
    max-width: 860px; margin: 0 auto; background: var(--panel);
    border: 1px solid var(--border); border-radius: var(--radius); padding: 18px; display: none;
  }
  .result-box.show { display: block; }
  .result-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
  .result-text { white-space: pre-wrap; line-height: 1.6; font-size: 14px; background: var(--panel-2); padding: 14px; border-radius: 10px; border: 1px solid var(--border); }
  .mcq-item {
    background: var(--panel-2); border: 1px solid var(--border); border-radius: 12px; padding: 14px; margin-top: 12px;
  }
  .mcq-q { font-weight: 700; margin-bottom: 8px; font-size: 14px; }
  .mcq-opts { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 8px; }
  .mcq-opt { padding: 8px 10px; border-radius: 8px; border: 1px solid var(--border); font-size: 13px; background: var(--panel); }
  .mcq-opt.correct { border-color: var(--ok); background: rgba(16, 185, 129, 0.14); color: var(--text); font-weight: 600; }
  .mcq-exp { font-size: 12.5px; color: var(--muted); }
  .err-banner {
    background: rgba(239, 68, 68, 0.12); border: 1px solid rgba(239, 68, 68, 0.4);
    color: #fca5a5; padding: 10px 12px; border-radius: 10px; font-size: 13px; margin-top: 10px;
  }
  [data-theme="light"] .err-banner { color: #b91c1c; }
  .list-clean { margin: 8px 0 0; padding-left: 20px; font-size: 13.5px; line-height: 1.6; }

  /* Modal */
  .modal-bg {
    position: fixed; inset: 0; background: rgba(2, 6, 23, 0.65); backdrop-filter: blur(4px);
    display: none; place-items: center; z-index: 50; padding: 16px;
  }
  .modal-bg.show { display: grid; }
  .modal {
    width: 100%; max-width: 440px; background: var(--panel); border: 1px solid var(--border);
    border-radius: 16px; padding: 22px; box-shadow: var(--shadow);
  }
  .modal h3 { margin: 0 0 6px; font-size: 18px; }
  .modal p { margin: 0 0 14px; font-size: 13px; color: var(--muted); line-height: 1.5; }
  .modal-actions { display: flex; gap: 8px; justify-content: flex-end; margin-top: 14px; }

  /* Typing dots */
  .typing { display: inline-flex; gap: 4px; padding: 4px 2px; }
  .typing span { width: 7px; height: 7px; border-radius: 50%; background: var(--muted); animation: blink 1.2s infinite ease-in-out; }
  .typing span:nth-child(2) { animation-delay: .15s; }
  .typing span:nth-child(3) { animation-delay: .3s; }
  @keyframes blink { 0%, 80%, 100% { opacity: .25; transform: scale(.85); } 40% { opacity: 1; transform: scale(1); } }

  /* Responsive */
  @media (max-width: 820px) {
    .menu-btn { display: inline-flex; }
    .pill.hide-sm { display: none; }
    .sidebar {
      position: absolute; top: 0; left: 0; bottom: 0; z-index: 30;
      transform: translateX(-100%); transition: transform .2s ease; box-shadow: var(--shadow);
    }
    .sidebar.open { transform: translateX(0); }
    .grid-2, .grid-3, .mcq-opts { grid-template-columns: 1fr; }
    .bubble-wrap { max-width: 92%; }
  }
</style>
</head>
<body>

<header class="topbar">
  <div style="display:flex;align-items:center;gap:10px;">
    <button class="menu-btn" id="menuBtn" title="Menu">&#9776;</button>
    <div class="brand">
      <div class="logo">O</div>
      <div>Oshitech AI Studio<small>Cloudflare AI &bull; Ollama Fallback &bull; Django Primary</small></div>
    </div>
  </div>
  <div class="top-actions">
    <span class="pill hide-sm" id="statusPill"><span class="dot" id="statusDot"></span><span id="statusText">Checking...</span></span>
    <button id="keyBtn" title="Set AI_SERVICE_API_KEY">&#128273; API Key</button>
    <button id="themeBtn" title="Toggle theme">&#9728;&#65039;</button>
  </div>
</header>

<div class="layout">
  <aside class="sidebar" id="sidebar">
    <div class="nav-label">Assistant</div>
    <button class="nav-btn active" data-view="chat"><span class="nav-icon">&#128172;</span>AI Chatbot</button>
    <button class="nav-btn" data-view="copilot"><span class="nav-icon">&#129302;</span>ERP Copilot (MCP)</button>
    <div class="nav-label">ERP Writers</div>
    <button class="nav-btn" data-view="notice"><span class="nav-icon">&#128226;</span>Notice Writer</button>
    <button class="nav-btn" data-view="support"><span class="nav-icon">&#127911;</span>Support Reply</button>
    <button class="nav-btn" data-view="homework"><span class="nav-icon">&#128218;</span>Homework Draft</button>
    <button class="nav-btn" data-view="remarks"><span class="nav-icon">&#127891;</span>Report Remarks</button>
    <button class="nav-btn" data-view="translate"><span class="nav-icon">&#127760;</span>Translator</button>
    <div class="nav-label">STRE &amp; Analytics</div>
    <button class="nav-btn" data-view="mcq"><span class="nav-icon">&#10067;</span>STRE MCQs</button>
    <button class="nav-btn" data-view="report"><span class="nav-icon">&#128202;</span>Report Summary</button>

    <div class="sidebar-footer">
      <div><strong>ERP Order:</strong> <span id="erpOrderText">django &rarr; fastapi</span></div>
      <div><strong>AI Order:</strong> <span id="aiOrderText">cloudflare &rarr; ollama</span></div>
      <div><strong>PII Masking:</strong> <span id="piiText">ON</span></div>
    </div>
  </aside>

  <main class="main">
    <!-- CHAT VIEW -->
    <section class="view active" id="view-chat">
      <div class="chat-controls">
        <label>Provider
          <select id="chatProvider">
            <option value="">Auto (CF Fast &rarr; Ollama)</option>
            <option value="cloudflare">Cloudflare (Fast ~1s)</option>
            <option value="ollama">Ollama (Local Free)</option>
          </select>
        </label>
        <label>Language
          <select id="chatLang">
            <option value="en" selected>English</option>
            <option value="hinglish">Hinglish</option>
            <option value="hi">Hindi</option>
          </select>
        </label>
        <label>Scope
          <select id="chatScope">
            <option value="all">All (ERP + STRE)</option>
            <option value="erp">School ERP</option>
            <option value="stre">STRE Exam</option>
            <option value="public">Public Plans</option>
          </select>
        </label>
        <label><input type="checkbox" id="chatLiveNotices" /> Live Notices</label>
        <button id="clearChatBtn" style="margin-left:auto;">Clear Chat</button>
      </div>

      <div class="messages" id="messages">
        <div class="empty-state" id="emptyState">
          <div class="logo" style="width:52px;height:52px;font-size:24px;margin:0 auto;">O</div>
          <h1>Welcome to Oshitech AI</h1>
          <p>Ask anything about the ERP, STRE exam, fees, attendance, admit cards, or notices &mdash; in English, Hindi, or Hinglish.</p>
          <div class="chips">
            <button class="chip" data-prompt="How do I check my STRE exam status and admit card?">STRE status &amp; admit card</button>
            <button class="chip" data-prompt="Where can I download my school fee receipt?">Fee receipt guide</button>
            <button class="chip" data-prompt="How do teachers mark daily attendance?">Daily attendance help</button>
            <button class="chip" data-prompt="What are the prices of Oshitech ERP Basic, Standard, and Premium plans?">Plans &amp; pricing</button>
          </div>
        </div>
      </div>

      <div class="composer">
        <div class="composer-box">
          <textarea id="chatInput" rows="1" placeholder="Type your question here... (Enter to send, Shift+Enter for new line)"></textarea>
          <button class="btn-primary" id="sendBtn">Send &#10148;</button>
        </div>
        <div class="composer-hint">Aadhaar, phone numbers, emails, OTPs, and passwords are automatically redacted. Your API key is stored only in this browser session.</div>
      </div>
    </section>

    <!-- LIVE ERP COPILOT (MCP) -->
    <section class="view" id="view-copilot">
      <div class="tool-scroll">
        <div class="tool-card">
          <h2>&#129302; Live ERP Copilot (OshitechMCPServer :8100)</h2>
          <p class="sub">Query live attendance, fees, registrations, and STRE data using your ERP JWT token. <strong>Django Primary &rarr; FastAPI Fallback</strong>. Write/delete actions are never executed automatically.</p>
          <div class="grid-2">
            <div class="field"><label>ERP Access Token (JWT - stored in browser session only)</label><input type="password" id="cErpToken" placeholder="Paste Bearer token..." autocomplete="off" /></div>
            <div class="field"><label>Language &amp; Provider</label>
              <div style="display:flex;gap:8px;">
                <select id="cLang" style="flex:1;"><option value="en" selected>English</option><option value="hinglish">Hinglish</option><option value="hi">Hindi</option></select>
                <select id="cProv" style="flex:1;"><option value="">Auto (CF &rarr; Ollama)</option><option value="cloudflare">Cloudflare (Fast)</option><option value="ollama">Ollama (Local)</option></select>
              </div>
            </div>
          </div>
          <div class="field"><label>Live ERP Question</label><textarea id="cQuestion" placeholder="e.g. Show the school admin overview and overdue fees summary"></textarea></div>
          <div class="chips" style="justify-content:flex-start;margin-bottom:14px;">
            <button class="chip copilot-chip" data-q="Show the school admin overview KPIs">Admin overview</button>
            <button class="chip copilot-chip" data-q="Show total fees billed, collected, and overdue summary">Overdue fees summary</button>
            <button class="chip copilot-chip" data-q="List pending student registration requests">Pending registrations</button>
            <button class="chip copilot-chip" data-q="Show STRE exam dashboard totals">STRE dashboard</button>
            <button class="chip copilot-chip" data-q="List pending leave requests">Pending leaves</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button class="btn-primary" id="cGo">Ask Live ERP Copilot</button>
            <button id="cCheckMcp">Check MCP Status</button>
          </div>
          <div id="cErr"></div>
        </div>
        <div class="result-box" id="cRes"></div>
      </div>
    </section>

    <!-- NOTICE WRITER -->
    <section class="view" id="view-notice">
      <div class="tool-scroll">
        <div class="tool-card">
          <h2>&#128226; Notice &amp; Circular Writer</h2>
          <p class="sub">Generate school notices, holiday circulars, or event announcements instantly.</p>
          <div class="field"><label>Topic</label><textarea id="nTopic" placeholder="e.g. The school will remain closed for 4 days starting tomorrow for Diwali and reopen on 5 November."></textarea></div>
          <div class="grid-3">
            <div class="field"><label>Audience</label><select id="nAud"><option value="everyone">Everyone</option><option value="students">Students</option><option value="parents">Parents</option><option value="teachers">Teachers</option><option value="staff">Staff</option></select></div>
            <div class="field"><label>Category</label><select id="nCat"><option value="notice">Notice</option><option value="circular">Circular</option><option value="holiday">Holiday</option><option value="event">Event</option><option value="exam">Exam</option></select></div>
            <div class="field"><label>Tone</label><select id="nTone"><option value="formal">Formal</option><option value="friendly">Friendly</option><option value="urgent">Urgent</option></select></div>
          </div>
          <div class="grid-3">
            <div class="field"><label>School Name</label><input id="nSchool" value="Oshitech School" /></div>
            <div class="field"><label>Language</label><select id="nLang"><option value="en">English</option><option value="hinglish">Hinglish</option><option value="hi">Hindi</option></select></div>
            <div class="field"><label>Provider</label><select id="nProv"><option value="">Auto (CF &rarr; Ollama)</option><option value="cloudflare">Cloudflare (Fast)</option><option value="ollama">Ollama (Local)</option></select></div>
          </div>
          <button class="btn-primary" id="nGo">Generate Notice</button>
          <div id="nErr"></div>
        </div>
        <div class="result-box" id="nRes"></div>
      </div>
    </section>

    <!-- SUPPORT REPLY -->
    <section class="view" id="view-support">
      <div class="tool-scroll">
        <div class="tool-card">
          <h2>&#127911; Support Ticket Draft Reply</h2>
          <p class="sub">Draft a polite reply with detected intent and suggested priority for a support ticket.</p>
          <div class="grid-2">
            <div class="field"><label>Ticket Subject</label><input id="sSubj" placeholder="e.g. UPI payment done but receipt pending" /></div>
            <div class="field"><label>Portal</label><select id="sPortal"><option value="erp">School ERP</option><option value="stre">STRE Exam</option></select></div>
          </div>
          <div class="field"><label>Ticket Message</label><textarea id="sMsg" placeholder="Paste the user's message here..."></textarea></div>
          <div class="grid-3">
            <div class="field"><label>Tone</label><select id="sTone"><option value="helpful">Helpful</option><option value="formal">Formal</option><option value="apologetic">Apologetic</option></select></div>
            <div class="field"><label>Language</label><select id="sLang"><option value="en" selected>English</option><option value="hinglish">Hinglish</option><option value="hi">Hindi</option></select></div>
            <div class="field"><label>Provider</label><select id="sProv"><option value="">Auto (CF &rarr; Ollama)</option><option value="cloudflare">Cloudflare (Fast)</option><option value="ollama">Ollama (Local)</option></select></div>
          </div>
          <button class="btn-primary" id="sGo">Draft Reply</button>
          <div id="sErr"></div>
        </div>
        <div class="result-box" id="sRes"></div>
      </div>
    </section>

    <!-- HOMEWORK -->
    <section class="view" id="view-homework">
      <div class="tool-scroll">
        <div class="tool-card">
          <h2>&#128218; Homework &amp; Practice Generator</h2>
          <p class="sub">Enter a class and topic to generate clear homework instructions and 5 practice questions.</p>
          <div class="grid-3">
            <div class="field"><label>Class</label><input id="hClass" value="Class 7" /></div>
            <div class="field"><label>Subject</label><input id="hSubj" value="Science" /></div>
            <div class="field"><label>Difficulty</label><select id="hDiff"><option value="easy">Easy</option><option value="medium" selected>Medium</option><option value="hard">Hard</option></select></div>
          </div>
          <div class="field"><label>Topic</label><input id="hTopic" placeholder="e.g. Photosynthesis in plants" /></div>
          <div class="grid-2">
            <div class="field"><label>Language</label><select id="hLang"><option value="en">English</option><option value="hinglish">Hinglish</option><option value="hi">Hindi</option></select></div>
            <div class="field"><label>Provider</label><select id="hProv"><option value="">Auto (CF &rarr; Ollama)</option><option value="cloudflare">Cloudflare (Fast)</option><option value="ollama">Ollama (Local)</option></select></div>
          </div>
          <button class="btn-primary" id="hGo">Generate Homework</button>
          <div id="hErr"></div>
        </div>
        <div class="result-box" id="hRes"></div>
      </div>
    </section>

    <!-- REPORT REMARKS -->
    <section class="view" id="view-remarks">
      <div class="tool-scroll">
        <div class="tool-card">
          <h2>&#127891; Report Card Remarks</h2>
          <p class="sub">Generate personalized, encouraging report card remarks based on marks and attendance.</p>
          <div class="grid-3">
            <div class="field"><label>Student Name</label><input id="rName" value="Aarav" /></div>
            <div class="field"><label>Class</label><input id="rClass" value="Class 8" /></div>
            <div class="field"><label>Overall %</label><input id="rPct" type="number" min="0" max="100" value="78" /></div>
          </div>
          <div class="grid-3">
            <div class="field"><label>Attendance %</label><input id="rAtt" type="number" min="0" max="100" value="88" /></div>
            <div class="field"><label>Strong Subjects (comma)</label><input id="rStrong" value="Science, English" /></div>
            <div class="field"><label>Needs Work (comma)</label><input id="rWeak" value="Mathematics" /></div>
          </div>
          <div class="grid-2">
            <div class="field"><label>Language</label><select id="rLang"><option value="en">English</option><option value="hinglish">Hinglish</option><option value="hi">Hindi</option></select></div>
            <div class="field"><label>Provider</label><select id="rProv"><option value="">Auto (CF &rarr; Ollama)</option><option value="cloudflare">Cloudflare (Fast)</option><option value="ollama">Ollama (Local)</option></select></div>
          </div>
          <button class="btn-primary" id="rGo">Generate Remarks</button>
          <div id="rErr"></div>
        </div>
        <div class="result-box" id="rRes"></div>
      </div>
    </section>

    <!-- TRANSLATE -->
    <section class="view" id="view-translate">
      <div class="tool-scroll">
        <div class="tool-card">
          <h2>&#127760; Smart Translator (EN &harr; HI &harr; Hinglish)</h2>
          <p class="sub">Dates, numbers, and placeholders like <code>{exam_date}</code> are preserved safely.</p>
          <div class="field"><label>Text to Translate</label><textarea id="tText" placeholder="Exam will be held on {exam_date}. Bring your admit card."></textarea></div>
          <div class="grid-2">
            <div class="field"><label>Target Language</label><select id="tLang"><option value="en" selected>English</option><option value="hi">Hindi</option><option value="hinglish">Hinglish</option></select></div>
            <div class="field"><label>Provider</label><select id="tProv"><option value="">Auto (CF &rarr; Ollama)</option><option value="cloudflare">Cloudflare (Fast)</option><option value="ollama">Ollama (Local)</option></select></div>
          </div>
          <button class="btn-primary" id="tGo">Translate</button>
          <div id="tErr"></div>
        </div>
        <div class="result-box" id="tRes"></div>
      </div>
    </section>

    <!-- STRE MCQ GENERATOR -->
    <section class="view" id="view-mcq">
      <div class="tool-scroll">
        <div class="tool-card">
          <h2>&#10067; STRE MCQ Question Generator</h2>
          <p class="sub">Generate accurate MCQs directly aligned with the STRE question-bank import format.</p>
          <div class="grid-3">
            <div class="field"><label>Subject</label><input id="mSubj" value="Science" /></div>
            <div class="field"><label>Class Band</label><select id="mBand"><option value="3-5">3-5</option><option value="6-8" selected>6-8</option><option value="9-12">9-12</option><option value="higher">Higher</option></select></div>
            <div class="field"><label>Section</label><input id="mSec" value="A" /></div>
          </div>
          <div class="grid-3">
            <div class="field"><label>Topic</label><input id="mTopic" value="Light and Reflection" /></div>
            <div class="field"><label>Count (1-15)</label><input id="mCount" type="number" min="1" max="15" value="3" /></div>
            <div class="field"><label>Difficulty</label><select id="mDiff"><option value="easy">Easy</option><option value="medium" selected>Medium</option><option value="hard">Hard</option></select></div>
          </div>
          <div class="grid-2">
            <div class="field"><label>Language</label><select id="mLang"><option value="en">English</option><option value="hinglish">Hinglish</option><option value="hi">Hindi</option></select></div>
            <div class="field"><label>Provider</label><select id="mProv"><option value="">Auto (CF &rarr; Ollama)</option><option value="cloudflare">Cloudflare (Fast)</option><option value="ollama">Ollama (Local)</option></select></div>
          </div>
          <button class="btn-primary" id="mGo">Generate MCQs</button>
          <div id="mErr"></div>
        </div>
        <div class="result-box" id="mRes"></div>
      </div>
    </section>

    <!-- REPORT SUMMARY -->
    <section class="view" id="view-report">
      <div class="tool-scroll">
        <div class="tool-card">
          <h2>&#128202; ERP Report Executive Summary</h2>
          <p class="sub">Paste attendance, fees, or exam metrics JSON to generate AI insights and recommended actions.</p>
          <div class="grid-3">
            <div class="field"><label>Report Type</label><select id="repType"><option value="overview">Overview</option><option value="attendance">Attendance</option><option value="fees">Fees</option><option value="exams">Exams</option><option value="stre">STRE</option></select></div>
            <div class="field"><label>Period</label><input id="repPeriod" value="Last 30 days" /></div>
            <div class="field"><label>Language</label><select id="repLang"><option value="en" selected>English</option><option value="hinglish">Hinglish</option><option value="hi">Hindi</option></select></div>
          </div>
          <div class="field"><label>Metrics JSON</label><textarea id="repJson" style="font-family:ui-monospace,monospace;">{"total_students": 640, "avg_attendance_pct": 81.5, "fees_invoiced": 1200000, "fees_collected": 870000, "overdue_invoices": 94}</textarea></div>
          <div class="field" style="max-width:260px;"><label>Provider</label><select id="repProv"><option value="">Auto (CF &rarr; Ollama)</option><option value="cloudflare">Cloudflare (Fast)</option><option value="ollama">Ollama (Local)</option></select></div>
          <button class="btn-primary" id="repGo">Summarize Report</button>
          <div id="repErr"></div>
        </div>
        <div class="result-box" id="repRes"></div>
      </div>
    </section>
  </main>
</div>

<!-- API KEY MODAL -->
<div class="modal-bg" id="keyModal">
  <div class="modal">
    <h3>&#128273; Enter Oshitech AI API Key</h3>
    <p>Paste the <strong>AI_SERVICE_API_KEY</strong> from your <code>oshitech-ai/.env</code> file. It is stored securely only in this browser tab's <code>sessionStorage</code>.</p>
    <div class="field">
      <label>X-AI-API-Key</label>
      <input type="password" id="apiKeyInput" placeholder="Paste your API key..." autocomplete="off" />
    </div>
    <div class="modal-actions">
      <button id="keyClearBtn">Clear</button>
      <button id="keyCancelBtn">Cancel</button>
      <button class="btn-primary" id="keySaveBtn">Save Key</button>
    </div>
  </div>
</div>

<script>
(() => {
  const KEY_STORE = "oshitech_ai_key";
  const THEME_STORE = "oshitech_ai_theme";
  let chatHistory = [];
  let sending = false;

  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  };

  // Theme
  const setTheme = (t) => {
    document.documentElement.dataset.theme = t;
    localStorage.setItem(THEME_STORE, t);
    $("themeBtn").textContent = t === "dark" ? "\u2600\uFE0F" : "\uD83C\uDF19";
  };
  setTheme(localStorage.getItem(THEME_STORE) || "dark");
  $("themeBtn").onclick = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");

  // API key
  const getKey = () => sessionStorage.getItem(KEY_STORE) || "";
  const updateKeyBtn = () => {
    const has = !!getKey();
    $("keyBtn").textContent = has ? "\u2705 API Key Set" : "\uD83D\uDD11 API Key";
  };
  const openKeyModal = () => { $("apiKeyInput").value = getKey(); $("keyModal").classList.add("show"); setTimeout(() => $("apiKeyInput").focus(), 40); };
  const closeKeyModal = () => $("keyModal").classList.remove("show");
  $("keyBtn").onclick = openKeyModal;
  $("keyCancelBtn").onclick = closeKeyModal;
  $("keyClearBtn").onclick = () => { sessionStorage.removeItem(KEY_STORE); $("apiKeyInput").value = ""; updateKeyBtn(); closeKeyModal(); };
  $("keySaveBtn").onclick = () => {
    const v = $("apiKeyInput").value.trim();
    if (v) sessionStorage.setItem(KEY_STORE, v); else sessionStorage.removeItem(KEY_STORE);
    updateKeyBtn(); closeKeyModal();
  };
  $("apiKeyInput").addEventListener("keydown", (e) => { if (e.key === "Enter") $("keySaveBtn").click(); });
  updateKeyBtn();

  // Mobile sidebar
  $("menuBtn").onclick = () => $("sidebar").classList.toggle("open");
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
      btn.classList.add("active");
      $("view-" + btn.dataset.view).classList.add("active");
      $("sidebar").classList.remove("open");
    };
  });

  // Health check
  async function loadHealth() {
    try {
      const r = await fetch("/health");
      const d = await r.json();
      $("statusDot").className = "dot " + (d.status === "ok" ? "ok" : "err");
      const cf = (d.provider_order || []).includes("cloudflare") && d.cloudflare_configured ? "Cloudflare + Ollama" : "Ollama Only";
      $("statusText").textContent = "Online \u2022 " + cf;
      $("erpOrderText").textContent = (d.erp_backend_order || []).join(" \u2192 ");
      $("aiOrderText").textContent = (d.provider_order || []).join(" \u2192 ");
      $("piiText").textContent = d.pii_masking ? "ON" : "OFF";
    } catch {
      $("statusDot").className = "dot err";
      $("statusText").textContent = "Offline";
    }
  }
  loadHealth();

  // Auth headers
  function authHeaders() {
    const h = { "Content-Type": "application/json" };
    const k = getKey();
    if (k) h["X-AI-API-Key"] = k;
    return h;
  }

  async function apiPost(path, body) {
    const resp = await fetch(path, { method: "POST", headers: authHeaders(), body: JSON.stringify(body) });
    if (resp.status === 401) { openKeyModal(); throw new Error("Invalid or missing API Key. Please enter your X-AI-API-Key."); }
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || ("Request failed (HTTP " + resp.status + ")"));
    return data;
  }

  function showErr(id, msg) {
    const box = $(id);
    box.textContent = "";
    if (msg) box.appendChild(el("div", "err-banner", msg));
  }

  function addCopyBtn(label, getText) {
    const b = el("button", "copy-mini", label);
    b.onclick = async () => {
      try { await navigator.clipboard.writeText(getText()); b.textContent = "Copied!"; setTimeout(() => b.textContent = label, 1200); }
      catch { b.textContent = "Failed"; }
    };
    return b;
  }

  function renderMeta(container, d) {
    const wrap = el("div", "meta-line");
    if (d.provider) wrap.appendChild(el("span", "badge " + (d.provider === "cloudflare" ? "cf" : "ollama"), d.provider + (d.model ? " \u2022 " + d.model : "")));
    if (typeof d.latency_ms === "number") wrap.appendChild(el("span", "badge", d.latency_ms + " ms"));
    if (d.pii_masked) wrap.appendChild(el("span", "badge pii", "PII Masked"));
    if (d.erp_backend_used) wrap.appendChild(el("span", "badge", "ERP: " + d.erp_backend_used));
    if (Array.isArray(d.sources)) {
      d.sources.forEach((s) => wrap.appendChild(el("span", "badge", "\uD83D\uDCC4 " + s.category)));
    }
    container.appendChild(wrap);
  }

  // -------- CHAT (with SSE streaming) --------
  const messagesEl = $("messages");
  const scrollBottom = () => { messagesEl.scrollTop = messagesEl.scrollHeight; };

  function addMessage(role, text) {
    const empty = $("emptyState");
    if (empty) empty.remove();
    const row = el("div", "msg-row " + role);
    if (role === "assistant") row.appendChild(el("div", "avatar", "O"));
    const wrap = el("div", "bubble-wrap");
    const bubble = el("div", "bubble", text);
    const meta = el("div", "meta-line");
    wrap.appendChild(bubble);
    wrap.appendChild(meta);
    row.appendChild(wrap);
    messagesEl.appendChild(row);
    scrollBottom();
    return { bubble, meta };
  }

  async function sendChat(overrideText) {
    if (sending) return;
    const text = (overrideText ?? $("chatInput").value).trim();
    if (!text) return;
    if (!overrideText) { $("chatInput").value = ""; $("chatInput").style.height = "auto"; }

    sending = true;
    $("sendBtn").disabled = true;
    addMessage("user", text);
    const { bubble, meta } = addMessage("assistant", "");
    const typing = el("div", "typing");
    typing.append(el("span"), el("span"), el("span"));
    bubble.appendChild(typing);

    const started = performance.now();
    const payload = {
      message: text,
      history: chatHistory.slice(-6),
      language: $("chatLang").value,
      scope: $("chatScope").value,
      use_live_notices: $("chatLiveNotices").checked,
    };
    const prov = $("chatProvider").value;
    if (prov) payload.preferred_provider = prov;

    let full = "";
    let metaInfo = {};

    try {
      const resp = await fetch("/ai/chat/stream", {
        method: "POST", headers: authHeaders(), body: JSON.stringify(payload),
      });
      if (resp.status === 401) {
        openKeyModal();
        throw new Error("Please enter your API Key first.");
      }
      if (!resp.ok || !resp.body) {
        const d = await resp.json().catch(() => ({}));
        throw new Error(d.detail || ("HTTP " + resp.status));
      }

      bubble.textContent = "";
      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const events = buf.split("\n\n");
        buf = events.pop() || "";
        for (const evt of events) {
          const lines = evt.split("\n");
          let evName = "message";
          let evData = "";
          for (const ln of lines) {
            if (ln.startsWith("event:")) evName = ln.slice(6).trim();
            else if (ln.startsWith("data:")) evData += ln.slice(5).trim();
          }
          if (!evData) continue;
          let parsed;
          try { parsed = JSON.parse(evData); } catch { continue; }
          if (evName === "meta") { metaInfo = parsed; }
          else if (evName === "token" && parsed.text) {
            full += parsed.text;
            bubble.textContent = full;
            scrollBottom();
          } else if (evName === "error") {
            throw new Error(parsed.detail || "Stream error");
          }
        }
      }

      metaInfo.latency_ms = Math.round(performance.now() - started);
      renderMeta(meta, metaInfo);
      meta.appendChild(addCopyBtn("Copy", () => full));
      chatHistory.push({ role: "user", content: text }, { role: "assistant", content: full });
    } catch (err) {
      bubble.textContent = "";
      bubble.appendChild(el("div", "err-banner", err.message || String(err)));
    } finally {
      sending = false;
      $("sendBtn").disabled = false;
      scrollBottom();
    }
  }

  $("sendBtn").onclick = () => sendChat();
  $("chatInput").addEventListener("input", function () {
    this.style.height = "auto";
    this.style.height = Math.min(this.scrollHeight, 150) + "px";
  });
  $("chatInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendChat(); }
  });
  document.querySelectorAll(".chip").forEach((c) => { c.onclick = () => sendChat(c.dataset.prompt); });
  $("clearChatBtn").onclick = () => {
    chatHistory = [];
    messagesEl.textContent = "";
    const empty = el("div", "empty-state");
    empty.id = "emptyState";
    empty.appendChild(el("h1", "", "Chat cleared!"));
    empty.appendChild(el("p", "", "Ask a new question in English, Hindi, or Hinglish."));
    messagesEl.appendChild(empty);
  };

  // -------- LIVE ERP COPILOT (MCP) --------
  const ERP_TOK_STORE = "oshitech_erp_jwt";
  $("cErpToken").value = sessionStorage.getItem(ERP_TOK_STORE) || "";
  $("cErpToken").addEventListener("input", () => {
    const v = $("cErpToken").value.trim();
    if (v) sessionStorage.setItem(ERP_TOK_STORE, v); else sessionStorage.removeItem(ERP_TOK_STORE);
  });
  document.querySelectorAll(".copilot-chip").forEach((c) => {
    c.onclick = () => { $("cQuestion").value = c.dataset.q; };
  });
  $("cCheckMcp").onclick = async () => {
    showErr("cErr", "");
    try {
      const resp = await fetch("/erp/mcp-status", { headers: authHeaders() });
      if (resp.status === 401) { openKeyModal(); throw new Error("Enter AI_SERVICE_API_KEY first."); }
      const d = await resp.json();
      const box = $("cRes"); box.textContent = ""; box.classList.add("show");
      box.appendChild(el("strong", "", d.ok ? "MCP Server Online!" : "MCP Server Not Reachable"));
      box.appendChild(el("div", "result-text", JSON.stringify(d, null, 2)));
    } catch (e) { showErr("cErr", e.message); }
  };
  $("cGo").onclick = async () => {
    showErr("cErr", ""); $("cGo").disabled = true;
    try {
      const headers = authHeaders();
      const tok = $("cErpToken").value.trim();
      if (tok) headers["X-ERP-Token"] = tok;
      const body = { question: $("cQuestion").value.trim(), language: $("cLang").value };
      if ($("cProv").value) body.preferred_provider = $("cProv").value;
      const resp = await fetch("/ai/copilot", { method: "POST", headers, body: JSON.stringify(body) });
      if (resp.status === 401) {
        const d = await resp.json().catch(() => ({}));
        if ((d.detail || "").includes("X-ERP-Token")) throw new Error(d.detail);
        openKeyModal(); throw new Error("Enter AI_SERVICE_API_KEY first.");
      }
      const d = await resp.json().catch(() => ({}));
      if (!resp.ok) throw new Error(d.detail || ("HTTP " + resp.status));
      const box = $("cRes"); box.textContent = ""; box.classList.add("show");
      const head = el("div", "result-head");
      const badges = el("div", "meta-line");
      badges.appendChild(el("span", "badge " + (d.mode === "requires_confirmation" ? "high" : "ollama"), d.mode));
      if (d.tool_selected) badges.appendChild(el("span", "badge", d.tool_selected));
      if (d.backend_used) badges.appendChild(el("span", "badge", "Backend: " + d.backend_used));
      head.appendChild(badges);
      head.appendChild(addCopyBtn("Copy", () => d.answer));
      box.appendChild(head);
      box.appendChild(el("div", "result-text", d.answer));
      if (d.data_preview) {
        const det = el("details", "");
        det.style.marginTop = "10px";
        det.appendChild(el("summary", "", "Raw ERP Data Preview"));
        det.appendChild(el("div", "result-text", d.data_preview));
        box.appendChild(det);
      }
      renderMeta(box, d);
    } catch (e) { showErr("cErr", e.message); }
    finally { $("cGo").disabled = false; }
  };

  // -------- NOTICE WRITER --------
  $("nGo").onclick = async () => {
    showErr("nErr", ""); $("nGo").disabled = true;
    try {
      const body = { topic: $("nTopic").value.trim(), audience: $("nAud").value, category: $("nCat").value, tone: $("nTone").value, school_name: $("nSchool").value.trim(), language: $("nLang").value };
      if ($("nProv").value) body.preferred_provider = $("nProv").value;
      const d = await apiPost("/ai/draft/notice", body);
      const box = $("nRes"); box.textContent = ""; box.classList.add("show");
      const head = el("div", "result-head");
      head.appendChild(el("strong", "", d.title));
      head.appendChild(addCopyBtn("Copy All", () => d.title + "\n\n" + d.body));
      box.appendChild(head);
      box.appendChild(el("div", "result-text", d.body));
      renderMeta(box, d);
    } catch (e) { showErr("nErr", e.message); }
    finally { $("nGo").disabled = false; }
  };

  // -------- SUPPORT REPLY --------
  $("sGo").onclick = async () => {
    showErr("sErr", ""); $("sGo").disabled = true;
    try {
      const body = { ticket_subject: $("sSubj").value.trim(), ticket_message: $("sMsg").value.trim(), portal: $("sPortal").value, tone: $("sTone").value, language: $("sLang").value };
      if ($("sProv").value) body.preferred_provider = $("sProv").value;
      const d = await apiPost("/ai/draft/support-reply", body);
      const box = $("sRes"); box.textContent = ""; box.classList.add("show");
      const head = el("div", "result-head");
      const badges = el("div", "meta-line");
      badges.appendChild(el("span", "badge", "Intent: " + d.detected_intent));
      badges.appendChild(el("span", "badge " + (d.suggested_priority === "high" ? "high" : ""), "Priority: " + d.suggested_priority.toUpperCase()));
      head.appendChild(badges);
      head.appendChild(addCopyBtn("Copy Reply", () => d.suggested_reply));
      box.appendChild(head);
      box.appendChild(el("div", "result-text", d.suggested_reply));
      renderMeta(box, d);
    } catch (e) { showErr("sErr", e.message); }
    finally { $("sGo").disabled = false; }
  };

  // -------- HOMEWORK --------
  $("hGo").onclick = async () => {
    showErr("hErr", ""); $("hGo").disabled = true;
    try {
      const body = { class_level: $("hClass").value.trim(), subject: $("hSubj").value.trim(), topic: $("hTopic").value.trim(), difficulty: $("hDiff").value, language: $("hLang").value, include_quiz: true };
      if ($("hProv").value) body.preferred_provider = $("hProv").value;
      const d = await apiPost("/ai/draft/homework", body);
      const box = $("hRes"); box.textContent = ""; box.classList.add("show");
      const head = el("div", "result-head");
      head.appendChild(el("strong", "", d.title));
      const fullTxt = d.title + "\n\n" + d.instructions + "\n\n" + (d.practice_questions || []).map((q, i) => (i + 1) + ". " + q).join("\n");
      head.appendChild(addCopyBtn("Copy", () => fullTxt));
      box.appendChild(head);
      box.appendChild(el("div", "result-text", d.instructions));
      if (d.practice_questions && d.practice_questions.length) {
        const ul = el("ol", "list-clean");
        d.practice_questions.forEach((q) => ul.appendChild(el("li", "", q)));
        box.appendChild(ul);
      }
      renderMeta(box, d);
    } catch (e) { showErr("hErr", e.message); }
    finally { $("hGo").disabled = false; }
  };

  // -------- REMARKS --------
  $("rGo").onclick = async () => {
    showErr("rErr", ""); $("rGo").disabled = true;
    try {
      const csvList = (v) => v.split(",").map((x) => x.trim()).filter(Boolean);
      const body = {
        student_name: $("rName").value.trim(), class_level: $("rClass").value.trim(),
        percentage: Number($("rPct").value), attendance_percentage: Number($("rAtt").value),
        strong_subjects: csvList($("rStrong").value), weak_subjects: csvList($("rWeak").value),
        language: $("rLang").value,
      };
      if ($("rProv").value) body.preferred_provider = $("rProv").value;
      const d = await apiPost("/ai/draft/remarks", body);
      const box = $("rRes"); box.textContent = ""; box.classList.add("show");
      const head = el("div", "result-head");
      head.appendChild(el("strong", "", "Report Card Remark"));
      head.appendChild(addCopyBtn("Copy", () => d.remark));
      box.appendChild(head);
      box.appendChild(el("div", "result-text", d.remark));
      if (d.next_steps && d.next_steps.length) {
        const ul = el("ul", "list-clean");
        d.next_steps.forEach((s) => ul.appendChild(el("li", "", s)));
        box.appendChild(ul);
      }
      renderMeta(box, d);
    } catch (e) { showErr("rErr", e.message); }
    finally { $("rGo").disabled = false; }
  };

  // -------- TRANSLATE --------
  $("tGo").onclick = async () => {
    showErr("tErr", ""); $("tGo").disabled = true;
    try {
      const body = { text: $("tText").value.trim(), target_language: $("tLang").value };
      if ($("tProv").value) body.preferred_provider = $("tProv").value;
      const d = await apiPost("/ai/translate", body);
      const box = $("tRes"); box.textContent = ""; box.classList.add("show");
      const head = el("div", "result-head");
      head.appendChild(el("strong", "", "Translation (" + d.target_language.toUpperCase() + ")"));
      head.appendChild(addCopyBtn("Copy", () => d.translated_text));
      box.appendChild(head);
      box.appendChild(el("div", "result-text", d.translated_text));
      renderMeta(box, d);
    } catch (e) { showErr("tErr", e.message); }
    finally { $("tGo").disabled = false; }
  };

  // -------- STRE MCQs --------
  $("mGo").onclick = async () => {
    showErr("mErr", ""); $("mGo").disabled = true;
    try {
      const body = {
        subject: $("mSubj").value.trim(), class_band: $("mBand").value, section: $("mSec").value.trim(),
        topic: $("mTopic").value.trim(), count: Number($("mCount").value),
        difficulty: $("mDiff").value, language: $("mLang").value,
      };
      if ($("mProv").value) body.preferred_provider = $("mProv").value;
      const d = await apiPost("/ai/stre/generate-mcqs", body);
      const box = $("mRes"); box.textContent = ""; box.classList.add("show");
      const head = el("div", "result-head");
      head.appendChild(el("strong", "", "Generated " + (d.questions || []).length + " STRE MCQs"));
      const btnGroup = el("div", "meta-line");
      btnGroup.appendChild(addCopyBtn("Copy JSON", () => JSON.stringify(d.questions, null, 2)));
      const csvBtn = el("button", "copy-mini btn-primary", "\u2B07 Download STRE CSV");
      csvBtn.onclick = () => {
        const safeCsvCell = (v) => {
          let s = String(v ?? "");
          if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
          return '"' + s.replace(/"/g, '""') + '"';
        };
        const header = ["Subject", "Class Band", "Section", "Question", "Option A", "Option B", "Option C", "Option D", "Correct Option", "Marks"];
        const lines = [header.map(safeCsvCell).join(",")];
        (d.questions || []).forEach((q) => {
          const opts = q.options || [];
          lines.push([q.subject, q.class_band, q.section, q.question, opts[0] || "", opts[1] || "", opts[2] || "", opts[3] || "", q.correct_option, q.marks].map(safeCsvCell).join(","));
        });
        const blob = new Blob(["\uFEFF" + lines.join("\r\n")], { type: "text/csv;charset=utf-8;" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "stre-mcqs-" + (body.subject || "questions").toLowerCase().replace(/[^a-z0-9]+/g, "-") + ".csv";
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      };
      btnGroup.appendChild(csvBtn);
      head.appendChild(btnGroup);
      box.appendChild(head);
      const letters = ["A", "B", "C", "D"];
      (d.questions || []).forEach((q, idx) => {
        const card = el("div", "mcq-item");
        card.appendChild(el("div", "mcq-q", "Q" + (idx + 1) + ". " + q.question));
        const opts = el("div", "mcq-opts");
        (q.options || []).forEach((o, oi) => {
          const ltr = letters[oi];
          opts.appendChild(el("div", "mcq-opt" + (ltr === q.correct_option ? " correct" : ""), ltr + ") " + o));
        });
        card.appendChild(opts);
        if (q.explanation) card.appendChild(el("div", "mcq-exp", "Explanation: " + q.explanation));
        box.appendChild(card);
      });
      if ((!d.questions || !d.questions.length) && d.raw_fallback) {
        box.appendChild(el("div", "result-text", d.raw_fallback));
      }
      renderMeta(box, d);
    } catch (e) { showErr("mErr", e.message); }
    finally { $("mGo").disabled = false; }
  };

  // -------- REPORT SUMMARY --------
  $("repGo").onclick = async () => {
    showErr("repErr", ""); $("repGo").disabled = true;
    try {
      let metrics;
      try { metrics = JSON.parse($("repJson").value); }
      catch { throw new Error("Invalid Metrics JSON — please enter valid JSON format."); }
      const body = { report_type: $("repType").value, period_label: $("repPeriod").value.trim(), metrics, language: $("repLang").value };
      if ($("repProv").value) body.preferred_provider = $("repProv").value;
      const d = await apiPost("/ai/summarize/report", body);
      const box = $("repRes"); box.textContent = ""; box.classList.add("show");
      box.appendChild(el("strong", "", d.headline));
      if (d.insights && d.insights.length) {
        box.appendChild(el("div", "", "\nKey Insights:"));
        const ul = el("ul", "list-clean");
        d.insights.forEach((i) => ul.appendChild(el("li", "", i)));
        box.appendChild(ul);
      }
      if (d.recommended_actions && d.recommended_actions.length) {
        box.appendChild(el("div", "", "\nRecommended Actions:"));
        const ul2 = el("ul", "list-clean");
        d.recommended_actions.forEach((a) => ul2.appendChild(el("li", "", a)));
        box.appendChild(ul2);
      }
      renderMeta(box, d);
    } catch (e) { showErr("repErr", e.message); }
    finally { $("repGo").disabled = false; }
  };
})();
</script>
</body>
</html>
"""


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
async def ai_studio_ui():
    return HTMLResponse(content=_HTML)
