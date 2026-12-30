import { API_BASE_URL } from "./config";
import { captureSetCookie, fetchAndStoreCsrfCookie, getCookieHeader, getCsrfToken } from "./cookieJar";
import { clearTokens, getAccessToken, getRefreshToken, saveTokens } from "../auth/tokenStorage";

const CSRF_HEADER_NAME = "X-CSRFToken";
const REQUEST_TIMEOUT_MS = 15000;

export class ApiError extends Error {
  status: number;
  body: unknown;

  constructor(status: number, body: unknown) {
    super(typeof body === "string" ? body : JSON.stringify(body));
    this.status = status;
    this.body = body;
  }
}

export interface LoginParams {
  email: string;
  password: string;
  captchaId: string;
  captcha: string;
  turnstileToken: string;
  authenticatorCode?: string;
  portalRole: string;
}

async function parseBody(res: Response): Promise<unknown> {
  const text = await res.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

/** Ensures a fresh CSRF cookie is in the jar before a CSRF-enforced call. */
async function ensureCsrfCookie(): Promise<void> {
  if (getCsrfToken(API_BASE_URL)) return;
  await fetchAndStoreCsrfCookie(`${API_BASE_URL}/api/v1/auth/csrf/`);
}

/** POST to one of the 4 CSRF-enforced auth routes (csrf/login/refresh/logout). */
async function csrfProtectedPost(path: string, body: unknown): Promise<Response> {
  await ensureCsrfCookie();
  const res = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Client": "mobile",
      [CSRF_HEADER_NAME]: getCsrfToken(API_BASE_URL) ?? "",
      Cookie: getCookieHeader(API_BASE_URL),
    },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  captureSetCookie(API_BASE_URL, res.headers.get("set-cookie"));
  return res;
}

export interface LoginResult {
  user: Record<string, unknown>;
  session: Record<string, unknown>;
}

let sessionVersion = 0;
let refreshing: Promise<string | null> | null = null;

function hasTokens(value: unknown): value is { access: string; refresh: string } {
  if (!value || typeof value !== "object") return false;
  const tokens = value as Record<string, unknown>;
  return typeof tokens.access === "string" && !!tokens.access && typeof tokens.refresh === "string" && !!tokens.refresh;
}

export async function login(params: LoginParams): Promise<LoginResult> {
  if (!params.portalRole) {
    throw new ApiError(400, { detail: "Choose a sign-in portal first." });
  }
  const res = await csrfProtectedPost("/api/v1/auth/login/", {
    email: params.email,
    password: params.password,
    portal_role: params.portalRole,
    captcha_id: params.captchaId,
    captcha: params.captcha,
    turnstile_token: params.turnstileToken,
    authenticator_code: params.authenticatorCode ?? "",
  });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);

  const payload = data as { user: Record<string, unknown>; session: Record<string, unknown>; tokens?: { access: string; refresh: string } };
  if (!payload?.user?.role || !hasTokens(payload.tokens)) {
    throw new ApiError(502, { detail: "Sign in did not return a valid mobile session. Please try again." });
  }
  if (payload.user.role !== params.portalRole) {
    // A successful HTTP response may already have set session cookies.
    await logout();
    throw new ApiError(403, { detail: "This account belongs to a different portal. Choose the correct portal to sign in." });
  }
  sessionVersion++;
  refreshing = null;
  await saveTokens(payload.tokens.access, payload.tokens.refresh);
  return { user: payload.user, session: payload.session };
}

export async function fetchCaptcha(): Promise<{ id: string; svg: string }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/auth/captcha/`, {
    headers: { "X-Client": "mobile" },
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  const data = (await parseBody(res)) as { id: string; svg: string };
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

// ---------------------------------------------------------------- Registration
// All unauthenticated (no session yet) — plain fetch, same as fetchCaptcha/login,
// not apiFetch (which would attach a Bearer token that doesn't exist here).

async function publicFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("X-Client", "mobile");
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  return fetch(`${API_BASE_URL}${path}`, { ...init, headers, signal: init.signal ?? AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
}

export interface RegistrationOptions {
  school: { name: string; code: string };
  courses: { id: string; name: string; code: string }[];
  academic_years: { id: string; name: string }[];
}

export async function fetchRegistrationOptions(schoolCode: string): Promise<RegistrationOptions> {
  const res = await publicFetch(`/api/v1/auth/registration-options/?school_code=${encodeURIComponent(schoolCode)}`);
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as RegistrationOptions;
}

export async function sendRegistrationOtp(email: string, role: "student" | "teacher"): Promise<{ detail: string; resend_after: number }> {
  const res = await publicFetch("/api/v1/auth/registration-otp/send/", { method: "POST", body: JSON.stringify({ email, role }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { detail: string; resend_after: number };
}

export async function verifyRegistrationOtp(email: string, code: string): Promise<string> {
  const res = await publicFetch("/api/v1/auth/registration-otp/verify/", { method: "POST", body: JSON.stringify({ email, code }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return (data as { email_token: string }).email_token;
}

export interface RegistrationFields {
  school_code: string;
  role: "student" | "teacher";
  email: string;
  email_token: string;
  password: string;
  first_name: string;
  last_name?: string;
  phone?: string;
  class_level?: string;
  date_of_birth?: string;
  gender?: string;
  caste_category?: string;
  state_code?: string;
  father_name?: string;
  mother_name?: string;
  guardian_phone?: string;
  address?: string;
  aadhaar_number?: string;
  course_id?: string;
  academic_year_id?: string;
  qualification?: string;
  experience?: string;
  course_ids?: string[];
  course_names?: string[];
  class_levels?: string[];
}

export async function submitRegistration(fields: RegistrationFields): Promise<{ id: string; detail: string }> {
  const form = new FormData();
  for (const [key, value] of Object.entries(fields)) {
    if (value == null) continue;
    // Bracket-indexed keys (course_ids[0], course_ids[1], ...) are what both backends' list
    // fields actually parse from multipart form data — a single comma-joined string is not.
    if (Array.isArray(value)) value.forEach((item, index) => form.append(`${key}[${index}]`, String(item)));
    else form.append(key, String(value));
  }
  const res = await publicFetch("/api/v1/auth/register/", { method: "POST", body: form });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { id: string; detail: string };
}

/** Returns the new access token, or null if there was no valid refresh token. */
export async function refreshSession(): Promise<string | null> {
  if (!refreshing) {
    const version = sessionVersion;
    refreshing = renewTokens(version).finally(() => {
      if (sessionVersion === version) refreshing = null;
    });
  }
  return refreshing;
}

async function renewTokens(version: number): Promise<string | null> {
  const refreshToken = await getRefreshToken();
  if (!refreshToken || version !== sessionVersion) return null;

  const res = await csrfProtectedPost("/api/v1/auth/refresh/", { refresh: refreshToken });
  const data = await parseBody(res) as { tokens?: unknown } | null;
  if (version !== sessionVersion) return null;
  if (!res.ok) {
    if (![400, 401, 403].includes(res.status)) throw new ApiError(res.status, data);
    await clearTokens();
    return null;
  }
  if (!hasTokens(data?.tokens)) {
    throw new ApiError(502, { detail: "Invalid mobile session response." });
  }
  await saveTokens(data.tokens.access, data.tokens.refresh);
  return data.tokens.access;
}

/** Always clears local tokens, even if the network call fails (offline, timeout,
 * backend down) — a failed logout request must not leave the UI stuck showing
 * a signed-in state with no way back to the login screen. */
export async function logout(): Promise<void> {
  sessionVersion++;
  refreshing = null;
  try {
    await csrfProtectedPost("/api/v1/auth/logout/", {});
  } catch {
    // best-effort: the server-side session may still be revoked server-side via
    // its own expiry; the important part locally is that the tokens are gone.
  } finally {
    await clearTokens();
  }
}

/** Generic authenticated request: attaches Authorization: Bearer, retries once via refresh on 401. */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const version = sessionVersion;
  const makeRequest = async (accessToken: string | null): Promise<Response> => {
    const headers = new Headers(init.headers);
    headers.set("X-Client", "mobile");
    if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    // A FormData body must keep the runtime's own multipart boundary header —
    // setting "application/json" here would break the backend's multipart parse.
    if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    return fetch(`${API_BASE_URL}${path}`, { ...init, headers, signal: init.signal ?? AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
  };

  const original = await getAccessToken();
  let res = await makeRequest(original);
  if (res.status === 401 && version === sessionVersion) {
    const current = await getAccessToken();
    if (version !== sessionVersion) return res;
    // A slower parallel request may receive its 401 after another already renewed.
    const newAccess = current !== original ? current : await refreshSession();
    if (newAccess && version === sessionVersion) {
      res = await makeRequest(newAccess);
    }
  }
  return res;
}

/** Used on app launch to turn a stored access token into a verified session —
 * returns null (and leaves token cleanup to the caller) if there is no valid
 * session, rather than trusting the mere presence of a stored token. */
export async function fetchCurrentUser(): Promise<Record<string, unknown> | null> {
  const res = await apiFetch("/api/v1/auth/me/");
  if (res.status === 401 || res.status === 403) return null;
  if (!res.ok) throw new ApiError(res.status, await parseBody(res));
  return (await parseBody(res)) as Record<string, unknown>;
}

/** Profile photos (and any other /auth/profile-photos/ backed image, e.g. ID
 * card holder photos) are access-controlled — the server checks the Bearer
 * token, so <Image> needs the absolute URL plus the same Authorization header
 * it would send via apiFetch, not just the bare relative path. */
export async function authImageSource(relativeOrAbsoluteUrl: string): Promise<{ uri: string; headers: Record<string, string> }> {
  const uri = /^https?:\/\//i.test(relativeOrAbsoluteUrl) ? relativeOrAbsoluteUrl : `${API_BASE_URL}${relativeOrAbsoluteUrl}`;
  if (new URL(uri).origin !== new URL(API_BASE_URL).origin) return { uri, headers: {} };
  const accessToken = await getAccessToken();
  return { uri, headers: { "X-Client": "mobile", ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}) } };
}

// ---------------------------------------------------------------- My profile

export interface Profile {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  role: string;
  school: string | null;
  phone: string;
  profile_photo: string | null;
  qualification: string;
  experience: string;
  is_public: boolean;
}

export async function fetchProfile(): Promise<Profile> {
  const res = await apiFetch("/api/v1/auth/profile/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as Profile;
}

export interface ProfileUpdateParams {
  firstName: string;
  lastName: string;
  phone: string;
  qualification?: string;
  isPublic?: boolean;
  photoUri?: string;
}

export async function updateProfile(params: ProfileUpdateParams): Promise<Profile> {
  const body = new FormData();
  body.append("first_name", params.firstName);
  body.append("last_name", params.lastName);
  body.append("phone", params.phone);
  if (params.qualification !== undefined) body.append("qualification", params.qualification);
  if (params.isPublic !== undefined) body.append("is_public", String(params.isPublic));
  if (params.photoUri) {
    const filename = params.photoUri.split("/").pop() ?? "photo.jpg";
    const match = /\.(\w+)$/.exec(filename);
    const ext = match ? match[1].toLowerCase() : "jpg";
    const mime = ext === "png" ? "image/png" : ext === "webp" ? "image/webp" : ext === "gif" ? "image/gif" : "image/jpeg";
    body.append("profile_photo", { uri: params.photoUri, name: filename, type: mime } as unknown as Blob);
  }
  const res = await apiFetch("/api/v1/auth/profile/", { method: "PATCH", body });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as Profile;
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<{ detail: string }> {
  const res = await apiFetch("/api/v1/auth/change-password/", {
    method: "POST",
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { detail: string };
}

export interface ChildProfile {
  photo_url: string | null;
  date_of_birth: string | null;
  gender: string;
  blood_group: string;
  father_name: string;
  mother_name: string;
  guardian_phone: string;
  student_phone: string;
  course: string;
  academic_year: string;
  section: string;
}

export interface AttendanceSummary {
  period_days: number;
  total: number;
  present: number;
  percentage: number | null;
}

export interface AttendanceHistoryItem {
  date: string;
  status: string;
  status_code: string;
}

export interface ResultItem {
  exam: string;
  subject: string;
  marks: string | null;
  absent: boolean;
  max_marks: number | null;
  remarks: string;
}

export interface TimetableItem {
  day: string;
  period: number;
  start_time: string;
  end_time: string;
  subject: string;
  teacher: string;
  room: string;
}

export interface HomeworkItem {
  title: string;
  description: string;
  subject: string;
  assigned_on: string;
  due_date: string;
}

export interface LeaveRequestItem {
  from_date: string;
  to_date: string;
  status: string;
  status_code: string;
  reason: string;
  review_note: string;
}

export interface FeePaymentItem {
  id: string;
  receipt_no: string;
  paid_on: string | null;
  amount: string;
  adjustment_total: string;
  mode: string;
}

export interface FeeInvoiceItem {
  id: string;
  invoice_no: string;
  title: string;
  amount: string;
  paid: string;
  balance: string;
  due_date: string;
  status: string;
  payments: FeePaymentItem[];
}

export interface FeesSummary {
  total: string;
  paid: string;
  balance: string;
  overdue_invoices: number;
  online_payment_enabled: boolean;
  invoices: FeeInvoiceItem[];
}

export interface ExamScheduleItem {
  exam: string;
  date: string;
  start_time: string;
  end_time: string;
  subject: string;
  venue: string;
}

export interface AdmitCardItem {
  exam: string;
  exam_start_date: string;
  exam_end_date: string;
  issued_at: string;
}

export interface NoticeItem {
  title: string;
  body: string;
  category: string;
  publish_on: string;
  event_date: string | null;
}

export interface ChildPortal {
  id: string;
  name: string;
  roll_no: string;
  admission_no: string;
  class_level: string;
  classroom: string;
  school_name: string;
  profile: ChildProfile;
  attendance: AttendanceSummary;
  attendance_history: AttendanceHistoryItem[];
  results: ResultItem[];
  timetable: TimetableItem[];
  homework: HomeworkItem[];
  leave_requests: LeaveRequestItem[];
  fees: FeesSummary;
  exam_schedule: ExamScheduleItem[];
  admit_cards: AdmitCardItem[];
  notices: NoticeItem[];
}

export interface ParentPortal {
  children: ChildPortal[];
}

/** Single aggregate call backing the parent "Family Overview" dashboard —
 * mirrors frontend's /parent-dashboard page, which also calls this once per
 * load rather than hitting a separate endpoint per section. */
export async function fetchParentPortal(): Promise<ParentPortal> {
  const res = await apiFetch("/api/v1/parent-portal/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as ParentPortal;
}

export interface ChildTeacher {
  id: string;
  name: string;
}

/** Teachers assigned to any of the parent's linked, active children's classrooms —
 * used to populate the teacher picker when requesting a Parent-Teacher appointment. */
export async function fetchMyChildrenTeachers(): Promise<ChildTeacher[]> {
  const res = await apiFetch("/api/v1/teachers/my-children-teachers/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as ChildTeacher[];
}

export interface AppointmentRow {
  id: string;
  parent: string;
  parent_name: string;
  teacher: string;
  teacher_name: string;
  starts_at: string;
  ends_at: string;
  mode: string;
  note: string;
  status: string;
  response_note: string;
}

export function fetchMyAppointments(): Promise<AppointmentRow[]> {
  return fetchPage<AppointmentRow>("/api/v1/parent-teacher-appointments/?page_size=100");
}

export async function createAppointment(body: {
  teacher: string;
  starts_at: string;
  ends_at: string;
  mode: string;
  note?: string;
}): Promise<AppointmentRow> {
  const res = await apiFetch("/api/v1/parent-teacher-appointments/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AppointmentRow;
}

export async function cancelAppointment(id: string): Promise<AppointmentRow> {
  const res = await apiFetch(`/api/v1/parent-teacher-appointments/${id}/`, { method: "PATCH", body: JSON.stringify({ status: "cancelled" }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AppointmentRow;
}

// ---------------------------------------------------------------- Student

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** Follows paginated `next` links so mobile lists do not silently truncate
 * beyond the first page (while staying safe if a backend sends absolute URLs). */
function nextApiPath(nextUrl: string): string {
  const apiIndex = nextUrl.indexOf("/api/v1/");
  return apiIndex >= 0 ? nextUrl.slice(apiIndex) : nextUrl;
}

async function fetchPage<T>(path: string, maxPages = 50): Promise<T[]> {
  const out: T[] = [];
  let currentPath: string | null = path;
  for (let page = 1; currentPath && page <= maxPages; page += 1) {
    const res = await apiFetch(currentPath);
    const data = await parseBody(res);
    if (!res.ok) throw new ApiError(res.status, data);
    const body = data as Page<T>;
    out.push(...body.results);
    if (!body.next) return out;
    currentPath = nextApiPath(body.next);
  }
  throw new Error("Could not load all records because the list exceeded the page limit.");
}

export interface StudentAttendanceSummary {
  student: string;
  student_name: string;
  admission_no: string;
  roll_no: string;
  present: number;
  absent: number;
  late: number;
  leave: number;
  total: number;
  percentage: number | null;
}

export interface StudentAttendanceRow {
  id: string;
  date: string;
  status: string;
  remarks: string;
}

export async function fetchMyAttendanceSummary(): Promise<StudentAttendanceSummary[]> {
  const res = await apiFetch("/api/v1/attendance/summary/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentAttendanceSummary[];
}

export function fetchMyAttendance(): Promise<StudentAttendanceRow[]> {
  return fetchPage<StudentAttendanceRow>("/api/v1/attendance/?page_size=200");
}

export interface StudentHomeworkRow {
  id: string;
  title: string;
  description: string;
  subject_name: string;
  assigned_on: string;
  due_date: string;
}

export function fetchMyHomework(): Promise<StudentHomeworkRow[]> {
  return fetchPage<StudentHomeworkRow>("/api/v1/homework/?page_size=100");
}

export interface StudentTimetableRow {
  id: string;
  day: number;
  day_name: string;
  period: number;
  start_time: string;
  end_time: string;
  subject_name: string;
  teacher_name: string;
  room: string;
}

export function fetchMyTimetable(): Promise<StudentTimetableRow[]> {
  return fetchPage<StudentTimetableRow>("/api/v1/timetable/?page_size=100");
}

export interface StudentFeeInvoiceRow {
  id: string;
  invoice_no: string;
  title: string;
  amount: string;
  discount: string;
  fine: string;
  balance: string;
  due_date: string;
  status: string;
}

export function fetchMyFeeInvoices(): Promise<StudentFeeInvoiceRow[]> {
  return fetchPage<StudentFeeInvoiceRow>("/api/v1/fee-invoices/?page_size=100");
}

export interface StudentExamRow {
  id: string;
  name: string;
  start_date: string;
  end_date: string;
  status: string;
  results_published: boolean;
  results_locked: boolean;
}

export function fetchMyExams(): Promise<StudentExamRow[]> {
  return fetchPage<StudentExamRow>("/api/v1/exams/exams/?page_size=50");
}

export interface StudentExamScheduleRow {
  id: string;
  exam: string;
  subject: string;
  date: string;
  start_time: string;
  end_time: string;
  max_marks: number;
  pass_marks: number;
  venue: string;
}

export function fetchMyExamSchedule(): Promise<StudentExamScheduleRow[]> {
  return fetchPage<StudentExamScheduleRow>("/api/v1/exams/schedules/?page_size=100");
}

export interface StudentResultRow {
  id: string;
  exam: string;
  exam_name: string;
  subject: string;
  subject_name: string;
  max_marks: number | null;
  pass_marks: number | null;
  marks_obtained: string | null;
  is_absent: boolean;
  remarks: string;
}

export function fetchMyResults(): Promise<StudentResultRow[]> {
  return fetchPage<StudentResultRow>("/api/v1/exams/results/?page_size=200");
}

export interface StudentAdmitCardRow {
  id: string;
  exam_name: string;
  exam_start_date: string;
  exam_end_date: string;
  roll_no: string;
  code: string;
  is_revoked: boolean;
}

export function fetchMyAdmitCards(): Promise<StudentAdmitCardRow[]> {
  return fetchPage<StudentAdmitCardRow>("/api/v1/exams/admit-cards/?page_size=50");
}

export interface StudentNoticeRow {
  id: string;
  title: string;
  body: string;
  category: string;
  publish_on: string;
  is_pinned: boolean;
}

export function fetchMyNotices(): Promise<StudentNoticeRow[]> {
  return fetchPage<StudentNoticeRow>("/api/v1/notices/?page_size=50");
}

export interface StudentIdCardRow {
  id: string;
  code: string;
  reference_no: string;
  issued_on: string;
  valid_until: string;
  is_valid: boolean;
  is_revoked: boolean;
  holder_name: string;
  holder_photo: string | null;
  school_name: string;
}

export function fetchMyIdCards(): Promise<StudentIdCardRow[]> {
  return fetchPage<StudentIdCardRow>("/api/v1/id-cards/?page_size=10");
}

export interface StudentLeaveRequestRow {
  id: string;
  from_date: string;
  to_date: string;
  reason: string;
  status: string;
  days: number;
}

export function fetchMyLeaveRequests(): Promise<StudentLeaveRequestRow[]> {
  return fetchPage<StudentLeaveRequestRow>("/api/v1/leave-requests/?page_size=50");
}

export async function createLeaveRequest(body: { from_date: string; to_date: string; reason: string }): Promise<StudentLeaveRequestRow> {
  const res = await apiFetch("/api/v1/leave-requests/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentLeaveRequestRow;
}

// ---- Teacher ----

export interface TeacherCourseRow {
  id: string;
  name: string;
  code: string;
}

export function fetchCourses(): Promise<TeacherCourseRow[]> {
  return fetchPage<TeacherCourseRow>("/api/v1/academics/courses/?page_size=200");
}

export interface TeacherSubjectRow {
  id: string;
  course: string;
  name: string;
  code: string;
}

export function fetchSubjects(): Promise<TeacherSubjectRow[]> {
  return fetchPage<TeacherSubjectRow>("/api/v1/academics/subjects/?page_size=200");
}

export interface TeacherClassroomRow {
  id: string;
  course: string;
  academic_year: string;
  section: string;
  capacity: number;
  class_teacher: string | null;
  label: string;
}

export function fetchMyClassrooms(): Promise<TeacherClassroomRow[]> {
  return fetchPage<TeacherClassroomRow>("/api/v1/academics/classrooms/?page_size=200");
}

export interface TeacherAssignmentRow {
  id: string;
  classroom: string;
  subject: string;
  teacher: string;
}

export function fetchMyTeachingAssignments(): Promise<TeacherAssignmentRow[]> {
  return fetchPage<TeacherAssignmentRow>("/api/v1/academics/teaching-assignments/?page_size=200");
}

export interface TeacherStudentRow {
  id: string;
  admission_no: string;
  roll_no: string;
  class_level: string;
  classroom: string | null;
  classroom_name: string;
  is_active: boolean;
  user: { id: string; first_name: string; last_name: string; email: string };
}

export function fetchMyStudents(): Promise<TeacherStudentRow[]> {
  return fetchPage<TeacherStudentRow>("/api/v1/students/?page_size=200");
}

export async function fetchClassAttendance(classroom: string, date: string) {
  const records: (StudentAttendanceRow & { student: string })[] = [];
  for (let page = 1; ; page++) {
    const query = new URLSearchParams({ classroom, date, page: String(page), page_size: "200" });
    const response = await apiFetch(`/api/v1/attendance/?${query}`);
    const data = await parseBody(response);
    if (!response.ok) throw new ApiError(response.status, data);
    const batch = data as Page<StudentAttendanceRow & { student: string }>;
    records.push(...batch.results);
    if (!batch.next) return records;
  }
}

export async function markAttendance(body: {
  classroom: string;
  date: string;
  entries: { student: string; status: "present" | "absent" | "late" | "leave"; remarks?: string }[];
}): Promise<{ saved: number; detail: string }> {
  const res = await apiFetch("/api/v1/attendance/mark/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { saved: number; detail: string };
}

export async function createHomework(body: {
  classroom: string;
  subject: string;
  title: string;
  description?: string;
  assigned_on?: string;
  due_date: string;
}): Promise<StudentHomeworkRow> {
  const res = await apiFetch("/api/v1/homework/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentHomeworkRow;
}

export async function submitSingleResult(body: {
  exam: string;
  student: string;
  subject: string;
  marks_obtained?: number | null;
  is_absent?: boolean;
  remarks?: string;
}): Promise<StudentResultRow> {
  const res = await apiFetch("/api/v1/exams/results/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentResultRow;
}

export async function updateResult(
  id: string,
  body: { marks_obtained?: number | null; is_absent?: boolean; remarks?: string }
): Promise<StudentResultRow> {
  const res = await apiFetch(`/api/v1/exams/results/${id}/`, { method: "PATCH", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentResultRow;
}

export async function submitBulkResults(body: {
  exam: string;
  subject: string;
  entries: { student: string; marks_obtained?: number | null; is_absent?: boolean; remarks?: string }[];
}): Promise<{ saved: number }> {
  const res = await apiFetch("/api/v1/exams/results/bulk/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { saved: number };
}

// ---- School Admin ----

export interface AdminOverview {
  school_count: number;
  students: { total: number; active: number; inactive: number; boys: number; girls: number; other: number; unspecified: number };
  teachers: { total: number; active: number; inactive: number };
  pending_registrations: { students: number; teachers: number; total: number };
  academics: { academic_years: number; courses: number; classrooms: number; exams: number; admit_cards: number; published_results: number };
  analytics: {
    attendance_last_30_days: { records: number; present: number; absent: number; rate: number };
    fees: { invoiced: string; collected: string; invoice_count: number };
    results: { average_marks: number | null };
  };
}

export async function fetchAdminOverview(): Promise<AdminOverview> {
  const res = await apiFetch("/api/v1/admin-overview/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AdminOverview;
}

export interface AdminTeacherRow {
  id: string;
  employee_id: string;
  phone: string;
  qualification: string;
  is_public: boolean;
  joining_date: string | null;
  is_active: boolean;
  user: { id: string; first_name: string; last_name: string; email: string };
}

export function fetchAllTeachers(): Promise<AdminTeacherRow[]> {
  return fetchPage<AdminTeacherRow>("/api/v1/teachers/?page_size=200");
}

export async function createTeacher(body: {
  email: string;
  first_name: string;
  last_name?: string;
  password: string;
  phone?: string;
  employee_id: string;
  qualification?: string;
  is_public?: boolean;
  joining_date?: string | null;
}): Promise<AdminTeacherRow> {
  const res = await apiFetch("/api/v1/teachers/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AdminTeacherRow;
}

export async function updateTeacher(id: string, body: Record<string, unknown>): Promise<AdminTeacherRow> {
  const res = await apiFetch(`/api/v1/teachers/${id}/`, { method: "PATCH", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AdminTeacherRow;
}

export function fetchAllStudents(): Promise<TeacherStudentRow[]> {
  return fetchPage<TeacherStudentRow>("/api/v1/students/?page_size=200");
}

export async function createStudent(body: {
  email: string;
  first_name: string;
  last_name?: string;
  password: string;
  phone?: string;
  admission_no: string;
  roll_no?: string;
  class_level?: string;
  classroom?: string | null;
  father_name: string;
  mother_name: string;
  guardian_phone?: string;
  gender?: string;
  date_of_birth?: string | null;
}): Promise<TeacherStudentRow> {
  const res = await apiFetch("/api/v1/students/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as TeacherStudentRow;
}

export async function updateStudent(id: string, body: Record<string, unknown>): Promise<TeacherStudentRow> {
  const res = await apiFetch(`/api/v1/students/${id}/`, { method: "PATCH", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as TeacherStudentRow;
}

export async function createAcademicYear(body: { name: string; start_date: string; end_date: string; is_current?: boolean }): Promise<{ id: string }> {
  const res = await apiFetch("/api/v1/academics/academic-years/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { id: string };
}

export function fetchAcademicYears(): Promise<{ id: string; name: string; start_date: string; end_date: string; is_current: boolean; label: string }[]> {
  return fetchPage("/api/v1/academics/academic-years/?page_size=200");
}

export async function createCourse(body: { name: string; code: string; description?: string }): Promise<TeacherCourseRow> {
  const res = await apiFetch("/api/v1/academics/courses/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as TeacherCourseRow;
}

export async function createSubject(body: { course: string; name: string; code: string }): Promise<TeacherSubjectRow> {
  const res = await apiFetch("/api/v1/academics/subjects/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as TeacherSubjectRow;
}

export async function createClassroom(body: {
  course: string;
  academic_year: string;
  section?: string;
  capacity?: number;
  class_teacher?: string | null;
}): Promise<TeacherClassroomRow> {
  const res = await apiFetch("/api/v1/academics/classrooms/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as TeacherClassroomRow;
}

export async function createTeachingAssignment(body: { classroom: string; subject: string; teacher: string }): Promise<TeacherAssignmentRow> {
  const res = await apiFetch("/api/v1/academics/teaching-assignments/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as TeacherAssignmentRow;
}

export function fetchAllClassrooms(): Promise<TeacherClassroomRow[]> {
  return fetchPage<TeacherClassroomRow>("/api/v1/academics/classrooms/?page_size=200");
}

export function fetchAllAssignments(): Promise<TeacherAssignmentRow[]> {
  return fetchPage<TeacherAssignmentRow>("/api/v1/academics/teaching-assignments/?page_size=200");
}

export interface AdminFeeStructureRow {
  id: string;
  name: string;
  academic_year: string | null;
  academic_year_name: string;
  class_level: string;
  amount: string;
  due_date: string;
  description: string;
  is_active: boolean;
  invoice_count: number;
}

export function fetchFeeStructures(): Promise<AdminFeeStructureRow[]> {
  return fetchPage<AdminFeeStructureRow>("/api/v1/fee-structures/?page_size=100");
}

export async function createFeeStructure(body: {
  name: string;
  academic_year?: string | null;
  class_level?: string;
  amount: number;
  due_date: string;
  description?: string;
}): Promise<AdminFeeStructureRow> {
  const res = await apiFetch("/api/v1/fee-structures/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AdminFeeStructureRow;
}

export async function generateInvoicesForStructure(structureId: string): Promise<{ created: number; detail: string }> {
  const res = await apiFetch(`/api/v1/fee-structures/${structureId}/generate-invoices/`, { method: "POST" });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { created: number; detail: string };
}

export interface AdminFeeInvoiceRow {
  id: string;
  student: string;
  student_name: string;
  admission_no: string;
  class_level: string;
  invoice_no: string;
  title: string;
  amount: string;
  discount: string;
  fine: string;
  due_date: string;
  total: string;
  paid: string;
  balance: string;
  status: string;
}

export function fetchAllFeeInvoices(statusFilter?: string): Promise<AdminFeeInvoiceRow[]> {
  const qs = statusFilter ? `&status_filter=${encodeURIComponent(statusFilter)}` : "";
  return fetchPage<AdminFeeInvoiceRow>(`/api/v1/fee-invoices/?page_size=200${qs}`);
}

export interface FeeInvoiceSummary {
  invoices: number;
  total: string;
  collected: string;
  due: string;
  overdue: number;
}

export async function fetchFeeInvoiceSummary(): Promise<FeeInvoiceSummary> {
  const res = await apiFetch("/api/v1/fee-invoices/summary/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as FeeInvoiceSummary;
}

export interface AdminFeePaymentRow {
  id: string;
  invoice: string;
  invoice_no: string;
  invoice_title: string;
  student_name: string;
  admission_no: string;
  receipt_no: string;
  amount: string;
  paid_on: string;
  mode: string;
  reference: string;
}

export function fetchAllFeePayments(): Promise<AdminFeePaymentRow[]> {
  return fetchPage<AdminFeePaymentRow>("/api/v1/fee-payments/?page_size=200");
}

export async function recordFeePayment(body: {
  invoice: string;
  amount: number;
  paid_on?: string;
  mode?: string;
  reference?: string;
}): Promise<AdminFeePaymentRow> {
  const res = await apiFetch("/api/v1/fee-payments/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AdminFeePaymentRow;
}

export async function fetchCollectionSummary(): Promise<{ today: string; this_month: string }> {
  const res = await apiFetch("/api/v1/fee-payments/collection/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { today: string; this_month: string };
}

export async function createExam(body: {
  name: string;
  course: string;
  academic_year: string;
  start_date: string;
  end_date: string;
  status?: string;
}): Promise<StudentExamRow> {
  const res = await apiFetch("/api/v1/exams/exams/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentExamRow;
}

export function fetchAllExams(): Promise<StudentExamRow[]> {
  return fetchPage<StudentExamRow>("/api/v1/exams/exams/?page_size=50");
}

export async function updateExamStatus(examId: string, status: string): Promise<StudentExamRow> {
  const res = await apiFetch(`/api/v1/exams/exams/${examId}/`, { method: "PATCH", body: JSON.stringify({ status }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentExamRow;
}

export async function createExamSchedule(body: {
  exam: string;
  subject: string;
  date: string;
  start_time: string;
  end_time: string;
  max_marks?: number;
  pass_marks?: number;
  venue?: string;
}): Promise<StudentExamScheduleRow> {
  const res = await apiFetch("/api/v1/exams/schedules/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentExamScheduleRow;
}

export async function publishExamResults(examId: string): Promise<{ detail: string }> {
  const res = await apiFetch(`/api/v1/exams/exams/${examId}/publish-results/`, { method: "POST" });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { detail: string };
}

export async function unlockExamResults(examId: string): Promise<{ detail: string }> {
  const res = await apiFetch(`/api/v1/exams/exams/${examId}/unlock-results/`, { method: "POST" });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { detail: string };
}

export async function generateAdmitCards(examId: string): Promise<{ created: number; total_students: number }> {
  const res = await apiFetch(`/api/v1/exams/exams/${examId}/generate-admit-cards/`, { method: "POST" });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { created: number; total_students: number };
}

export async function createNotice(body: {
  title: string;
  body: string;
  category?: string;
  audience?: string;
  class_level?: string;
  event_date?: string | null;
  publish_on?: string;
  expires_on?: string | null;
  is_pinned?: boolean;
}): Promise<StudentNoticeRow> {
  const res = await apiFetch("/api/v1/notices/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentNoticeRow;
}

export function fetchAllNotices(): Promise<StudentNoticeRow[]> {
  return fetchPage<StudentNoticeRow>("/api/v1/notices/?page_size=50");
}

export async function markAttendanceForClassroom(body: {
  classroom: string;
  date: string;
  entries: { student: string; status: "present" | "absent" | "late" | "leave"; remarks?: string }[];
}): Promise<{ saved: number; detail: string }> {
  return markAttendance(body);
}

export interface AdminIdCardRow {
  id: string;
  holder_type: "student" | "teacher";
  student: string | null;
  teacher: string | null;
  code: string;
  issued_on: string;
  valid_until: string;
  is_revoked: boolean;
  is_valid: boolean;
  holder_name: string;
  holder_photo: string | null;
  reference_no: string;
}

export function fetchAllIdCards(): Promise<AdminIdCardRow[]> {
  return fetchPage<AdminIdCardRow>("/api/v1/id-cards/?page_size=200");
}

export async function reissueIdCard(id: string): Promise<AdminIdCardRow> {
  const res = await apiFetch(`/api/v1/id-cards/${id}/reissue/`, { method: "POST" });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AdminIdCardRow;
}

export async function revokeIdCard(id: string): Promise<AdminIdCardRow> {
  const res = await apiFetch(`/api/v1/id-cards/${id}/revoke/`, { method: "POST" });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AdminIdCardRow;
}

export interface AdmitCardRow {
  id: string;
  exam: string;
  exam_name: string;
  exam_start_date: string;
  exam_end_date: string;
  course_name: string;
  academic_year_name: string;
  student: string;
  student_name: string;
  admission_no: string;
  roll_no: string;
  class_level: string;
  code: string;
  is_revoked: boolean;
}

export function fetchAllAdmitCards(): Promise<AdmitCardRow[]> {
  return fetchPage<AdmitCardRow>("/api/v1/exams/admit-cards/?page_size=200");
}

export async function revokeAdmitCard(id: string): Promise<AdmitCardRow> {
  const res = await apiFetch(`/api/v1/exams/admit-cards/${id}/revoke/`, { method: "POST" });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AdmitCardRow;
}

export interface AdminLibraryBookRow {
  id: string;
  title: string;
  author: string;
  isbn: string;
  category: string;
  total_copies: number;
  available_copies: number;
  is_active: boolean;
}

export function fetchLibraryBooks(): Promise<AdminLibraryBookRow[]> {
  return fetchPage<AdminLibraryBookRow>("/api/v1/library-books/?page_size=200");
}

export async function createLibraryBook(body: {
  title: string;
  author?: string;
  isbn?: string;
  category?: string;
  total_copies?: number;
  available_copies?: number;
}): Promise<AdminLibraryBookRow> {
  const res = await apiFetch("/api/v1/library-books/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AdminLibraryBookRow;
}

export interface AdminLibraryLoanRow {
  id: string;
  book: string;
  book_title: string;
  student: string;
  student_name: string;
  issued_on: string;
  due_on: string;
  returned_on: string | null;
  fine_amount: string;
  is_open: boolean;
}

export function fetchLibraryLoans(): Promise<AdminLibraryLoanRow[]> {
  return fetchPage<AdminLibraryLoanRow>("/api/v1/library-loans/?page_size=200");
}

export async function createLibraryLoan(body: { book: string; student: string; due_on: string }): Promise<AdminLibraryLoanRow> {
  const res = await apiFetch("/api/v1/library-loans/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AdminLibraryLoanRow;
}

export async function returnLibraryLoan(id: string): Promise<AdminLibraryLoanRow> {
  const res = await apiFetch(`/api/v1/library-loans/${id}/return_book/`, { method: "POST" });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as AdminLibraryLoanRow;
}

// ---- Communication Hub (parent/teacher/school_admin only — backend 403s students) ----

export interface CommunicationMessageRow {
  id: string;
  title: string;
  body: string;
  audience: string;
  class_level: string;
  publish_at: string;
  sender_name: string;
  send_email: boolean;
  is_read: boolean;
  delivered: boolean;
}

export async function fetchCommunicationHub(): Promise<{ items: CommunicationMessageRow[]; unread_count: number }> {
  const res = await apiFetch("/api/v1/communication/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { items: CommunicationMessageRow[]; unread_count: number };
}

export async function sendCommunication(body: {
  title: string;
  body: string;
  audience?: "parents" | "teachers" | "all";
  class_level?: string;
  publish_at?: string | null;
  send_email?: boolean;
}): Promise<CommunicationMessageRow> {
  const res = await apiFetch("/api/v1/communication/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as CommunicationMessageRow;
}

export async function markCommunicationRead(id: string): Promise<{ marked_read: boolean }> {
  const res = await apiFetch(`/api/v1/communication/${id}/read/`, { method: "POST", body: JSON.stringify({}) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { marked_read: boolean };
}

// ---- Rate Teachers (student submits; school_admin views all — no teacher-self-view endpoint exists) ----

export interface MyTeacherRatingRow {
  id: string;
  name: string;
  photo_url: string | null;
  subjects: { course: string; subject: string }[];
  rating: number | null;
  feedback: string;
}

export async function fetchMyTeacherRatings(): Promise<MyTeacherRatingRow[]> {
  const res = await apiFetch("/api/v1/teachers/my-ratings/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as MyTeacherRatingRow[];
}

export async function submitTeacherRating(body: { teacher_id: string; rating: number; feedback?: string }): Promise<{ id: string; rating: number; feedback: string }> {
  const res = await apiFetch("/api/v1/teachers/my-ratings/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { id: string; rating: number; feedback: string };
}

export interface AdminTeacherRatingRow {
  id: string;
  teacher_name: string;
  student_name: string;
  school_name: string;
  rating: number;
  feedback: string;
  updated_at: string;
}

export function fetchAllTeacherRatings(): Promise<AdminTeacherRatingRow[]> {
  return fetchPage<AdminTeacherRatingRow>("/api/v1/teachers/ratings/?page_size=200");
}

// ---------------------------------------------------------------- Audit logs

export interface AuditLogRow {
  id: number;
  created_at: string;
  user_email: string | null;
  user_name: string;
  user_role: string;
  school_name: string;
  action: string;
  model: string;
  object_id: string;
  changes: Record<string, unknown>;
  ip_address: string | null;
}

export function fetchAuditLogs(): Promise<AuditLogRow[]> {
  return fetchPage<AuditLogRow>("/api/v1/audit-logs/?page_size=100");
}

// ---------------------------------------------------------------- Security events & alerts

export interface SecurityEventRow {
  id: string;
  created_at: string;
  kind: string;
  email: string;
  user_id: string | null;
  school_id: string | null;
  ip_address: string | null;
  details: Record<string, unknown>;
}

export async function fetchSecurityEvents(): Promise<SecurityEventRow[]> {
  const res = await apiFetch("/api/v1/security-events/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return (data as { results: SecurityEventRow[] }).results;
}

export interface SecurityAlertRow {
  fingerprint: string;
  email: string;
  ip_address: string | null;
  attempts: number;
  severity: "critical" | "high";
  window_minutes: number;
  acknowledged: boolean;
  acknowledged_at: string | null;
  acknowledgement_note: string;
}

export async function fetchSecurityAlerts(): Promise<SecurityAlertRow[]> {
  const res = await apiFetch("/api/v1/security-events/alerts/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return (data as { results: SecurityAlertRow[] }).results;
}

export async function acknowledgeSecurityAlert(fingerprint: string, note = ""): Promise<SecurityAlertRow> {
  const res = await apiFetch(`/api/v1/security-events/alerts/${encodeURIComponent(fingerprint)}/acknowledge/`, {
    method: "POST",
    body: JSON.stringify({ note }),
  });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as SecurityAlertRow;
}

// ---------------------------------------------------------------- Support inbox

export interface SupportRequestRow {
  id: string;
  name: string;
  phone: string;
  email: string;
  role: string;
  school_name: string | null;
  category: string;
  subject: string;
  message: string;
  status: "open" | "in_progress" | "resolved";
  created_at: string;
  updated_at: string;
}

export async function fetchSupportRequests(): Promise<{ rows: SupportRequestRow[]; openCount: number }> {
  const res = await apiFetch("/api/v1/support-requests/?page_size=100");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  const body = data as { results: SupportRequestRow[]; open_count: number };
  return { rows: body.results, openCount: body.open_count };
}

export interface SupportMessageRow {
  id: string;
  sender_type: string;
  sender_name: string;
  body: string;
  created_at: string;
}

export async function fetchSupportMessages(id: string): Promise<SupportMessageRow[]> {
  const res = await apiFetch(`/api/v1/support-requests/${id}/messages/`);
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as SupportMessageRow[];
}

export async function postSupportMessage(id: string, body: string): Promise<SupportMessageRow> {
  const res = await apiFetch(`/api/v1/support-requests/${id}/messages/`, { method: "POST", body: JSON.stringify({ body }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as SupportMessageRow;
}

export async function updateSupportRequestStatus(id: string, status: "open" | "in_progress" | "resolved"): Promise<SupportRequestRow> {
  const res = await apiFetch(`/api/v1/support-requests/${id}/`, { method: "PATCH", body: JSON.stringify({ status }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as SupportRequestRow;
}

// ---------------------------------------------------------------- Parent access (school_admin only)

export interface ParentLinkRow {
  id: string;
  is_active: boolean;
  parent: { id: string; name: string; email: string; phone: string };
  student: { id: string; name: string; roll_no: string; admission_no: string; class_level: string; classroom: string };
}

export function fetchParentLinks(): Promise<ParentLinkRow[]> {
  return fetchPage<ParentLinkRow>("/api/v1/parent-links/?page_size=200");
}

export async function createParentLink(body: {
  student: string;
  email: string;
  first_name: string;
  last_name?: string;
  phone?: string;
  password?: string;
}): Promise<ParentLinkRow> {
  const res = await apiFetch("/api/v1/parent-links/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as ParentLinkRow;
}

export async function deleteParentLink(id: string): Promise<void> {
  const res = await apiFetch(`/api/v1/parent-links/${id}/`, { method: "DELETE" });
  if (!res.ok) {
    const data = await parseBody(res);
    throw new ApiError(res.status, data);
  }
}

// ---------------------------------------------------------------- Promote students

export interface PromotionBatchRow {
  batch: string;
  year: string;
  from_class_level: string;
  undone: boolean;
  total: number;
  promoted: number;
  detained: number;
  passed_out: number;
  at: string;
  by: string;
}

export async function fetchPromotionBatches(): Promise<PromotionBatchRow[]> {
  const res = await apiFetch("/api/v1/students/promotions/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as PromotionBatchRow[];
}

export async function promoteStudents(body: {
  from_class_level: string;
  target_year: string;
  to_classroom?: string;
  detain_classroom?: string;
  decisions: { student: string; action: "promote" | "detain" | "pass_out" }[];
  from_classroom?: string;
  reset_roll_no?: boolean;
  renew_id_cards?: boolean;
  make_year_current?: boolean;
}): Promise<{ batch: string; year: string; promoted: number; detained: number; passed_out: number; detail: string }> {
  const res = await apiFetch("/api/v1/students/promote/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { batch: string; year: string; promoted: number; detained: number; passed_out: number; detail: string };
}

export async function undoPromotion(batch: string): Promise<{ restored: number; detail: string }> {
  const res = await apiFetch("/api/v1/students/undo-promotion/", { method: "POST", body: JSON.stringify({ batch }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { restored: number; detail: string };
}

// ---------------------------------------------------------------- Schools (super_admin)

export interface SchoolRow {
  id: string;
  name: string;
  code: string;
  email: string;
  city: string;
  state: string;
  plan: string;
  is_active: boolean;
}

export function fetchSchools(): Promise<SchoolRow[]> {
  return fetchPage<SchoolRow>("/api/v1/schools/?page_size=200");
}

// ---------------------------------------------------------------- Accounts staff (super_admin only, create-only)

export async function createAccountantStaff(
  schoolId: string,
  body: { email: string; first_name: string; last_name?: string; phone?: string; password: string },
): Promise<{ id: string; email: string }> {
  const form = new FormData();
  form.append("email", body.email);
  form.append("first_name", body.first_name);
  form.append("last_name", body.last_name ?? "");
  form.append("phone", body.phone ?? "");
  form.append("password", body.password);
  const res = await apiFetch(`/api/v1/schools/${schoolId}/create-accountant/`, { method: "POST", body: form });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { id: string; email: string };
}

// ---------------------------------------------------------------- Import students

export interface ImportPreviewRow {
  row: number;
  admission_no: string;
  name: string;
  class_level: string;
  section: string;
  email: string;
}

export interface ImportErrorRow {
  row: number;
  admission_no: string;
  name: string;
  errors: Record<string, unknown>;
}

export interface ImportJobRow {
  id: string;
  status: string;
  total: number;
  done: number;
  error: string;
  file_name: string;
  created_at: string;
  credentials_available: boolean;
  created: number;
}

export interface ImportPreviewResult {
  total: number;
  valid: number;
  invalid: number;
  errors: ImportErrorRow[];
  preview: ImportPreviewRow[];
  job: ImportJobRow | null;
  detail: string | null;
}

export async function importStudentsFile(fileUri: string, fileName: string, mimeType: string, dryRun: boolean): Promise<ImportPreviewResult> {
  const form = new FormData();
  form.append("file", { uri: fileUri, name: fileName, type: mimeType } as unknown as Blob);
  const res = await apiFetch(`/api/v1/students/import/?dry_run=${dryRun ? "true" : "false"}`, { method: "POST", body: form });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as ImportPreviewResult;
}

export async function fetchImportStatus(jobId: string): Promise<ImportJobRow> {
  const res = await apiFetch(`/api/v1/students/import-status/?job=${jobId}`);
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as ImportJobRow;
}

// ---------------------------------------------------------------- Subscription plans (super_admin)

export interface SubscriptionPlanRow {
  code: string;
  name: string;
  amount: string;
  term: string;
  modules: string[];
}

export async function fetchSubscriptionCatalog(): Promise<SubscriptionPlanRow[]> {
  const res = await apiFetch("/api/v1/subscriptions/catalog/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return (data as { plans: SubscriptionPlanRow[] }).plans;
}

export interface SchoolSubscriptionUsageRow {
  school_id: string;
  school: string;
  code: string;
  plan: string;
  status: string;
  expires_at: string | null;
  grace_until: string | null;
  active_users: number;
}

export async function fetchSubscriptionUsage(): Promise<{ schools: SchoolSubscriptionUsageRow[]; totalSchools: number; activeSchools: number }> {
  const res = await apiFetch("/api/v1/subscriptions/usage/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  const body = data as { schools: SchoolSubscriptionUsageRow[]; total_schools: number; active_schools: number };
  return { schools: body.schools, totalSchools: body.total_schools, activeSchools: body.active_schools };
}

// ---------------------------------------------------------------- Student documents

export interface StudentRecordRow {
  student_name: string;
  admission_no: string;
  documents: { kind: string; reference: string; verified: boolean }[];
  withdrawal: { left_on: string; reason: string } | null;
  certificates: { id: string; number: string; kind: string; issued_on: string; snapshot: Record<string, unknown> }[];
}

export async function fetchStudentRecord(studentId: string): Promise<StudentRecordRow> {
  const res = await apiFetch(`/api/v1/students/${studentId}/records/`);
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentRecordRow;
}

export async function saveStudentDocument(
  studentId: string,
  body: { kind: "birth" | "prior_record" | "address" | "other"; reference: string; verified: boolean },
): Promise<StudentRecordRow> {
  const res = await apiFetch(`/api/v1/students/${studentId}/records/document/`, { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentRecordRow;
}

export async function recordStudentWithdrawal(studentId: string, body: { left_on: string; reason: string }): Promise<StudentRecordRow> {
  const res = await apiFetch(`/api/v1/students/${studentId}/records/withdrawal/`, { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentRecordRow;
}

export async function issueStudentCertificate(studentId: string, kind: "transfer" | "bonafide"): Promise<StudentRecordRow> {
  const res = await apiFetch(`/api/v1/students/${studentId}/records/certificate/`, { method: "POST", body: JSON.stringify({ kind }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StudentRecordRow;
}

// ---------------------------------------------------------------- Scheduled reports

export interface ScheduledReportRow {
  id: string;
  report_type: "attendance" | "fees" | "results";
  frequency: "daily" | "weekly" | "monthly";
  recipient_email: string;
  next_run_at: string;
  is_active: boolean;
  last_run_at: string | null;
  last_status: string;
  last_error: string;
}

export function fetchScheduledReports(): Promise<ScheduledReportRow[]> {
  return fetchPage<ScheduledReportRow>("/api/v1/scheduled-reports/?page_size=100");
}

export async function createScheduledReport(body: {
  report_type: "attendance" | "fees" | "results";
  frequency?: "daily" | "weekly" | "monthly";
  recipient_email: string;
  next_run_at: string;
  is_active?: boolean;
}): Promise<ScheduledReportRow> {
  const res = await apiFetch("/api/v1/scheduled-reports/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as ScheduledReportRow;
}

export async function updateScheduledReport(id: string, body: { is_active?: boolean }): Promise<ScheduledReportRow> {
  const res = await apiFetch(`/api/v1/scheduled-reports/${id}/`, { method: "PATCH", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as ScheduledReportRow;
}

export async function deleteScheduledReport(id: string): Promise<void> {
  const res = await apiFetch(`/api/v1/scheduled-reports/${id}/`, { method: "DELETE" });
  if (!res.ok) {
    const data = await parseBody(res);
    throw new ApiError(res.status, data);
  }
}

// ---------------------------------------------------------------- STRE admin (stre_admin / super_admin)

export interface StreExamRow {
  id: string;
  title: string;
  code: string;
  exam_date: string;
  reporting_time: string | null;
  exam_time: string;
  venue: string;
  fee: string;
  last_date: string;
  registration_open: boolean;
  auto_admit_card: boolean;
  instructions: string;
  total_marks: number;
  merit_count: number;
  results_published: boolean;
  results_published_at: string | null;
  created_at: string;
  updated_at: string;
  registration_count: number;
  is_accepting: boolean;
  label: string;
}

export function fetchStreExams(): Promise<StreExamRow[]> {
  return fetchPage<StreExamRow>("/api/v1/stre/admin/exams/?page_size=100");
}

export async function createStreExam(body: {
  title?: string;
  code: string;
  exam_date: string;
  reporting_time?: string | null;
  exam_time?: string;
  venue?: string;
  fee?: string;
  last_date: string;
  registration_open?: boolean;
  auto_admit_card?: boolean;
  instructions?: string;
  total_marks?: number;
  merit_count?: number;
}): Promise<StreExamRow> {
  const res = await apiFetch("/api/v1/stre/admin/exams/", { method: "POST", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StreExamRow;
}

export async function updateStreExam(id: string, body: Record<string, unknown>): Promise<StreExamRow> {
  const res = await apiFetch(`/api/v1/stre/admin/exams/${id}/`, { method: "PATCH", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StreExamRow;
}

export interface StreDashboardRow {
  exams: number;
  open_exam: StreExamRow | null;
  closed_exams: { id: string; title: string; code: string; last_date: string; reason: string }[];
  registrations: number;
  support_open: number;
  today: number;
  payment_pending: number;
  to_verify: number;
  paid: number;
  admit_cards: number;
  collected: string;
}

export async function fetchStreDashboard(): Promise<StreDashboardRow> {
  const res = await apiFetch("/api/v1/stre/admin/dashboard/");
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StreDashboardRow;
}

export interface StreRegistrationRow {
  id: string;
  exam_id: string;
  exam_title: string;
  slot_id: string | null;
  slot_label: string;
  registration_no: string;
  first_name: string;
  last_name: string;
  full_name: string;
  email: string;
  mobile: string;
  father_name: string;
  gender: string;
  gender_label: string;
  caste_category: string;
  caste_category_label: string;
  state_code: string;
  state_label: string;
  school_name: string;
  class_level: string;
  address: string;
  subject: string;
  subject_interest: string;
  interests: string[];
  aim_of_life: string;
  aadhaar_number: string;
  photo_url: string | null;
  signature_url: string | null;
  status: string;
  status_label: string;
  amount: string;
  payment_method: string;
  payment_reference: string;
  payment_attempts: number;
  last_payment_status: string;
  last_payment_error: string;
  paid_at: string | null;
  roll_no: string;
  admit_card_issued_at: string | null;
  admit_card_sent_at: string | null;
  admin_note: string;
  created_at: string;
  updated_at: string;
}

export async function fetchStreRegistrations(params: {
  exam?: string;
  reg_status?: string;
  subject?: string;
  payment_issue?: string;
  search?: string;
} = {}): Promise<StreRegistrationRow[]> {
  const qs = new URLSearchParams({ page_size: "100" });
  if (params.exam) qs.set("exam", params.exam);
  if (params.reg_status) qs.set("reg_status", params.reg_status);
  if (params.subject) qs.set("subject", params.subject);
  if (params.payment_issue) qs.set("payment_issue", params.payment_issue);
  if (params.search) qs.set("search", params.search);
  return fetchPage<StreRegistrationRow>(`/api/v1/stre/admin/registrations/?${qs.toString()}`);
}

export interface StreRegistrationStats {
  total: number;
  by_status: Record<string, number>;
  collected: string;
  payment_failed: number;
  email_failed: number;
  auto_sync: boolean;
  last_payment_check: string | null;
}

export async function fetchStreRegistrationStats(exam?: string): Promise<StreRegistrationStats> {
  const qs = exam ? `?exam=${exam}` : "";
  const res = await apiFetch(`/api/v1/stre/admin/registrations/stats/${qs}`);
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StreRegistrationStats;
}

export async function markStreRegistrationPaid(id: string, reference = ""): Promise<StreRegistrationRow> {
  const res = await apiFetch(`/api/v1/stre/admin/registrations/${id}/mark-paid/`, { method: "POST", body: JSON.stringify({ reference }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StreRegistrationRow;
}

export async function cancelStreRegistration(id: string, note = ""): Promise<StreRegistrationRow> {
  const res = await apiFetch(`/api/v1/stre/admin/registrations/${id}/cancel/`, { method: "POST", body: JSON.stringify({ note }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StreRegistrationRow;
}

export async function issueStreAdmitCard(id: string, send = true): Promise<StreRegistrationRow & { email_sent: boolean }> {
  const res = await apiFetch(`/api/v1/stre/admin/registrations/${id}/issue-admit-card/`, { method: "POST", body: JSON.stringify({ send }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StreRegistrationRow & { email_sent: boolean };
}

export async function sendStreAdmitCard(id: string): Promise<{ detail: string }> {
  const res = await apiFetch(`/api/v1/stre/admin/registrations/${id}/send-admit-card/`, { method: "POST" });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { detail: string };
}

export async function generateStreAdmitCards(exam: string, send = true): Promise<{ issued: number; emailed: number; detail: string }> {
  const res = await apiFetch("/api/v1/stre/admin/registrations/generate-admit-cards/", { method: "POST", body: JSON.stringify({ exam, send }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { issued: number; emailed: number; detail: string };
}

// ---------------------------------------------------------------- STRE admin: support tickets

export interface StreSupportTicketRow {
  id: string;
  ticket_no: string;
  linked_registration_id: string | null;
  linked_candidate: string;
  registration_no: string;
  name: string;
  email: string;
  mobile: string;
  category: string;
  category_label: string;
  subject: string;
  message: string;
  status: "open" | "in_progress" | "resolved";
  status_label: string;
  admin_reply: string;
  replied_at: string | null;
  created_at: string;
  updated_at: string;
}

export function fetchStreSupportTickets(statusFilter?: string): Promise<StreSupportTicketRow[]> {
  const qs = new URLSearchParams({ page_size: "100" });
  if (statusFilter) qs.set("status_filter", statusFilter);
  return fetchPage<StreSupportTicketRow>(`/api/v1/stre/admin/support/?${qs.toString()}`);
}

export async function updateStreSupportTicket(
  id: string,
  body: { status?: "open" | "in_progress" | "resolved"; admin_reply?: string },
): Promise<StreSupportTicketRow> {
  const res = await apiFetch(`/api/v1/stre/admin/support/${id}/`, { method: "PATCH", body: JSON.stringify(body) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StreSupportTicketRow;
}

// ---------------------------------------------------------------- STRE admin: notices

export interface StreNoticeRow {
  id: string;
  title: string;
  body: string;
  is_pinned: boolean;
  is_active: boolean;
  publish_on: string;
  expires_on: string | null;
  created_at: string;
  attachment_url: string | null;
  attachment_name: string | null;
}

export function fetchStreNotices(): Promise<StreNoticeRow[]> {
  return fetchPage<StreNoticeRow>("/api/v1/stre/admin/notices/?page_size=100");
}

export async function createStreNotice(body: {
  title: string;
  body: string;
  is_pinned?: boolean;
  is_active?: boolean;
  publish_on?: string;
  expires_on?: string;
}): Promise<StreNoticeRow> {
  const form = new FormData();
  form.append("title", body.title);
  form.append("body", body.body);
  if (body.is_pinned !== undefined) form.append("is_pinned", String(body.is_pinned));
  if (body.is_active !== undefined) form.append("is_active", String(body.is_active));
  if (body.publish_on) form.append("publish_on", body.publish_on);
  if (body.expires_on) form.append("expires_on", body.expires_on);
  const res = await apiFetch("/api/v1/stre/admin/notices/", { method: "POST", body: form });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StreNoticeRow;
}

export async function deleteStreNotice(id: string): Promise<void> {
  const res = await apiFetch(`/api/v1/stre/admin/notices/${id}/`, { method: "DELETE" });
  if (!res.ok) {
    const data = await parseBody(res);
    throw new ApiError(res.status, data);
  }
}

// ---------------------------------------------------------------- STRE admin: results

export interface StreResultRow {
  registration: string;
  roll_no: string;
  full_name: string;
  class_level: string;
  school_name: string;
  subject: string;
  marks: number | null;
  is_absent: boolean;
  rank: number | null;
  award: string;
}

export interface StreResultListRow {
  exam: { id: string; title: string; total_marks: number; merit_count: number; results_published: boolean; results_published_at: string | null };
  summary: { candidates: number; entered: number; pending: number; absent: number };
  rows: StreResultRow[];
}

export async function fetchStreResults(exam: string): Promise<StreResultListRow> {
  const res = await apiFetch(`/api/v1/stre/admin/results/?exam=${exam}`);
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as StreResultListRow;
}

export async function saveStreResults(
  exam: string,
  rows: { roll_no: string; marks?: string | number | null; absent?: string | boolean | null }[],
): Promise<{ saved: number; detail: string }> {
  const res = await apiFetch("/api/v1/stre/admin/results/save/", { method: "POST", body: JSON.stringify({ exam, rows }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { saved: number; detail: string };
}

export async function publishStreResults(exam: string, publish: boolean, email = true): Promise<{ detail: string; results_published: boolean; emails?: number }> {
  const res = await apiFetch("/api/v1/stre/admin/results/publish/", { method: "POST", body: JSON.stringify({ exam, publish, email }) });
  const data = await parseBody(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as { detail: string; results_published: boolean; emails?: number };
}
