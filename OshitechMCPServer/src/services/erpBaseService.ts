import { sessionManager } from "../auth/sessionManager.ts";
import { hasPerRequestAuth } from "../auth/tokenContext.ts";
import { BackendHttpClient } from "./httpClient.ts";

export type BackendServiceName = "django" | "fastapi";

export interface BackendQueryAdapter {
  feeStatusKey: "status" | "status_filter";
  auditFromKey: "from" | "from_";
  auditToKey: "to";
}

export interface LoginInput {
  email: string;
  password: string;
  captcha_id: string;
  captcha: string;
  portal_role?: string;
  authenticator_code?: string;
  turnstile_token?: string;
  csrf_token?: string;
}

export interface StudentSearchParams {
  search?: string;
  classroom?: string;
  class_level?: string;
  gender?: string;
  is_active?: boolean;
  page?: number;
}

export interface StudentCreateInput {
  email: string;
  first_name: string;
  last_name?: string;
  password?: string;
  admission_no: string;
  roll_no?: string;
  class_level: string;
  classroom?: string | null;
  date_of_birth?: string;
  gender?: "M" | "F" | "O" | "";
  father_name: string;
  mother_name: string;
  guardian_phone?: string;
  blood_group?: string;
  address?: string;
  is_active?: boolean;
}

export interface StudentUpdateInput {
  email?: string;
  first_name?: string;
  last_name?: string;
  admission_no?: string;
  roll_no?: string;
  class_level?: string;
  classroom?: string | null;
  date_of_birth?: string;
  gender?: "M" | "F" | "O" | "";
  father_name?: string;
  mother_name?: string;
  guardian_phone?: string;
  blood_group?: string;
  address?: string;
  is_active?: boolean;
}

export interface UserListParams {
  search?: string;
  role?: string;
  page?: number;
}

export interface FeeStructureCreateInput {
  name: string;
  academic_year?: string | null;
  class_level?: string;
  amount: string | number;
  due_date: string;
  description?: string;
  is_active?: boolean;
  school?: string | null;
}

export interface FeeInvoiceListParams {
  status?: "paid" | "partial" | "unpaid" | "overdue";
  student?: string;
  page?: number;
}

export interface FeeInvoiceCreateInput {
  student: string;
  title: string;
  amount: string | number;
  discount?: string | number;
  fine?: string | number;
  due_date: string;
  notes?: string;
  school?: string | null;
}

export interface FeeInvoiceUpdateInput {
  student?: string;
  title?: string;
  amount?: string | number;
  discount?: string | number;
  fine?: string | number;
  due_date?: string;
  notes?: string;
}

export interface FeePaymentCreateInput {
  invoice: string;
  amount: string | number;
  paid_on?: string;
  mode?: "cash" | "upi" | "card" | "bank" | "cheque";
  reference?: string;
  school?: string | null;
}

export interface AttendanceListParams {
  classroom?: string;
  student?: string;
  date?: string;
  status?: "present" | "absent" | "late" | "leave";
  from?: string;
  to?: string;
  page?: number;
}

export interface AttendanceSummaryParams {
  classroom?: string;
  from?: string;
  to?: string;
}

export interface AttendanceEntryInput {
  student: string;
  status: "present" | "absent" | "late" | "leave";
  remarks?: string;
}

export interface AttendanceMarkInput {
  classroom: string;
  date: string;
  entries: AttendanceEntryInput[];
}

export interface TeacherListParams {
  search?: string;
  is_active?: boolean;
  page?: number;
}

export interface ExamResultListParams {
  exam?: string;
  student?: string;
  page?: number;
}

export interface NoticeCreateInput {
  title: string;
  body?: string;
  category?: string;
  audience?: string;
  class_level?: string;
  event_date?: string | null;
  end_date?: string | null;
  publish_on?: string;
  expires_on?: string | null;
  is_pinned?: boolean;
  is_public?: boolean;
  school?: string | null;
}

export type NoticeUpdateInput = Partial<Omit<NoticeCreateInput, "school">>;

export interface LeaveRequestCreateInput {
  from_date: string;
  to_date: string;
  reason: string;
  school?: string | null;
}

export interface AuditLogFilterParams {
  action?: string;
  model?: string;
  object_id?: string;
  school?: string;
  search?: string;
  from?: string;
  to?: string;
  page?: number;
}

export interface SecurityEventFilterParams {
  kind?: "login_failure" | "account_locked" | "mfa_failure";
  email?: string;
}

export interface ScheduledReportCreateInput {
  report_type: "attendance" | "fees" | "results";
  frequency: "daily" | "weekly" | "monthly";
  recipient_email: string;
  next_run_at: string;
  is_active?: boolean;
  school?: string;
}

export interface ScheduledReportUpdateInput {
  report_type?: "attendance" | "fees" | "results";
  frequency?: "daily" | "weekly" | "monthly";
  recipient_email?: string;
  next_run_at?: string;
  is_active?: boolean;
}

function getSetCookieHeaders(headers: Headers): string[] {
  const getSetCookie = (headers as Headers & { getSetCookie?: () => string[] }).getSetCookie;
  const cookies = typeof getSetCookie === "function" ? getSetCookie.call(headers) : [];
  if (cookies.length > 0) return cookies;
  const fallback = headers.get("set-cookie");
  return fallback ? [fallback] : [];
}

function extractCsrfCookie(headers: Headers): string | undefined {
  for (const cookie of getSetCookieHeaders(headers)) {
    const match = cookie.match(/csrftoken=([^;]+)/i);
    if (match?.[1]) {
      return match[1];
    }
  }
  return undefined;
}

function extractRefreshCookieInfo(headers: Headers): { name: string; value: string } | undefined {
  for (const cookie of getSetCookieHeaders(headers)) {
    const match = cookie.match(/((?:__Secure-)?(?:oshitech_)?refresh(?:_token)?)=([^;]+)/i);
    if (match?.[1] && match?.[2]) {
      return { name: match[1], value: match[2] };
    }
  }
  return undefined;
}

function extractTokensFromAuthBody(body: unknown): { access?: string; refresh?: string } {
  if (!body || typeof body !== "object") return {};
  const record = body as Record<string, unknown>;
  if (record.tokens && typeof record.tokens === "object") {
    const tokens = record.tokens as Record<string, unknown>;
    return {
      access: typeof tokens.access === "string" ? tokens.access : undefined,
      refresh: typeof tokens.refresh === "string" ? tokens.refresh : undefined,
    };
  }
  return {
    access: typeof record.access === "string" ? record.access : undefined,
    refresh: typeof record.refresh === "string" ? record.refresh : undefined,
  };
}

/**
 * Shared ERP API Service base class providing 100% feature parity across
 * Django (Port 8000) and FastAPI (Port 8001). Only tiny verified query-parameter
 * naming differences are parameterized via BackendQueryAdapter.
 */
export class ErpApiService {
  public readonly serviceName: BackendServiceName;
  public readonly client: BackendHttpClient;
  private readonly adapter: BackendQueryAdapter;

  constructor(serviceName: BackendServiceName, baseUrl: string, adapter: BackendQueryAdapter) {
    this.serviceName = serviceName;
    this.client = new BackendHttpClient(serviceName, baseUrl);
    this.adapter = adapter;

    // Wire automatic single-flight refresh handler for managed sessions.
    this.client.setRefreshHandler(async () => {
      const refresh = sessionManager.getRefreshToken();
      if (!refresh) return null;
      const result = await this.refreshToken(refresh);
      const tokens = extractTokensFromAuthBody(result);
      return tokens.access ?? null;
    });
  }

  async healthCheck() {
    const [health, version] = await Promise.all([
      this.client.probeHealth(),
      this.client.get("/api/version/", undefined, { timeoutMs: 4000 }).catch(() => null),
    ]);
    return { ...health, version };
  }

  // ---- Auth / Session ----
  async getLoginCsrf() {
    const res = await this.client.requestRaw("/api/v1/auth/csrf/");
    return {
      status: res.status,
      detail: res.body,
      csrf_token: extractCsrfCookie(res.headers) ?? null,
    };
  }

  getLoginCaptcha() {
    return this.client.get("/api/v1/auth/captcha/");
  }

  async login(input: LoginInput) {
    let csrfToken = input.csrf_token?.trim();
    if (!csrfToken) {
      const csrfRes = await this.getLoginCsrf();
      csrfToken = csrfRes.csrf_token ?? undefined;
    }

    const extraHeaders: Record<string, string> = {
      "X-Client": "mobile",
    };
    if (csrfToken) {
      extraHeaders["X-CSRFToken"] = csrfToken;
      extraHeaders["Cookie"] = `csrftoken=${csrfToken}`;
    }

    const body: Record<string, unknown> = {
      email: input.email,
      password: input.password,
      captcha_id: input.captcha_id,
      captcha: input.captcha,
    };
    if (input.portal_role) body.portal_role = input.portal_role;
    if (input.authenticator_code) body.authenticator_code = input.authenticator_code;
    if (input.turnstile_token) body.turnstile_token = input.turnstile_token;

    const res = await this.client.requestRaw("/api/v1/auth/login/", {
      method: "POST",
      body,
      headers: extraHeaders,
      _skipAuthRefresh: true,
    });

    const tokens = extractTokensFromAuthBody(res.body);
    const refreshCookie = extractRefreshCookieInfo(res.headers);
    if (sessionManager.isEnabled() && !hasPerRequestAuth() && (tokens.access || tokens.refresh || refreshCookie)) {
      sessionManager.setSession({
        access: tokens.access,
        refresh: tokens.refresh ?? refreshCookie?.value,
        csrfToken,
        refreshCookieName: refreshCookie?.name,
      });
    }

    return res.body;
  }

  async refreshToken(refresh?: string) {
    const token = refresh?.trim() || sessionManager.getRefreshToken();
    if (!token) {
      throw new Error("No refresh token provided or stored in session.");
    }

    let csrfToken = sessionManager.getCsrfToken();
    if (!csrfToken) {
      const csrfRes = await this.getLoginCsrf();
      csrfToken = csrfRes.csrf_token ?? undefined;
    }

    const refreshCookieName = sessionManager.getRefreshCookieName() ?? "__Secure-oshitech_refresh";
    const cookieParts: string[] = [`${refreshCookieName}=${token}`];
    if (csrfToken) cookieParts.push(`csrftoken=${csrfToken}`);

    const headers: Record<string, string> = {
      "X-Client": "mobile",
      "Cookie": cookieParts.join("; "),
    };
    if (csrfToken) headers["X-CSRFToken"] = csrfToken;

    const res = await this.client.requestRaw("/api/v1/auth/refresh/", {
      method: "POST",
      body: { refresh: token },
      headers,
      _skipAuthRefresh: true,
    });

    const tokens = extractTokensFromAuthBody(res.body);
    const refreshCookie = extractRefreshCookieInfo(res.headers);
    if (sessionManager.isEnabled() && !hasPerRequestAuth() && (tokens.access || tokens.refresh || refreshCookie)) {
      sessionManager.setSession({
        access: tokens.access,
        refresh: tokens.refresh ?? refreshCookie?.value ?? token,
        csrfToken,
        refreshCookieName: refreshCookie?.name ?? refreshCookieName,
      });
    }

    return res.body;
  }

  async logout(refresh?: string) {
    let csrfToken = sessionManager.getCsrfToken();
    if (!csrfToken) {
      const csrfRes = await this.getLoginCsrf().catch(() => ({ csrf_token: null }));
      csrfToken = csrfRes.csrf_token ?? undefined;
    }
    const token = refresh?.trim() || sessionManager.getRefreshToken();
    const refreshCookieName = sessionManager.getRefreshCookieName() ?? "__Secure-oshitech_refresh";
    const cookieParts: string[] = [];
    if (token) cookieParts.push(`${refreshCookieName}=${token}`);
    if (csrfToken) cookieParts.push(`csrftoken=${csrfToken}`);

    const headers: Record<string, string> = { "X-Client": "mobile" };
    if (csrfToken) headers["X-CSRFToken"] = csrfToken;
    if (cookieParts.length > 0) headers["Cookie"] = cookieParts.join("; ");

    try {
      return await this.client.post(
        "/api/v1/auth/logout/",
        token ? { refresh: token } : undefined,
        undefined,
        { headers, _skipAuthRefresh: true },
      );
    } finally {
      if (!hasPerRequestAuth()) {
        sessionManager.clearSession();
      }
    }
  }

  getSessionStatus() {
    return sessionManager.getStatus();
  }

  setSessionTokens(access?: string, refresh?: string) {
    return sessionManager.setSession({ access, refresh });
  }

  clearSessionTokens() {
    return sessionManager.clearSession();
  }

  getCurrentUser() {
    return this.client.get("/api/v1/auth/me/");
  }

  // ---- Student Search & CRUD ----
  searchStudents(params: StudentSearchParams = {}) {
    return this.client.get("/api/v1/students/", {
      search: params.search,
      classroom: params.classroom,
      class_level: params.class_level,
      gender: params.gender,
      is_active: params.is_active,
      page: params.page,
    });
  }

  getStudentById(studentId: string) {
    return this.client.get(`/api/v1/students/${encodeURIComponent(studentId)}/`);
  }

  createStudent(payload: StudentCreateInput) {
    return this.client.post("/api/v1/students/", payload);
  }

  updateStudent(studentId: string, payload: StudentUpdateInput) {
    return this.client.patch(`/api/v1/students/${encodeURIComponent(studentId)}/`, payload);
  }

  // ---- User Management ----
  listUsers(params: UserListParams = {}) {
    return this.client.get("/api/v1/auth/users/", {
      search: params.search,
      role: params.role,
      page: params.page,
    });
  }

  manageUserStatus(userId: string, action: "block" | "unblock") {
    return this.client.post(`/api/v1/auth/users/${encodeURIComponent(userId)}/${action}/`);
  }

  // ---- Fee Management ----
  listFeeStructures(page?: number) {
    return this.client.get("/api/v1/fee-structures/", { page });
  }

  createFeeStructure(payload: FeeStructureCreateInput) {
    return this.client.post("/api/v1/fee-structures/", payload);
  }

  generateFeeInvoices(structureId: string) {
    return this.client.post(`/api/v1/fee-structures/${encodeURIComponent(structureId)}/generate-invoices/`);
  }

  listFeeInvoices(params: FeeInvoiceListParams = {}) {
    return this.client.get("/api/v1/fee-invoices/", {
      [this.adapter.feeStatusKey]: params.status,
      student: params.student,
      page: params.page,
    });
  }

  getFeeInvoiceSummary(status?: "paid" | "partial" | "unpaid" | "overdue") {
    return this.client.get("/api/v1/fee-invoices/summary/", {
      [this.adapter.feeStatusKey]: status,
    });
  }

  createFeeInvoice(payload: FeeInvoiceCreateInput) {
    return this.client.post("/api/v1/fee-invoices/", payload);
  }

  updateFeeInvoice(invoiceId: string, payload: FeeInvoiceUpdateInput) {
    return this.client.patch(`/api/v1/fee-invoices/${encodeURIComponent(invoiceId)}/`, payload);
  }

  listFeePayments(page?: number) {
    return this.client.get("/api/v1/fee-payments/", { page });
  }

  recordFeePayment(payload: FeePaymentCreateInput) {
    return this.client.post("/api/v1/fee-payments/", payload);
  }

  getFeeCollectionAnalytics() {
    return this.client.get("/api/v1/fee-payments/collection/");
  }

  exportPendingFeesReportCsv() {
    return this.client.getText("/api/v1/fee-invoices/pending-csv/");
  }

  exportFeeCollectionReportCsv(start: string, end: string) {
    return this.client.getText("/api/v1/fee-payments/collection-csv/", { start, end });
  }

  // ---- Attendance ----
  listAttendance(params: AttendanceListParams = {}) {
    return this.client.get("/api/v1/attendance/", {
      classroom: params.classroom,
      student: params.student,
      date: params.date,
      status: params.status,
      from: params.from,
      to: params.to,
      page: params.page,
    });
  }

  getAttendanceSummary(params: AttendanceSummaryParams = {}) {
    return this.client.get("/api/v1/attendance/summary/", {
      classroom: params.classroom,
      from: params.from,
      to: params.to,
    });
  }

  markAttendance(payload: AttendanceMarkInput) {
    return this.client.post("/api/v1/attendance/mark/", payload);
  }

  // ---- Teachers, Schools, Academics & Exams ----
  listTeachers(params: TeacherListParams = {}) {
    return this.client.get("/api/v1/teachers/", {
      search: params.search,
      is_active: params.is_active,
      page: params.page,
    });
  }

  listSchools(page?: number) {
    return this.client.get("/api/v1/schools/", { page });
  }

  listClassrooms(page?: number) {
    return this.client.get("/api/v1/academics/classrooms/", { page });
  }

  listExams(page?: number) {
    return this.client.get("/api/v1/exams/exams/", { page });
  }

  listExamResults(params: ExamResultListParams = {}) {
    return this.client.get("/api/v1/exams/results/", {
      exam: params.exam,
      student: params.student,
      page: params.page,
    });
  }

  // ---- Notices CRUD ----
  listNotices(page?: number) {
    return this.client.get("/api/v1/notices/", { page });
  }

  createNotice(payload: NoticeCreateInput) {
    return this.client.post("/api/v1/notices/", payload);
  }

  updateNotice(noticeId: string, payload: NoticeUpdateInput) {
    return this.client.patch(`/api/v1/notices/${encodeURIComponent(noticeId)}/`, payload);
  }

  deleteNotice(noticeId: string) {
    return this.client.delete(`/api/v1/notices/${encodeURIComponent(noticeId)}/`);
  }

  // ---- Leave Requests CRUD ----
  listLeaveRequests(page?: number) {
    return this.client.get("/api/v1/leave-requests/", { page });
  }

  createLeaveRequest(payload: LeaveRequestCreateInput) {
    return this.client.post("/api/v1/leave-requests/", payload);
  }

  approveLeaveRequest(leaveId: string, reviewNote?: string) {
    return this.client.post(
      `/api/v1/leave-requests/${encodeURIComponent(leaveId)}/approve/`,
      reviewNote ? { review_note: reviewNote } : {},
    );
  }

  rejectLeaveRequest(leaveId: string, reviewNote?: string) {
    return this.client.post(
      `/api/v1/leave-requests/${encodeURIComponent(leaveId)}/reject/`,
      reviewNote ? { review_note: reviewNote } : {},
    );
  }

  // ---- Advanced Analytics ----
  getAdminAnalyticsOverview(schoolId?: string) {
    return this.client.get("/api/v1/admin-overview/", {
      school_id: schoolId,
    });
  }

  // ---- Scheduled Reports CRUD ----
  listScheduledReports(page?: number) {
    return this.client.get("/api/v1/scheduled-reports/", { page });
  }

  createScheduledReport(payload: ScheduledReportCreateInput) {
    return this.client.post("/api/v1/scheduled-reports/", payload);
  }

  updateScheduledReport(reportId: string, payload: ScheduledReportUpdateInput) {
    return this.client.patch(`/api/v1/scheduled-reports/${encodeURIComponent(reportId)}/`, payload);
  }

  deleteScheduledReport(reportId: string) {
    return this.client.delete(`/api/v1/scheduled-reports/${encodeURIComponent(reportId)}/`);
  }

  // ---- Audit Logs & Security Analytics ----
  listAuditLogs(params: AuditLogFilterParams = {}) {
    return this.client.get("/api/v1/audit-logs/", {
      action: params.action,
      model: params.model,
      object_id: params.object_id,
      school: params.school,
      search: params.search,
      [this.adapter.auditFromKey]: params.from,
      [this.adapter.auditToKey]: params.to,
      page: params.page,
    });
  }

  exportAuditLogsReportCsv(params: Omit<AuditLogFilterParams, "page"> = {}) {
    return this.client.getText("/api/v1/audit-logs/export/", {
      action: params.action,
      model: params.model,
      object_id: params.object_id,
      school: params.school,
      search: params.search,
      [this.adapter.auditFromKey]: params.from,
      [this.adapter.auditToKey]: params.to,
    });
  }

  listSecurityEvents(params: SecurityEventFilterParams = {}) {
    return this.client.get("/api/v1/security-events/", {
      kind: params.kind,
      email: params.email,
    });
  }

  listSecurityAlerts() {
    return this.client.get("/api/v1/security-events/alerts/");
  }

  acknowledgeSecurityAlert(fingerprint: string, note: string) {
    return this.client.post(`/api/v1/security-events/alerts/${encodeURIComponent(fingerprint)}/acknowledge/`, {
      note,
    });
  }

  // ---- STRE Specialized Processing & Analytics ----
  getStreDashboardAnalytics() {
    return this.client.get("/api/v1/stre/admin/dashboard/");
  }

  getStreEmailLogsSummary() {
    return this.client.get("/api/v1/stre/admin/email-logs/summary/");
  }

  getStreSupportCounts() {
    return this.client.get("/api/v1/stre/admin/support/counts/");
  }

  exportStreRegistrationsReportCsv() {
    return this.client.getText("/api/v1/stre/admin/registrations/export/");
  }

  // ---- Extended Academics ----
  listAcademicYears(page?: number) {
    return this.client.get("/api/v1/academics/academic-years/", { page });
  }

  createAcademicYear(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/academics/academic-years/", payload);
  }

  listCourses(page?: number) {
    return this.client.get("/api/v1/academics/courses/", { page });
  }

  createCourse(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/academics/courses/", payload);
  }

  listSubjects(page?: number) {
    return this.client.get("/api/v1/academics/subjects/", { page });
  }

  createSubject(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/academics/subjects/", payload);
  }

  listTeachingAssignments(page?: number) {
    return this.client.get("/api/v1/academics/teaching-assignments/", { page });
  }

  createTeachingAssignment(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/academics/teaching-assignments/", payload);
  }

  // ---- Extended Accounts & Admin OTP ----
  async verifyAdminLoginOtp(payload: Record<string, unknown>) {
    let csrfToken = sessionManager.getCsrfToken();
    if (!csrfToken) {
      const csrfRes = await this.getLoginCsrf().catch(() => ({ csrf_token: null }));
      csrfToken = csrfRes.csrf_token ?? undefined;
    }
    const headers: Record<string, string> = { "X-Client": "mobile" };
    if (csrfToken) {
      headers["X-CSRFToken"] = csrfToken;
      headers["Cookie"] = `csrftoken=${csrfToken}`;
    }

    const res = await this.client.requestRaw("/api/v1/auth/login/verify-otp/", {
      method: "POST",
      body: payload,
      headers,
      _skipAuthRefresh: true,
    });
    const tokens = extractTokensFromAuthBody(res.body);
    const refreshCookie = extractRefreshCookieInfo(res.headers);
    if (sessionManager.isEnabled() && !hasPerRequestAuth() && (tokens.access || tokens.refresh || refreshCookie)) {
      sessionManager.setSession({
        access: tokens.access,
        refresh: tokens.refresh ?? refreshCookie?.value,
        csrfToken,
        refreshCookieName: refreshCookie?.name,
      });
    }
    return res.body;
  }

  resendAdminLoginOtp(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/auth/login/resend-otp/", payload, undefined, {
      headers: { "X-Client": "mobile" },
    });
  }

  getLoginActivity() {
    return this.client.get("/api/v1/auth/login-activity/");
  }

  listAdminLogins() {
    return this.client.get("/api/v1/auth/admin-logins/");
  }

  getProfile() {
    return this.client.get("/api/v1/auth/profile/");
  }

  updateProfile(payload: Record<string, unknown>) {
    return this.client.patch("/api/v1/auth/profile/", payload);
  }

  getNotificationPreferences() {
    return this.client.get("/api/v1/auth/notification-preferences/");
  }

  updateNotificationPreferences(payload: Record<string, unknown>) {
    return this.client.patch("/api/v1/auth/notification-preferences/", payload);
  }

  changePassword(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/auth/change-password/", payload);
  }

  listRegistrationRequests(page?: number, status?: string) {
    return this.client.get("/api/v1/auth/registration-requests/", { page, status });
  }

  reviewRegistrationRequest(requestId: string, action: "approve" | "reject", payload: Record<string, unknown> = {}) {
    return this.client.post(`/api/v1/auth/registration-requests/${encodeURIComponent(requestId)}/${action}/`, payload);
  }

  // ---- Extended Students (ID Cards, Lifecycle, Parent Portal, Promotions, Import) ----
  listIdCards(params: { page?: number; student?: string; class_level?: string } = {}) {
    return this.client.get("/api/v1/id-cards/", params);
  }

  verifyIdCard(code: string) {
    return this.client.get(`/api/v1/id-cards/verify/${encodeURIComponent(code)}/`);
  }

  reissueIdCard(cardId: string) {
    return this.client.post(`/api/v1/id-cards/${encodeURIComponent(cardId)}/reissue/`);
  }

  revokeIdCard(cardId: string, reason?: string) {
    return this.client.post(`/api/v1/id-cards/${encodeURIComponent(cardId)}/revoke/`, reason ? { reason } : {});
  }

  issueMissingIdCards() {
    return this.client.post("/api/v1/id-cards/issue-missing/");
  }

  getStudentRecords(studentId: string) {
    return this.client.get(`/api/v1/students/${encodeURIComponent(studentId)}/records/`);
  }

  getParentPortal() {
    return this.client.get("/api/v1/parent-portal/");
  }

  listParentLinks(page?: number) {
    return this.client.get("/api/v1/parent-links/", { page });
  }

  promoteStudents(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/students/promote/", payload);
  }

  listPromotions(school?: string) {
    return this.client.get("/api/v1/students/promotions/", { school });
  }

  undoPromotion(batch: string) {
    return this.client.post("/api/v1/students/undo-promotion/", { batch });
  }

  getStudentImportStatus(jobId: string) {
    return this.client.get("/api/v1/students/import-status/", { job: jobId });
  }

  // ---- Extended Exams (Schedules, Admit Cards, Publish, Bulk Marks) ----
  listExamSchedules(params: { exam?: string; page?: number } = {}) {
    return this.client.get("/api/v1/exams/schedules/", params);
  }

  createExamSchedule(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/exams/schedules/", payload);
  }

  listAdmitCards(params: { exam?: string; student?: string; page?: number } = {}) {
    return this.client.get("/api/v1/exams/admit-cards/", params);
  }

  generateAdmitCards(examId: string) {
    return this.client.post(`/api/v1/exams/exams/${encodeURIComponent(examId)}/generate-admit-cards/`);
  }

  verifyAdmitCard(code: string) {
    return this.client.get(`/api/v1/exams/verify/${encodeURIComponent(code)}/`);
  }

  revokeAdmitCard(cardId: string) {
    return this.client.post(`/api/v1/exams/admit-cards/${encodeURIComponent(cardId)}/revoke/`);
  }

  publishExamResults(examId: string) {
    return this.client.post(`/api/v1/exams/exams/${encodeURIComponent(examId)}/publish-results/`);
  }

  unlockExamResults(examId: string) {
    return this.client.post(`/api/v1/exams/exams/${encodeURIComponent(examId)}/unlock-results/`);
  }

  bulkSaveExamResults(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/exams/results/bulk/", payload);
  }

  // ---- Campus ERP Modules ----
  listTimetable(params: { classroom?: string; teacher?: string; page?: number } = {}) {
    return this.client.get("/api/v1/timetable/", params);
  }

  createTimetableEntry(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/timetable/", payload);
  }

  listHomework(params: { classroom?: string; page?: number } = {}) {
    return this.client.get("/api/v1/homework/", params);
  }

  createHomework(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/homework/", payload);
  }

  listLibraryBooks(page?: number) {
    return this.client.get("/api/v1/library-books/", { page });
  }

  createLibraryBook(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/library-books/", payload);
  }

  listLibraryLoans(page?: number) {
    return this.client.get("/api/v1/library-loans/", { page });
  }

  issueLibraryLoan(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/library-loans/", payload);
  }

  returnLibraryBook(loanId: string) {
    return this.client.post(`/api/v1/library-loans/${encodeURIComponent(loanId)}/return_book/`);
  }

  listTransportVehicles(page?: number) {
    return this.client.get("/api/v1/transport-vehicles/", { page });
  }

  listTransportRoutes(page?: number) {
    return this.client.get("/api/v1/transport-routes/", { page });
  }

  listTransportStops(page?: number) {
    return this.client.get("/api/v1/transport-stops/", { page });
  }

  listTransportAssignments(page?: number) {
    return this.client.get("/api/v1/transport-assignments/", { page });
  }

  listInventoryItems(page?: number) {
    return this.client.get("/api/v1/inventory-items/", { page });
  }

  createInventoryItem(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/inventory-items/", payload);
  }

  listInventoryTransactions(page?: number) {
    return this.client.get("/api/v1/inventory-transactions/", { page });
  }

  listSalaryStructures(page?: number) {
    return this.client.get("/api/v1/salary-structures/", { page });
  }

  listPayrollRuns(page?: number) {
    return this.client.get("/api/v1/payroll-runs/", { page });
  }

  processPayrollRun(runId: string) {
    return this.client.post(`/api/v1/payroll-runs/${encodeURIComponent(runId)}/process/`);
  }

  listPayslips(page?: number) {
    return this.client.get("/api/v1/payslips/", { page });
  }

  listParentTeacherAppointments(page?: number) {
    return this.client.get("/api/v1/parent-teacher-appointments/", { page });
  }

  // ---- Core / Communication / Notifications / Support / Teachers ----
  getCommunicationHub() {
    return this.client.get("/api/v1/communication/");
  }

  publishCommunication(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/communication/", payload);
  }

  listNotifications(page?: number) {
    return this.client.get("/api/v1/notifications/", { page });
  }

  markNotificationsRead(payload: Record<string, unknown> = {}) {
    return this.client.post("/api/v1/notifications/", payload);
  }

  listSupportRequests(page?: number) {
    return this.client.get("/api/v1/support-requests/", { page });
  }

  createSupportRequest(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/support-requests/", payload);
  }

  getPublicOverview() {
    return this.client.get("/api/v1/public-overview/");
  }

  getMyTeacherRatings() {
    return this.client.get("/api/v1/teachers/my-ratings/");
  }

  getAdminTeacherRatings() {
    return this.client.get("/api/v1/teachers/ratings/");
  }

  // ---- Subscriptions ----
  getSubscriptionCatalog() {
    return this.client.get("/api/v1/subscriptions/catalog/");
  }

  getSubscriptionMe() {
    return this.client.get("/api/v1/subscriptions/me/");
  }

  getSubscriptionUsage() {
    return this.client.get("/api/v1/subscriptions/usage/");
  }

  // ---- STRE Operations ----
  listStreExams(page?: number) {
    return this.client.get("/api/v1/stre/admin/exams/", { page });
  }

  listStreSubjects(page?: number) {
    return this.client.get("/api/v1/stre/admin/subjects/", { page });
  }

  listStreRegistrations(params: { page?: number; search?: string; status?: string } = {}) {
    return this.client.get("/api/v1/stre/admin/registrations/", params);
  }

  listStreResults(params: { page?: number; exam?: string } = {}) {
    return this.client.get("/api/v1/stre/admin/results/", params);
  }

  publishStreResults(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/stre/admin/results/publish/", payload);
  }

  listStreSupportTickets(page?: number) {
    return this.client.get("/api/v1/stre/admin/support/", { page });
  }

  listStreNotices(page?: number) {
    return this.client.get("/api/v1/stre/admin/notices/", { page });
  }

  createStreNotice(payload: Record<string, unknown>) {
    return this.client.post("/api/v1/stre/admin/notices/", payload);
  }

  getStreOnlineMonitor(params: { page?: number; exam?: string } = {}) {
    return this.client.get("/api/v1/stre/admin/online-monitor/", params);
  }

  getStreExamAttendance(params: { exam?: string; mode?: "online" | "offline" } = {}) {
    return this.client.get("/api/v1/stre/admin/registrations/attendance/", params);
  }

  getStreExamPayments(params: { exam?: string; method?: string; mode?: "online" | "offline"; q?: string } = {}) {
    return this.client.get("/api/v1/stre/admin/registrations/payments/", params);
  }

  listStreExamSlots(params: { page?: number; exam?: string } = {}) {
    return this.client.get("/api/v1/stre/admin/exam-slots/", params);
  }

  listStreQuestions(params: { page?: number; exam?: string; subject?: string; section?: string; is_active?: boolean } = {}) {
    return this.client.get("/api/v1/stre/admin/questions/", params);
  }

  listStreEmailLogs(params: { page?: number; status?: string; kind?: string; batch?: string; search?: string } = {}) {
    return this.client.get("/api/v1/stre/admin/email-logs/", params);
  }

  listStreFeedback(params: { page?: number; rating?: number; search?: string } = {}) {
    return this.client.get("/api/v1/stre/admin/feedback/", params);
  }
}
