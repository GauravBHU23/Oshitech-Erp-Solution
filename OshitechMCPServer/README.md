# Oshitech MCP Server

Node.js + TypeScript Model Context Protocol (MCP) server for **Oshitech Education ERP**, running on **Port `8100`**.

It exposes MCP tools to AI clients (ChatGPT, Claude, MCP Inspector, etc.) and routes requests to **two separate API services**:

| Service | Backend URL | Port | Tools | Responsibility |
| --- | --- | --- | --- | --- |
| **Django API Service** (`src/services/djangoService.ts`) | `DJANGO_API_URL` | `8000` | 146 | Full 1:1 parity — Core ERP, Auth/Auto-Refresh & Admin OTP, Academics, Students/ID Cards/Parent Portal/Promotions, Fees & Reports, Attendance, Exams & Admit Cards, Timetable, Homework, Library, Transport, Inventory, Payroll, Communication, Support, Subscriptions, Analytics, Audit, Security & STRE |
| **FastAPI Service** (`src/services/fastapiService.ts`) | `FASTAPI_API_URL` | `8001` | 146 | Full 1:1 parity — Core ERP, Auth/Auto-Refresh & Admin OTP, Academics, Students/ID Cards/Parent Portal/Promotions, Fees & Reports, Attendance, Exams & Admit Cards, Timetable, Homework, Library, Transport, Inventory, Payroll, Communication, Support, Subscriptions, Analytics, Audit, Security & STRE |

## Folder Structure

```text
OshitechMCPServer/
├── package.json
├── tsconfig.json
├── .env.example
└── src/
    ├── config.ts                    # Environment & URL configuration
    ├── index.ts                     # HTTP Streamable MCP Server (Port 8100) + --stdio mode
    ├── server.ts                    # Registers Django & FastAPI tools + routing resource
    ├── auth/
    │   ├── sessionManager.ts        # In-memory JWT cache + single-flight auto-refresh on 401
    │   └── tokenContext.ts          # Per-request auth isolation (AsyncLocalStorage) + session fallback
    ├── services/
    │   ├── httpClient.ts            # Shared HTTP client with timeouts & error formatting
    │   ├── djangoService.ts         # Django API Service (Port 8000)
    │   └── fastapiService.ts        # FastAPI Service (Port 8001)
    ├── tools/
    │   ├── registerBackendTools.ts  # Shared registrar defining 58 core + session tools once
    │   ├── registerExtendedTools.ts # Shared registrar defining 88 extended ERP module tools once
    │   ├── djangoTools.ts           # Registers 146 django_* tools -> Django (:8000)
    │   └── fastapiTools.ts          # Registers 146 fastapi_* tools -> FastAPI (:8001)
    └── utils/
        └── format.ts                # MCP response/error formatting helpers
├── tests/
│   └── mcp.integration.test.ts      # TypeScript integration test suite (mock Django & FastAPI + MCP client)
├── clients/
│   ├── claude_desktop_config.json   # Claude Desktop (stdio) setup
│   ├── cursor_mcp.json              # Cursor / HTTP MCP client setup
│   └── CLIENTS.md                   # ChatGPT / Claude / Cursor / Inspector setup guide
├── Dockerfile                       # Multi-stage production container build (Node 22 Alpine)
└── docker-compose.yml               # Standalone compose deployment on Port 8100
```

## Setup & Run (Pure TypeScript — No JS Build Output)

```powershell
cd E:\Oshitech-Erp-Solution-main\OshitechMCPServer
copy .env.example .env
npm install
npm run typecheck
npm start
```

Run tests:
```powershell
npm test
```

Development mode (auto-reload):
```powershell
npm run dev
```

Stdio mode (for local desktop MCP clients like Claude Desktop):
```powershell
npm run start:stdio
```

## Endpoints (HTTP Mode)

- `GET  http://127.0.0.1:8100/` — **Oshitech MCP Control Center** (responsive, animated interactive playground & live architecture flow)
- `POST http://127.0.0.1:8100/mcp` — Streamable HTTP MCP endpoint
- `GET  http://127.0.0.1:8100/health` — MCP server health + live Django (`:8000`) & FastAPI (`:8001`) probes
- `GET  http://127.0.0.1:8100/info` — Complete tool-to-backend routing map

## Authentication

Pass ERP credentials on each MCP request via either:
- `Authorization: Bearer <access_token>` (recommended; works with both Django & FastAPI)
- `X-ERP-Token: <access_token>`
- `Cookie` (+ `X-CSRFToken` for unsafe methods)

For local `stdio` clients, set `OSHITECH_ACCESS_TOKEN` in `.env`.
Optionally set `MCP_API_KEY` in `.env` to require `x-mcp-api-key` on HTTP `/mcp` requests.

## Tool Routing Summary (Exact 1:1 Parity — 292 Total Tools)

Both prefixes (`django_*` on Port `8000` and `fastapi_*` on Port `8001`) expose the exact same **146 tools** via `src/services/erpBaseService.ts`, `src/tools/registerBackendTools.ts`, and `src/tools/registerExtendedTools.ts`:
- **Health, Auth & Auto-Refresh Session (15):** `health_check`, `get_login_csrf`, `get_login_captcha`, `login`, `verify_admin_login_otp`, `resend_admin_login_otp`, `refresh_token`, `logout`, `session_status`, `set_session_tokens`, `clear_session_tokens`, `get_current_user`, `get_login_activity`, `list_admin_logins`, `change_password`
- **Accounts & Users (8):** `get_profile`, `update_profile`, `get_notification_preferences`, `update_notification_preferences`, `list_users`, `manage_user_status`, `list_registration_requests`, `review_registration_request`
- **Academics (10):** `list_schools`, `list_classrooms`, `list_academic_years`, `create_academic_year`, `list_courses`, `create_course`, `list_subjects`, `create_subject`, `list_teaching_assignments`, `create_teaching_assignment`
- **Students, ID Cards, Parent Portal & Promotions (16):** `search_students`, `get_student`, `create_student`, `update_student`, `list_id_cards`, `verify_id_card`, `reissue_id_card`, `revoke_id_card`, `issue_missing_id_cards`, `get_student_records`, `get_parent_portal`, `list_parent_links`, `promote_students`, `list_promotions`, `undo_promotion`, `get_student_import_status`
- **Fees & Reports (12):** `list_fee_structures`, `create_fee_structure`, `generate_fee_invoices`, `list_fee_invoices`, `get_fee_invoice_summary`, `create_fee_invoice`, `update_fee_invoice`, `list_fee_payments`, `record_fee_payment`, `get_fee_collection_analytics`, `export_pending_fees_report`, `export_fee_collection_report`
- **Attendance (3):** `list_attendance`, `get_attendance_summary`, `mark_attendance`
- **Exams & Admit Cards (11):** `list_exams`, `list_exam_schedules`, `create_exam_schedule`, `list_admit_cards`, `generate_admit_cards`, `verify_admit_card`, `revoke_admit_card`, `list_exam_results`, `publish_exam_results`, `unlock_exam_results`, `bulk_save_exam_results`
- **Campus ERP (29):** Notices CRUD, Leave CRUD, Timetable, Homework, Library Books/Loans/Return, Transport Vehicles/Routes/Stops/Assignments, Inventory Items/Transactions, Salary Structures/Payroll Runs/Process/Payslips, Parent-Teacher Appointments
- **Core, Comms, Teachers & Subscriptions (13):** `list_teachers`, `get_my_teacher_ratings`, `get_admin_teacher_ratings`, `get_communication_hub`, `publish_communication`, `list_notifications`, `mark_notifications_read`, `list_support_requests`, `create_support_request`, `get_public_overview`, `get_subscription_catalog`, `get_subscription_me`, `get_subscription_usage`
- **Analytics, Audit, Security & STRE (29):** `get_admin_analytics_overview`, Scheduled Reports CRUD, Audit Logs + Export, Security Events/Alerts/Acknowledge, STRE Dashboard/Email Summary/Email Logs/Support Counts/Export, STRE Exams/Exam Slots/Subjects/Question Bank/Registrations/Exam Attendance (Online & Offline)/Fee Payments Ledger/Results/Publish/Support/Notices/Feedback/Online Monitor
