import type { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";

import type { BackendServiceName, ErpApiService } from "../services/erpBaseService.ts";
import { formatError, formatSuccess } from "../utils/format.ts";
import { EXTENDED_TOOL_SUFFIXES, registerExtendedBackendTools } from "./registerExtendedTools.ts";

const READ_ONLY = { readOnlyHint: true, openWorldHint: false } as const;
const WRITE_SAFE = { readOnlyHint: false, destructiveHint: false, openWorldHint: false } as const;
const DESTRUCTIVE = { readOnlyHint: false, destructiveHint: true, openWorldHint: false } as const;

export const SHARED_TOOL_SUFFIXES = [
  "health_check",
  "get_login_csrf",
  "get_login_captcha",
  "login",
  "refresh_token",
  "logout",
  "session_status",
  "set_session_tokens",
  "clear_session_tokens",
  "get_current_user",
  "search_students",
  "get_student",
  "create_student",
  "update_student",
  "list_users",
  "manage_user_status",
  "list_fee_structures",
  "create_fee_structure",
  "generate_fee_invoices",
  "list_fee_invoices",
  "get_fee_invoice_summary",
  "create_fee_invoice",
  "update_fee_invoice",
  "list_fee_payments",
  "record_fee_payment",
  "get_fee_collection_analytics",
  "export_pending_fees_report",
  "export_fee_collection_report",
  "list_attendance",
  "get_attendance_summary",
  "mark_attendance",
  "list_teachers",
  "list_schools",
  "list_classrooms",
  "list_exams",
  "list_exam_results",
  "list_notices",
  "create_notice",
  "update_notice",
  "delete_notice",
  "list_leave_requests",
  "create_leave_request",
  "approve_leave_request",
  "reject_leave_request",
  "get_admin_analytics_overview",
  "list_scheduled_reports",
  "create_scheduled_report",
  "update_scheduled_report",
  "delete_scheduled_report",
  "list_audit_logs",
  "export_audit_logs_report",
  "list_security_events",
  "list_security_alerts",
  "acknowledge_security_alert",
  "get_stre_dashboard_analytics",
  "get_stre_email_logs_summary",
  "get_stre_support_counts",
  "export_stre_registrations_report",
] as const;

export function buildToolNames(prefix: BackendServiceName): string[] {
  return [...SHARED_TOOL_SUFFIXES, ...EXTENDED_TOOL_SUFFIXES].map((suffix) => `${prefix}_${suffix}`);
}

export function registerBackendTools(
  server: McpServer,
  serviceKey: BackendServiceName,
  service: ErpApiService,
  displayLabel: string,
): void {
  const name = (suffix: (typeof SHARED_TOOL_SUFFIXES)[number]) => `${serviceKey}_${suffix}`;
  const desc = (text: string) => `[${displayLabel}] ${text}`;

  const run = async (fn: () => Promise<unknown>) => {
    try {
      return formatSuccess(serviceKey, await fn());
    } catch (error) {
      return formatError(serviceKey, error);
    }
  };

  // ---- Health ----
  server.tool(name("health_check"), desc("Check health and version of the backend."), {}, READ_ONLY, () =>
    run(() => service.healthCheck()),
  );

  // ---- Auth ----
  server.tool(name("get_login_csrf"), desc("Auth: fetch a CSRF cookie/token before calling login."), {}, READ_ONLY, () =>
    run(() => service.getLoginCsrf()),
  );

  server.tool(
    name("get_login_captcha"),
    desc("Auth: fetch a login captcha challenge (id + SVG) required by login."),
    {},
    READ_ONLY,
    () => run(() => service.getLoginCaptcha()),
  );

  server.tool(
    name("login"),
    desc("Auth: sign in using email, password, and captcha (mobile token mode). Returns JWT access/refresh tokens."),
    {
      email: z.string().email().describe("User email address"),
      password: z.string().min(1).describe("User password"),
      captcha_id: z.string().min(1).describe("Captcha UUID"),
      captcha: z.string().min(1).describe("Captcha text solved by the user"),
      portal_role: z
        .enum([
          "super_admin",
          "school_admin",
          "accountant",
          "teacher",
          "student",
          "parent",
          "exam_controller",
          "stre_admin",
        ])
        .optional()
        .describe("Optional portal role filter"),
      authenticator_code: z.string().optional().describe("Optional admin MFA/recovery code"),
      turnstile_token: z.string().optional().describe("Optional Turnstile token if enabled"),
      csrf_token: z.string().optional().describe("Optional CSRF token (auto-fetched if omitted)"),
    },
    WRITE_SAFE,
    (args) => run(() => service.login(args)),
  );

  server.tool(
    name("refresh_token"),
    desc("Auth: exchange a refresh token for a new access token and update the in-memory session."),
    { refresh: z.string().min(1).optional().describe("Optional JWT refresh token (uses stored session token if omitted)") },
    WRITE_SAFE,
    ({ refresh }) => run(() => service.refreshToken(refresh)),
  );

  server.tool(
    name("logout"),
    desc("Auth: revoke the active ERP session and clear the in-memory token cache."),
    { refresh: z.string().optional().describe("Optional JWT refresh token to blacklist") },
    WRITE_SAFE,
    ({ refresh }) => run(() => service.logout(refresh)),
  );

  server.tool(
    name("session_status"),
    desc("Auth: inspect in-memory/env auto-refresh session status (booleans only — never returns raw tokens)."),
    {},
    READ_ONLY,
    async () => formatSuccess(serviceKey, service.getSessionStatus()),
  );

  server.tool(
    name("set_session_tokens"),
    desc("Auth: load JWT access/refresh tokens into memory for automatic 15-minute refresh (no .env edit needed)."),
    {
      access: z.string().min(1).optional().describe("ERP JWT access token"),
      refresh: z.string().min(1).optional().describe("ERP JWT refresh token (enables auto-refresh)"),
    },
    WRITE_SAFE,
    async ({ access, refresh }) => formatSuccess(serviceKey, service.setSessionTokens(access, refresh)),
  );

  server.tool(
    name("clear_session_tokens"),
    desc("Auth: clear cached JWT tokens from memory."),
    {},
    WRITE_SAFE,
    async () => formatSuccess(serviceKey, service.clearSessionTokens()),
  );

  server.tool(
    name("get_current_user"),
    desc("Fetch the currently authenticated ERP user profile and session info."),
    {},
    READ_ONLY,
    () => run(() => service.getCurrentUser()),
  );

  // ---- Students CRUD ----
  server.tool(
    name("search_students"),
    desc("Search and filter students by name, email, admission number, roll number, class, or status."),
    {
      search: z.string().optional(),
      classroom: z.string().uuid().optional(),
      class_level: z.string().optional(),
      gender: z.string().optional(),
      is_active: z.boolean().optional(),
      page: z.number().int().positive().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.searchStudents(args)),
  );

  server.tool(
    name("get_student"),
    desc("Get detailed information for a specific student by UUID."),
    { student_id: z.string().uuid().describe("Student UUID") },
    READ_ONLY,
    ({ student_id }) => run(() => service.getStudentById(student_id)),
  );

  server.tool(
    name("create_student"),
    desc("Student Management: create a new student admission and login account (admin only)."),
    {
      email: z.string().email(),
      first_name: z.string().min(1),
      last_name: z.string().optional(),
      password: z.string().optional(),
      admission_no: z.string().min(1),
      roll_no: z.string().optional(),
      class_level: z.string().min(1),
      classroom: z.string().uuid().nullable().optional(),
      date_of_birth: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      gender: z.enum(["M", "F", "O", ""]).optional(),
      father_name: z.string().min(1),
      mother_name: z.string().min(1),
      guardian_phone: z.string().optional(),
      blood_group: z.string().optional(),
      address: z.string().optional(),
      is_active: z.boolean().optional(),
    },
    WRITE_SAFE,
    (args) => run(() => service.createStudent(args)),
  );

  server.tool(
    name("update_student"),
    desc("Student Management: partially update an existing student record (admin only)."),
    {
      student_id: z.string().uuid(),
      email: z.string().email().optional(),
      first_name: z.string().min(1).optional(),
      last_name: z.string().optional(),
      admission_no: z.string().min(1).optional(),
      roll_no: z.string().optional(),
      class_level: z.string().optional(),
      classroom: z.string().uuid().nullable().optional(),
      date_of_birth: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      gender: z.enum(["M", "F", "O", ""]).optional(),
      father_name: z.string().optional(),
      mother_name: z.string().optional(),
      guardian_phone: z.string().optional(),
      blood_group: z.string().optional(),
      address: z.string().optional(),
      is_active: z.boolean().optional(),
    },
    WRITE_SAFE,
    ({ student_id, ...payload }) => run(() => service.updateStudent(student_id, payload)),
  );

  // ---- Users ----
  server.tool(
    name("list_users"),
    desc("User Management: list accounts with role counts, search, and role filtering (admin only)."),
    {
      search: z.string().optional(),
      role: z
        .enum([
          "super_admin",
          "school_admin",
          "accountant",
          "teacher",
          "student",
          "parent",
          "exam_controller",
          "stre_admin",
        ])
        .optional(),
      page: z.number().int().positive().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.listUsers(args)),
  );

  server.tool(
    name("manage_user_status"),
    desc("User Management: block or unblock a user's portal access (admin only)."),
    {
      user_id: z.string().uuid(),
      action: z.enum(["block", "unblock"]),
    },
    WRITE_SAFE,
    ({ user_id, action }) => run(() => service.manageUserStatus(user_id, action)),
  );

  // ---- Fees CRUD & Reports ----
  server.tool(
    name("list_fee_structures"),
    desc("Fee Management: list class-wise fee structures."),
    { page: z.number().int().positive().optional() },
    READ_ONLY,
    ({ page }) => run(() => service.listFeeStructures(page)),
  );

  server.tool(
    name("create_fee_structure"),
    desc("Fee Management: create a class-wise fee structure (admin only)."),
    {
      name: z.string().min(1).max(150),
      academic_year: z.string().uuid().nullable().optional(),
      class_level: z.string().optional(),
      amount: z.number().positive(),
      due_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
      description: z.string().max(300).optional(),
      is_active: z.boolean().optional(),
      school: z.string().uuid().nullable().optional(),
    },
    WRITE_SAFE,
    (args) => run(() => service.createFeeStructure(args)),
  );

  server.tool(
    name("generate_fee_invoices"),
    desc("Fee Management: generate invoices for all eligible students from a fee structure (admin only)."),
    { structure_id: z.string().uuid() },
    WRITE_SAFE,
    ({ structure_id }) => run(() => service.generateFeeInvoices(structure_id)),
  );

  server.tool(
    name("list_fee_invoices"),
    desc("Fee Management: list student fee invoices with optional status filter."),
    {
      status: z.enum(["paid", "partial", "unpaid", "overdue"]).optional(),
      student: z.string().uuid().optional(),
      page: z.number().int().positive().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.listFeeInvoices(args)),
  );

  server.tool(
    name("get_fee_invoice_summary"),
    desc("Fee Management: get billed/paid/balance invoice summary totals."),
    {
      status: z.enum(["paid", "partial", "unpaid", "overdue"]).optional(),
    },
    READ_ONLY,
    ({ status }) => run(() => service.getFeeInvoiceSummary(status)),
  );

  server.tool(
    name("create_fee_invoice"),
    desc("Fee Management: create a fee invoice for a student (fee staff only)."),
    {
      student: z.string().uuid(),
      title: z.string().min(1).max(150),
      amount: z.number().positive(),
      discount: z.number().min(0).optional().default(0),
      fine: z.number().min(0).optional().default(0),
      due_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
      notes: z.string().max(300).optional(),
      school: z.string().uuid().nullable().optional(),
    },
    WRITE_SAFE,
    (args) => run(() => service.createFeeInvoice(args)),
  );

  server.tool(
    name("update_fee_invoice"),
    desc("Fee Management: update an existing fee invoice."),
    {
      invoice_id: z.string().uuid(),
      student: z.string().uuid().optional(),
      title: z.string().min(1).max(150).optional(),
      amount: z.number().positive().optional(),
      discount: z.number().min(0).optional(),
      fine: z.number().min(0).optional(),
      due_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      notes: z.string().max(300).optional(),
    },
    WRITE_SAFE,
    ({ invoice_id, ...payload }) => run(() => service.updateFeeInvoice(invoice_id, payload)),
  );

  server.tool(
    name("list_fee_payments"),
    desc("Fee Management: list recorded fee payments and receipts."),
    { page: z.number().int().positive().optional() },
    READ_ONLY,
    ({ page }) => run(() => service.listFeePayments(page)),
  );

  server.tool(
    name("record_fee_payment"),
    desc("Fee Management: record a fee payment against an invoice (admin/accountant only)."),
    {
      invoice: z.string().uuid(),
      amount: z.number().positive(),
      paid_on: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      mode: z.enum(["cash", "upi", "card", "bank", "cheque"]).optional().default("cash"),
      reference: z.string().max(100).optional(),
      school: z.string().uuid().nullable().optional(),
    },
    WRITE_SAFE,
    (args) => run(() => service.recordFeePayment(args)),
  );

  server.tool(
    name("get_fee_collection_analytics"),
    desc("Advanced Analytics: get net fee collection totals for today and this month."),
    {},
    READ_ONLY,
    () => run(() => service.getFeeCollectionAnalytics()),
  );

  server.tool(
    name("export_pending_fees_report"),
    desc("Specialized Reports: export pending/unpaid school fees report as CSV."),
    {},
    READ_ONLY,
    () => run(() => service.exportPendingFeesReportCsv()),
  );

  server.tool(
    name("export_fee_collection_report"),
    desc("Specialized Reports: export fee collection report CSV for a date range."),
    {
      start: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
      end: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
    },
    READ_ONLY,
    ({ start, end }) => run(() => service.exportFeeCollectionReportCsv(start, end)),
  );

  // ---- Attendance ----
  server.tool(
    name("list_attendance"),
    desc("Attendance: list daily attendance records with filters."),
    {
      classroom: z.string().uuid().optional(),
      student: z.string().uuid().optional(),
      date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      status: z.enum(["present", "absent", "late", "leave"]).optional(),
      from: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      to: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      page: z.number().int().positive().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.listAttendance(args)),
  );

  server.tool(
    name("get_attendance_summary"),
    desc("Attendance: get student-wise present/absent/late/leave counts and percentages."),
    {
      classroom: z.string().uuid().optional(),
      from: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      to: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
    },
    READ_ONLY,
    (args) => run(() => service.getAttendanceSummary(args)),
  );

  server.tool(
    name("mark_attendance"),
    desc("Attendance: mark daily attendance for students in a classroom (teacher/admin only)."),
    {
      classroom: z.string().uuid(),
      date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
      entries: z
        .array(
          z.object({
            student: z.string().uuid(),
            status: z.enum(["present", "absent", "late", "leave"]),
            remarks: z.string().max(255).optional(),
          }),
        )
        .min(1),
    },
    WRITE_SAFE,
    (args) => run(() => service.markAttendance(args)),
  );

  // ---- Teachers, Schools, Academics & Exams ----
  server.tool(
    name("list_teachers"),
    desc("List teachers with optional search and active filter."),
    {
      search: z.string().optional(),
      is_active: z.boolean().optional(),
      page: z.number().int().positive().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.listTeachers(args)),
  );

  server.tool(
    name("list_schools"),
    desc("List schools registered in the ERP."),
    { page: z.number().int().positive().optional() },
    READ_ONLY,
    ({ page }) => run(() => service.listSchools(page)),
  );

  server.tool(
    name("list_classrooms"),
    desc("List academic classrooms/sections."),
    { page: z.number().int().positive().optional() },
    READ_ONLY,
    ({ page }) => run(() => service.listClassrooms(page)),
  );

  server.tool(
    name("list_exams"),
    desc("List school exams."),
    { page: z.number().int().positive().optional() },
    READ_ONLY,
    ({ page }) => run(() => service.listExams(page)),
  );

  server.tool(
    name("list_exam_results"),
    desc("List exam results filtered by exam or student."),
    {
      exam: z.string().uuid().optional(),
      student: z.string().uuid().optional(),
      page: z.number().int().positive().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.listExamResults(args)),
  );

  // ---- Notices CRUD ----
  server.tool(
    name("list_notices"),
    desc("List school notice board entries."),
    { page: z.number().int().positive().optional() },
    READ_ONLY,
    ({ page }) => run(() => service.listNotices(page)),
  );

  server.tool(
    name("create_notice"),
    desc("Notice Board: create a notice, circular, holiday, or event (admin only)."),
    {
      title: z.string().min(1).max(200),
      body: z.string().max(5000).optional().default(""),
      category: z.string().optional().default("notice"),
      audience: z.string().optional().default("all"),
      class_level: z.string().optional().default(""),
      event_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).nullable().optional(),
      end_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).nullable().optional(),
      publish_on: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      expires_on: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).nullable().optional(),
      is_pinned: z.boolean().optional().default(false),
      is_public: z.boolean().optional().default(false),
      school: z.string().uuid().nullable().optional(),
    },
    WRITE_SAFE,
    (args) => run(() => service.createNotice(args)),
  );

  server.tool(
    name("update_notice"),
    desc("Notice Board: update an existing notice (admin only)."),
    {
      notice_id: z.string().uuid(),
      title: z.string().min(1).max(200).optional(),
      body: z.string().max(5000).optional(),
      category: z.string().optional(),
      audience: z.string().optional(),
      class_level: z.string().optional(),
      event_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).nullable().optional(),
      end_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).nullable().optional(),
      publish_on: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      expires_on: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).nullable().optional(),
      is_pinned: z.boolean().optional(),
      is_public: z.boolean().optional(),
    },
    WRITE_SAFE,
    ({ notice_id, ...payload }) => run(() => service.updateNotice(notice_id, payload)),
  );

  server.tool(
    name("delete_notice"),
    desc("Notice Board: permanently delete a notice by UUID (admin only)."),
    { notice_id: z.string().uuid() },
    DESTRUCTIVE,
    ({ notice_id }) =>
      run(async () => {
        await service.deleteNotice(notice_id);
        return { deleted: true, notice_id };
      }),
  );

  // ---- Leave Requests CRUD ----
  server.tool(
    name("list_leave_requests"),
    desc("List student/staff leave requests."),
    { page: z.number().int().positive().optional() },
    READ_ONLY,
    ({ page }) => run(() => service.listLeaveRequests(page)),
  );

  server.tool(
    name("create_leave_request"),
    desc("Leave Management: submit a leave request."),
    {
      from_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
      to_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
      reason: z.string().min(1).max(2000),
      school: z.string().uuid().nullable().optional(),
    },
    WRITE_SAFE,
    (args) => run(() => service.createLeaveRequest(args)),
  );

  server.tool(
    name("approve_leave_request"),
    desc("Leave Management: approve a leave request."),
    {
      leave_id: z.string().uuid(),
      review_note: z.string().max(300).optional(),
    },
    WRITE_SAFE,
    ({ leave_id, review_note }) => run(() => service.approveLeaveRequest(leave_id, review_note)),
  );

  server.tool(
    name("reject_leave_request"),
    desc("Leave Management: reject a leave request."),
    {
      leave_id: z.string().uuid(),
      review_note: z.string().max(300).optional(),
    },
    WRITE_SAFE,
    ({ leave_id, review_note }) => run(() => service.rejectLeaveRequest(leave_id, review_note)),
  );

  // ---- Advanced Analytics ----
  server.tool(
    name("get_admin_analytics_overview"),
    desc("Advanced Analytics: school/platform overview (students, teachers, attendance rate, fees, average marks)."),
    { school_id: z.string().uuid().optional() },
    READ_ONLY,
    ({ school_id }) => run(() => service.getAdminAnalyticsOverview(school_id)),
  );

  // ---- Scheduled Reports CRUD ----
  server.tool(
    name("list_scheduled_reports"),
    desc("Specialized Reports: list configured automated scheduled reports."),
    { page: z.number().int().positive().optional() },
    READ_ONLY,
    ({ page }) => run(() => service.listScheduledReports(page)),
  );

  server.tool(
    name("create_scheduled_report"),
    desc("Specialized Reports: create a scheduled report job (attendance, fees, or results)."),
    {
      report_type: z.enum(["attendance", "fees", "results"]),
      frequency: z.enum(["daily", "weekly", "monthly"]).default("weekly"),
      recipient_email: z.string().email().max(254),
      next_run_at: z.string().datetime(),
      is_active: z.boolean().optional().default(true),
      school: z.string().uuid().optional(),
    },
    WRITE_SAFE,
    (args) => run(() => service.createScheduledReport(args)),
  );

  server.tool(
    name("update_scheduled_report"),
    desc("Specialized Reports: update an existing scheduled report job."),
    {
      report_id: z.string().uuid(),
      report_type: z.enum(["attendance", "fees", "results"]).optional(),
      frequency: z.enum(["daily", "weekly", "monthly"]).optional(),
      recipient_email: z.string().email().max(254).optional(),
      next_run_at: z.string().datetime().optional(),
      is_active: z.boolean().optional(),
    },
    WRITE_SAFE,
    ({ report_id, ...payload }) => run(() => service.updateScheduledReport(report_id, payload)),
  );

  server.tool(
    name("delete_scheduled_report"),
    desc("Specialized Reports: delete a scheduled report job by UUID."),
    { report_id: z.string().uuid() },
    DESTRUCTIVE,
    ({ report_id }) =>
      run(async () => {
        await service.deleteScheduledReport(report_id);
        return { deleted: true, report_id };
      }),
  );

  // ---- Audit Logs & Security Analytics ----
  server.tool(
    name("list_audit_logs"),
    desc("Specialized Processing: query ERP audit logs with action, model, search, and date filters."),
    {
      action: z.string().optional(),
      model: z.string().optional(),
      object_id: z.string().optional(),
      school: z.string().uuid().optional(),
      search: z.string().optional(),
      from: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      to: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      page: z.number().int().positive().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.listAuditLogs(args)),
  );

  server.tool(
    name("export_audit_logs_report"),
    desc("Specialized Reports: export filtered audit logs as CSV (up to 5,000 rows)."),
    {
      action: z.string().optional(),
      model: z.string().optional(),
      object_id: z.string().optional(),
      school: z.string().uuid().optional(),
      search: z.string().optional(),
      from: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
      to: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
    },
    READ_ONLY,
    (args) => run(() => service.exportAuditLogsReportCsv(args)),
  );

  server.tool(
    name("list_security_events"),
    desc("Advanced Analytics: list recent security events (Super Admin only)."),
    {
      kind: z.enum(["login_failure", "account_locked", "mfa_failure"]).optional(),
      email: z.string().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.listSecurityEvents(args)),
  );

  server.tool(
    name("list_security_alerts"),
    desc("Advanced Analytics: list aggregated brute-force/MFA security alerts in the last 15 minutes (Super Admin only)."),
    {},
    READ_ONLY,
    () => run(() => service.listSecurityAlerts()),
  );

  server.tool(
    name("acknowledge_security_alert"),
    desc("Security Operations: acknowledge a security alert by SHA-256 fingerprint (Super Admin only)."),
    {
      fingerprint: z.string().regex(/^[0-9a-fA-F]{64}$/),
      note: z.string().max(500).default(""),
    },
    WRITE_SAFE,
    ({ fingerprint, note }) => run(() => service.acknowledgeSecurityAlert(fingerprint, note)),
  );

  // ---- STRE Specialized Processing & Analytics ----
  server.tool(
    name("get_stre_dashboard_analytics"),
    desc("Advanced Analytics: fetch STRE exam dashboard analytics (STRE Admin only)."),
    {},
    READ_ONLY,
    () => run(() => service.getStreDashboardAnalytics()),
  );

  server.tool(
    name("get_stre_email_logs_summary"),
    desc("Specialized Processing: get STRE email delivery log summary (STRE Admin only)."),
    {},
    READ_ONLY,
    () => run(() => service.getStreEmailLogsSummary()),
  );

  server.tool(
    name("get_stre_support_counts"),
    desc("Advanced Analytics: get STRE support ticket counts by status (STRE Admin only)."),
    {},
    READ_ONLY,
    () => run(() => service.getStreSupportCounts()),
  );

  server.tool(
    name("export_stre_registrations_report"),
    desc("Specialized Reports: export STRE registrations report (STRE Admin only)."),
    {},
    READ_ONLY,
    () => run(() => service.exportStreRegistrationsReportCsv()),
  );

  // Register all extended ERP modules (Academics, Accounts, Students, Exams, Campus, Comms, Subscriptions, STRE Ops)
  registerExtendedBackendTools(server, serviceKey, service, displayLabel, run);
}
