# Oshitech ERP — Native Kotlin Android App (`OshitechApps`)

Production-ready **Kotlin + Jetpack Compose + Material 3** Android application for **Oshitech Education ERP** and the **STRE (Student Talent Recognition Exam)** portal — designed to connect directly to `fast-backend` (FastAPI) & `backend` (Django 5) and ready for **Google Play Store** publishing.

## Tech Stack
- **Language:** Kotlin 2.2.21 (JVM 17)
- **UI:** Jetpack Compose + Material 3 (Light & Dark mode, Edge-to-Edge API 35)
- **Navigation:** Navigation Compose (role-based portal graphs + public hub)
- **Networking:** OkHttp 4.12 + Kotlinx Serialization (CSRF double-submit, `X-Client: mobile`, single-flight Bearer refresh, automatic `next` pagination up to 50 pages)
- **Security:** Android Keystore AES-256-GCM encrypted token storage via DataStore Preferences (no deprecated `EncryptedSharedPreferences`), HTTPS-only release `network_security_config.xml`, R8 full-mode shrinking/obfuscation
- **Media & QR:** Coil 2.7 (authenticated image loader + inline SVG captcha decoder) + ZXing QR generator (ID Cards, Admit Cards, Verify Code)
- **Splash & Icons:** Android 12+ SplashScreen API + Adaptive Icons (`mipmap-anydpi-v26`) using official Oshitech brand assets

## Complete Module Coverage

### Public Services (No Login Required)
- **Portal Select** (all 8 portals + public shortcuts + dark/light toggle)
- **Public Hub** (live platform overview stats, public notices, privacy/terms/demo/plans links)
- **STRE Public Portal** (live exam info, registration status, admit card, results, roll number verification, public notices)
- **Verify School ID Card** (code lookup + QR display)
- **Contact & Support** (new enquiry with captcha/Turnstile + ticket tracking)

### Authentication & Account
- **Login** for all 8 roles with inline SVG captcha, Cloudflare Turnstile WebView widget, optional authenticator/recovery code, and **2-step Admin Email OTP (HTTP 202)**
- **Forgot Password** (email OTP request + confirm)
- **Self-Registration** (Student & Teacher: school code lookup → email OTP → profile submit)
- **My Profile** (view/edit, photo upload, teacher public toggle, dark mode, sign out)
- **Change Password** & **In-App Notifications** (mark read)

### All 8 Portals
1. **Student (14 modules):** Home, Attendance, Timetable, Homework, Fees, Exams, Admit Cards (QR), Results, Report Card (total/percentage/grade A1–E/share), ID Card (QR), Leave, Notices, Library, Rate Teachers
2. **Parent (6 modules):** Multi-child Family Overview, ID Cards, Admit Cards, Communication Hub, Teacher Appointments (PTM), Notifications
3. **Teacher (12 modules):** Home, My Classes, My Students, **Diff-only Daily Attendance** (loads saved records & remarks and sends only changed entries), Homework, Bulk Marks Entry, Teaching Schedule, Leave, Notices, ID Card, Library, Communication Hub
4. **Accountant (4 modules):** Home (today/month/due/overdue), Fee Structures (+ generate invoices), Fee Invoices (status filters & search), Fee Payments (record cash/UPI/card/bank/cheque + receipts)
5. **Exam Controller (5 modules):** Home, Manage Exams (create, generate admit cards, publish/unlock results), Exam Schedules, Bulk Marks Entry, Admit Cards (search & revoke)
6. **School Admin & Super Admin (23+ modules):** KPI Dashboard, Teachers CRUD, Students CRUD, Academics Setup (+ one-click Class 1–12 seed), School Attendance (diff-only save), Fees & Invoices, Exams & Results, Notices, ID Cards (reissue/revoke), Library (books + returns), Communication Hub, Teacher Ratings, Parent Access, Promote Students (+ undo), Student Documents (Bonafide / TC), Import Students (CSV/Excel dry-run), Scheduled Reports, Support Inbox (+ reply & resolve), Audit Logs, Security & Alerts (acknowledge), Admin Sign-In Activity, Accounts Staff (Super Admin), Subscription Plans (Super Admin), plus **Transport, Inventory & Payroll** from FastAPI
7. **STRE Exam Admin (6 modules):** Dashboard, Exams (create/toggle open), Registrations (stats, filters, mark paid, issue & send admit card), Results (marks entry, merit list, publish/unpublish), Support Tickets (filter, reply & resolve), Notices (create/delete)

## Build & Run Commands (Windows PowerShell)

```powershell
# Set JAVA_HOME if not already in PATH
$env:JAVA_HOME = "C:\Program Files\Eclipse Adoptium\jdk-17.0.18.8-hotspot"

cd E:\Oshitech-Erp-Solution-main\OshitechApps

# Run unit tests
.\gradlew.bat testDebugUnitTest

# Build Debug APK (emulator default: https://10.0.2.2:8443/fast-api)
.\gradlew.bat assembleDebug

# Build Production Release App Bundle (.aab) for Google Play Store (Dual Backend: FastAPI + Django)
.\gradlew.bat bundleRelease `
  -PfastApiBaseUrl=https://oshitech.in/fast-api `
  -PdjangoBaseUrl=https://oshitech.in `
  -PwebBaseUrl=https://oshitech.in `
  -PturnstileSiteKey=<YOUR_PRODUCTION_TURNSTILE_SITE_KEY>
```

> **Dual Backend (Django Primary + FastAPI Failover):** Tap the server icon on Portal Select or **Backend Status** inside Profile to switch between **Auto (Django Primary → FastAPI failover)**, **Django Only**, and **FastAPI Only**, and run live PostgreSQL/Redis health checks with latency & release version. In **Debug builds**, you can also override both URLs right from that screen. In **Release builds**, only HTTPS is permitted (`usesCleartextTraffic="false"`).

See [PLAY_STORE_GUIDE.md](PLAY_STORE_GUIDE.md) for the complete Play Store publishing checklist.
