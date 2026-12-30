# ERP audit checklist

**29 December 2026 · base commit d1d272b · local working tree included**

Pehle fee collection, STRE totals aur mobile attendance check karein. In teen flows mein reports galat ho sakti hain ya saved attendance badal sakti hai. P1 items ko affected flow release karne se pehle verify karein. P2 items workflow, performance aur maintenance ke liye hain. Khule checkboxes par kaam pending hai.

## P1 · Pehle ye check karein

- [x] **01 · FastAPI fee collection aur CSV school-wise verify hue. Scoped IDs select kiye. School A ka net Rs 90, B ka aaj ka refund -Rs 10 aur empty school Rs 0. B ki purani payment ka refund export mein bhi aaya.**
- [x] **02 · FastAPI STRE totals fix hue. Do exams par ek exam ke 4 registrations, Rs 300 collected, 4 failed emails aur 1 failed payment verify hue.**
- [x] **03 · Mobile attendance save ab existing daily records & remarks load karta hai aur sirf changed entries bhejta hai.** `TeacherAttendanceScreen.tsx`, `AdminAttendanceScreen.tsx` aur `mobile/tests/mobile-api.test.cjs` / `mobile-screens.test.cjs` fix aur verify hue (452/452 mobile tests pass). Physical device verification pending.
- [ ] **04 · Web STRE mein Confirmed aur alert ab login_eligible count use karte hain. Pending · paid · admit issued ka browser polling test pending hai.**
- [ ] **05 · FastAPI status filter pagination se pehle lagta hai. 200 paid rows ke baad overdue invoice pehle filtered page par mila. Count 1 aur next null tha. Mobile payment picker ka device test pending hai.**
- [x] **06 · Dono backends mein effective document type se validation fix hua. Django existing aur legacy Aadhaar par invalid number-only edit reject karta hai. FastAPI handler ke 5 invalid edit cases HTTP 400 ke saath reject hue.**
- [ ] **07 · STRE deployment ke liye teen migrations Git mein untracked hain.** `backend/apps/stre/migrations/0034_stre_id_proof.py`, `0035_alter_streregistration_id_proof_type.py`, `0036_alter_streregistration_government_id_label.py` local disk par hain. Dono backend models naye columns use karte hain. Release commit mein dependency chain include karein. Fresh PostgreSQL aur 0033 se upgrade, purane candidate ka admit card aur naya registration verify karein. Production mein kaunsi migrations applied hain, pending verification.

## P2 · Functional gaps aur maintenance

- [x] **08 · Django legacy Aadhaar field validation fix hua. Multiple invalid fields ka test aur number-only edit regression pass hue.**
- [x] **09 · Mobile `fetchPage` ab `next` pagination links automatically follow karta hai (silent truncation fixed).** `mobile/src/api/client.ts` mein `nextApiPath` + `fetchPage` loop (max 50 pages, exceed hone par explicit error) add hua. TypeScript + 452/452 mobile tests pass. 201 students / 101 homework device test pending.
- [x] **10 · Web attendance ab sab pages (`fetchAllPages`) load karta hai aur incomplete/failed fetch par save block karta hai.** `frontend/src/app/(portal)/attendance/page.tsx` mein classrooms, students aur existing marks paginated load hote hain, request sequence guard (`loadSeqRef`) rapid date/class switching stale responses drop karta hai aur `loadFailed` par save disabled hai. TypeScript + Vitest (154/154) pass. 201st student browser check pending.
- [ ] **11 · Pending aur failed stats ab filtered scope use karte hain. FastAPI paid-only filter par pending failures 0 aur collected Rs 100 verify hue. Web search aur subject UI check pending hai.**
- [x] **12 · FastAPI invoice list, summary aur pending CSV se N+1 queries hata di gayin.** `fast-backend/app/campus/fees_router.py` mein `_invoices_out_bulk` grouped `FeePayment`, grouped `FeeAdjustment`, open `FeeCheckout` aur joined `Student`/`User` use karta hai (constant queries regardless of row count). `fast-backend/app/campus/fee_checkout_router.py` pending CSV ab `_invoices_out_bulk` + bulk `School` lookup use karta hai. FastAPI pytest (88 passed, 7 subtests) pass.
- [x] **13 · STRE admin UI ab exam list failure aur background polling failure clearly dikhati hai.** `frontend/src/app/(portal)/stre-admin/registrations/page.tsx` mein exam list error + retry banner, manual load error par fake zero wipe hataya gaya, aur polling fail hone par last successful data stale label + retry button ke saath rehta hai. TypeScript + Vitest (154/154) pass. Offline → reconnect browser check pending.
- [x] **14 · Mobile CJS tests ke liye Node global configure hua. ESLint, TypeScript aur 448 tests pass hue.**
- [x] **15 · PostgreSQL-only setup verify hua.** Django aur FastAPI dono PostgreSQL require karte hain. `README.md` mein local setup update hua. Fresh PostgreSQL test database par original STRE migration 0017 aur baaki migrations complete hui. Registration validation failure item 08 mein hai.
  - [x] README:9 updated to Next.js 15 to match `frontend/package.json`.
- [x] **16 · `production-readiness.ps1` ab backup age, `pg_restore --list`, live process PID + `startTimeTicks` aur `auto-submit-heartbeat` freshness check karta hai.** Parse clean aur live run par 5/6 checks PASS hue; stale backup (`oshitech-20261220-144858.dump`, 219.8 h old) par correctly FAIL hua. FastAPI service routing alag se confirm karein.
- [x] **17 · CI release gate workflow aur direct STRE ID-proof tests add hue.** `.github/workflows/ci.yml` (Django migrations/check/PG tests, FastAPI pytest, web tsc/tests/build, mobile tsc/lint/tests), `backend/apps/stre/test_id_proof.py` aur `fast-backend/tests/test_stre_id_proof.py` add aur verified hue.

## Scan aur test evidence

**29 December 2026 · Pehle audit ka snapshot**

- Local PostgreSQL par `migrate --check` pass hua. STRE 0034, 0035 aur 0036 teeno applied hain. Ye migration files abhi Git mein untracked hain. Item 07 ka release check pending hai.
- 13 tracked PowerShell scripts parse hue. Local readiness ke 5 checks pass hue. State file ke Django, Next.js, Celery worker aur Beat process IDs, executable paths aur start times match hue. Worker task delivery abhi pending hai.
- Item 16 mein backup age ka gap confirm hua. Readiness ke `oshitech-*.dump` pattern se milne wala latest backup 20 December ka tha, lagbhag 9 din purana. `pg_restore --list` ne 795 entries padhi. Full restore pending hai.
- Project source, dependency manifests, hidden configuration aur environment files mein SQLite ka koi active reference nahi mila. Local database file scan mein 0 matches the. Installed libraries aur generated build caches source scan se exclude kiye.

Snapshot mein 1,027 tracked + non-ignored untracked files mile. Extension-based scan mein 1,019 Python, JS/TS, PowerShell, shell aur YAML files enumerate ki. Django 312, FastAPI 164, web 231, mobile 93, local infrastructure 14 aur root 5. Python sources parse hue. 82 Next.js page files aur 73 mobile screen files mile. Source scan mein school, accounts, academics, teachers, students, attendance, exams, fees, subscriptions, STRE, support aur deployment code shamil tha. Findings targeted code review, automated checks aur local tests par based hain. Local edits aur migrations scan mein shamil the.

| Check | Result |
|---|---|
| Django system check, migration graph, makemigrations --check --dry-run | System check clean, graph conflicts 0, model drift detect nahi hua. Local migrations included. |
| PostgreSQL connectivity | Django aur FastAPI dono par SELECT 1 successful. Dono URL checks ne blank, SQLite aur MySQL inputs reject kiye. |
| Django PostgreSQL suite | 358 tests pass. Original migrations, temporary DB, test password hasher, in-memory email aur eager Celery. |
| Django diagnostic run without migrations | 2 extra errors ka cause missing ticket counter seed tha. Migration 0016 ke saath support aur objection tests pass hue. |
| FastAPI pytest | 294 tests aur 7 subtests pass. Dedicated PostgreSQL/Redis auth test alag se pass hua. |
| Web | TypeScript pass, Vitest 24 files, 154 tests pass. |
| Mobile | TypeScript, 448 tests aur ESLint pass. |
| Route sampling | 237 distinct candidate paths ko Django resolver se compare kiya. 2 variable actions ko actual value chahiye. Mobile client ke 99 distinct path templates ko FastAPI ke 296 OpenAPI paths se match kiya. Stats query suffix ko query string maana. Path match se request payload, role aur response verify hona baaki hai. |
| Git | git diff --check pass. Recheck ke waqt 26 tracked files modified aur 3 STRE migrations untracked thi. |

## Staging verification checklist

- [x] Synthetic PostgreSQL 17 backup aur media ZIP restore kiye. STRE 0033 se 0036 upgrade, legacy record, photo path aur restored photo ka SHA-256 verify hua. Django suite rerun aur dedicated FastAPI PostgreSQL/Redis login, OTP, refresh, password change aur logout pass hue. OTP email test mailbox mein capture hua.
- [x] Django API par 2 schools aur 8 roles ke 16 login flows pass hue. Admin OTP, profile, refresh, logout aur logout ke baad 401 verify hua. Dono school admins ko apne courses mile aur doosre school ke course par 404 aaya.
- [x] Redis 5 par Celery Beat se 5 synthetic tasks worker ne execute kiye. Redis binding compatibility, FastAPI OTP cache aur PostgreSQL INET mapping fix hui.
- [x] STRE isolated API drill mein 100, 250, 500 aur 1,000 candidates ke cohorts pass hue. 16 parallel workers, 1,850 snapshots, submissions aur correct scores. Test ne synthetic session deadlines advance ki. 1,000 cohort 190.35 seconds mein complete hua.
- [x] Next.js production build dashboard update ke baad bhi pass hua. Headless Chrome mein login, STRE aur forgot-password ke 390 aur 1366 px render checks pass hue.
- [ ] Existing database ki isolated copy aur media ka full restore, actual scheduler jobs aur staging HTTP load verify karein.
  - Partial verify (29 Dec): `pg_dump`/`pg_restore` temp DB par **96 tables, 142 migrations (STRE 0033–0036), 10 STRE rows, 10/10 photos & 5/5 signatures** verified (temp DB dropped). **Blockers found:** `erp` user ko `public.replication_test` / `replication_test_id_seq` permission nahi hai (`pg_dump` fail hota hai jab tak exclude na ho), aur restore me `CREATE PUBLICATION ... FOR ALL TABLES` warning aayi. Sab **11/11 Celery Beat tasks** autodiscover me registered hain. `isolated_read_test.py --quick`: 24/24 (8 conc, p95 898 ms) aur 48/48 (16 conc, p95 2101 ms) HTTP 200. Full proxy-path staging load aur `replication_test` backup fix pending.
- [ ] Student import, parent linking, class assignment, attendance, leave, homework, timetable, marks lock, regrade, promotion aur report cards ke browser aur device workflows verify karein.
  - Partial verify (29 Dec): Django PostgreSQL suite (`apps.stre`, `apps.campus.test_fee_checkout_phonepe`, `apps.students`, `apps.attendance`, `apps.academics`, `apps.exams`) **204/204 passed (60.2 s)**. Authenticated live browser aur physical device click-through pending.
- [ ] Fees aur STRE payment provider sandbox mein success, cancellation, retry, duplicate callback, refund aur receipt reconciliation verify karein.
  - Partial verify (29 Dec): Mocked tests pass — Django PhonePe/STRE suite + FastAPI `test_fee_checkout.py` & `test_phonepe.py` (**41 passed**). **Blocked locally:** dono `.env` files me `PHONEPE_ENV=production` hai (sandbox credentials missing), aur `fast-backend/.env` me `PHONEPE_WEBHOOK_USERNAME`/`PASSWORD` missing hain.
- [ ] STRE document types, print preview, admit card, exam reconnect, auto-submit, results, objection aur email queue ka browser flow verify karein.
  - Partial verify (29 Dec): Django `apps.stre` tests pass, public routes (`/stre`, `/stre/status`, `/stre/admit-card`, `/stre/result`, `/stre/exam`) HTTP `200`, `stre_auto_submit_expired` heartbeat live (`17:45:02`), aur fixed signature print layout headless Chrome screenshot me verified (zero overlap). Live `frontend/.next` rebuild aur full interactive browser flow pending.
- [x] Android 35 ke fresh x86_64 emulator par local QA APK install aur cold launch pass hua. App 10 seconds baad foreground mein thi. Windows par generated CMake/Ninja paths shorten kiye, C++ linker flags set kiye aur app native libraries manually compile karke Gradle packaging ki. QA APK loopback endpoint use karta hai.
- [ ] Clean Android release build, physical device, offline retry, camera, uploads, downloads, print layout aur SMTP delivery verify karein.
  - Blocked locally (29 Dec): `adb` SDK path par mila (`%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe`), JDK 17 present, lekin `adb devices` empty hai (koi physical device/emulator connected nahi) aur live SMTP test delivery ke liye authorized test recipient required hai.
