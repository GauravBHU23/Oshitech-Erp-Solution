# Oshitech AI Service (`oshitech-ai/`)

Self-contained AI microservice for **Oshitech Education ERP** & **STRE** — **without Docker** (pure native Python/Windows).
Saara AI code sirf isi ek folder mein hai — existing `backend/`, `fast-backend/`, `frontend/`, `OshitechApps/`, `mobile/`, aur `OshitechMCPServer/` ko bina chhede.

## Architecture (No Docker)
- **ERP Backend Priority:** **Django PRIMARY (`http://127.0.0.1:8000`)** → **FastAPI Fallback (`http://127.0.0.1:8001`)** ([`app/erp_client.py`](app/erp_client.py))
- **Fast AI Default:** **Cloudflare Workers AI (`@cf/meta/llama-3.1-8b-instruct`, ~1.1s)** → **Ollama Fallback (`qwen2.5:3b`, 100% Free Forever & Local)** *(order changeable anytime via `AI_PROVIDER_ORDER`)*
- **Live ERP Copilot (MCP):** Connects to existing **`OshitechMCPServer` (`:8100`)** ([`app/mcp_client.py`](app/mcp_client.py)) with **Django `django_*` primary → FastAPI `fastapi_*` fallback** and strict **read-only auto-execution** (write/delete/publish actions always return `requires_confirmation`).
- **Live Browser UI:** ChatGPT-style **Oshitech AI Studio** at **`GET /`** (`https://ai.oshitech.in/`).
- **No Docker:** Native Windows PowerShell scripts (`start-ai.ps1`, `start-tunnel.ps1`) + official Windows Task Scheduler guide ([`AUTOSTART_WINDOWS.md`](AUTOSTART_WINDOWS.md)).
- **Built-in PII Guard:** Prompts bhejne se pehle Aadhaar, mobile, email, card numbers, OTP & passwords automatically redact hote hain (`AI_MASK_PII=true`).
- **Built-in RAG Knowledge Base:** `app/knowledge/docs.json` + optional live public notices fetched from **Django first (fallback FastAPI)** when `use_live_notices: true`.
- **Security:** `X-AI-API-Key` constant-time auth + per-IP rate limiting + CORS + security headers.

## Folder Structure
```text
oshitech-ai/
├── app/
│   ├── main.py                # FastAPI entrypoint
│   ├── config.py              # Settings (.env)
│   ├── erp_client.py          # Django-PRIMARY -> FastAPI-fallback client
│   ├── security.py            # API key check, PII masking, rate limiter
│   ├── schemas.py             # Request/response models
│   ├── providers/
│   │   ├── base.py            # Provider interface
│   │   ├── ollama.py          # Ollama provider (+ streaming)
│   │   ├── cloudflare.py      # Cloudflare Workers AI fallback (+ streaming)
│   │   └── router.py          # Automatic failover router
│   ├── knowledge/
│   │   ├── docs.json          # Oshitech ERP + STRE RAG corpus
│   │   └── retriever.py       # Lightweight zero-dep RAG retriever
│   └── routes/
│       ├── health.py          # GET /health, /providers/status, /erp/status
│       ├── chat.py            # POST /ai/chat, /ai/chat/stream (SSE)
│       ├── writers.py         # Notice, Support Reply, Homework, Remarks, Translate
│       ├── stre.py            # POST /ai/stre/generate-mcqs
│       └── analytics.py       # POST /ai/summarize/report
├── cloudflare/
│   ├── tunnel-config.example.yml
│   └── SETUP_CLOUDFLARE.md
├── tests/test_ai_service.py
├── start-ai.ps1               # Native Windows starter (NO Docker)
├── start-tunnel.ps1           # Native Cloudflare Tunnel starter (NO Docker)
├── requirements.txt
└── .env.example
```

## Quick Start (Windows PowerShell — Without Docker)
```powershell
# 1. Ollama install karke model download karo (100% free)
ollama pull qwen2.5:3b

# 2. Oshitech AI service start karo (auto-creates .env & picks venv)
cd e:\Oshitech-Erp-Solution-main\oshitech-ai
powershell -ExecutionPolicy Bypass -File .\start-ai.ps1 -Reload
```

API Docs: `http://127.0.0.1:8200/docs`

### Expose on Cloudflare (Free HTTPS, No Docker)
```powershell
powershell -ExecutionPolicy Bypass -File .\start-tunnel.ps1 -TunnelName oshitech-ai
```
Complete setup steps: [cloudflare/SETUP_CLOUDFLARE.md](cloudflare/SETUP_CLOUDFLARE.md)

## Available Endpoints
All `/ai/*`, `/providers/status`, and `/erp/status` endpoints accept `X-AI-API-Key: <AI_SERVICE_API_KEY>`.

| Method & Path | Purpose |
|---|---|
| `GET /health` | Basic service status + backend/provider order |
| `GET /providers/status` | Live Ollama & Cloudflare Workers AI check |
| `GET /erp/status` | Live **Django (primary)** → **FastAPI (fallback)** check |
| `POST /ai/chat` | Grounded RAG chat (`use_live_notices: true` reads Django first) |
| `POST /ai/chat/stream` | SSE token-streaming chat |
| `POST /ai/draft/notice` | Notice / circular / holiday / event writer |
| `POST /ai/draft/support-reply` | Support ticket reply + intent + priority |
| `POST /ai/draft/homework` | Homework instructions + 5 practice questions |
| `POST /ai/draft/remarks` | Report card remarks + next steps |
| `POST /ai/translate` | `EN ↔ HI ↔ Hinglish` translation (preserves `{placeholders}`) |
| `POST /ai/stre/generate-mcqs` | STRE MCQs aligned with question-bank import format |
| `POST /ai/summarize/report` | Executive summary from attendance/fees/exams metrics |

## Run Tests
```powershell
e:\Oshitech-Erp-Solution-main\fast-backend\venv\Scripts\python.exe -m pytest -v
```
