import type { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";

import type { BackendServiceName, ErpApiService } from "../services/erpBaseService.ts";

const READ_ONLY = { readOnlyHint: true, openWorldHint: false } as const;
const WRITE_SAFE = { readOnlyHint: false, destructiveHint: false, openWorldHint: false } as const;

export const EXTENDED_TOOL_SUFFIXES = [
  // Academics
  "list_academic_years",
  "create_academic_year",
  "list_courses",
  "create_course",
  "list_subjects",
  "create_subject",
  "list_teaching_assignments",
  "create_teaching_assignment",
  // Accounts advanced
  "verify_admin_login_otp",
  "resend_admin_login_otp",
  "get_login_activity",
  "list_admin_logins",
  "get_profile",
  "update_profile",
  "get_notification_preferences",
  "update_notification_preferences",
  "change_password",
  "list_registration_requests",
  "review_registration_request",
  // Students advanced
  "list_id_cards",
  "verify_id_card",
  "reissue_id_card",
  "revoke_id_card",
  "issue_missing_id_cards",
  "get_student_records",
  "get_parent_portal",
  "list_parent_links",
  "promote_students",
  "list_promotions",
  "undo_promotion",
  "get_student_import_status",
  // Exams advanced
  "list_exam_schedules",
  "create_exam_schedule",
  "list_admit_cards",
  "generate_admit_cards",
  "verify_admit_card",
  "revoke_admit_card",
  "publish_exam_results",
  "unlock_exam_results",
  "bulk_save_exam_results",
  // Campus ERP modules
  "list_timetable",
  "create_timetable_entry",
  "list_homework",
  "create_homework",
  "list_library_books",
  "create_library_book",
  "list_library_loans",
  "issue_library_loan",
  "return_library_book",
  "list_transport_vehicles",
  "list_transport_routes",
  "list_transport_stops",
  "list_transport_assignments",
  "list_inventory_items",
  "create_inventory_item",
  "list_inventory_transactions",
  "list_salary_structures",
  "list_payroll_runs",
  "process_payroll_run",
  "list_payslips",
  "list_parent_teacher_appointments",
  // Core / Comms / Support / Teachers
  "get_communication_hub",
  "publish_communication",
  "list_notifications",
  "mark_notifications_read",
  "list_support_requests",
  "create_support_request",
  "get_public_overview",
  "get_my_teacher_ratings",
  "get_admin_teacher_ratings",
  // Subscriptions
  "get_subscription_catalog",
  "get_subscription_me",
  "get_subscription_usage",
  // STRE Operations
  "list_stre_exams",
  "list_stre_subjects",
  "list_stre_registrations",
  "list_stre_results",
  "publish_stre_results",
  "list_stre_support_tickets",
  "list_stre_notices",
  "create_stre_notice",
  "get_stre_online_monitor",
  "get_stre_exam_attendance",
  "get_stre_exam_payments",
  "list_stre_exam_slots",
  "list_stre_questions",
  "list_stre_email_logs",
  "list_stre_feedback",
] as const;

const AnyPayloadSchema = z.record(z.string(), z.unknown());

export function registerExtendedBackendTools(
  server: McpServer,
  serviceKey: BackendServiceName,
  service: ErpApiService,
  displayLabel: string,
  run: (fn: () => Promise<unknown>) => Promise<{
    [key: string]: unknown;
    content: Array<{ type: "text"; text: string }>;
    isError?: boolean;
  }>,
): void {
  const name = (suffix: (typeof EXTENDED_TOOL_SUFFIXES)[number]) => `${serviceKey}_${suffix}`;
  const desc = (text: string) => `[${displayLabel}] ${text}`;

  // ---- Academics ----
  server.tool(name("list_academic_years"), desc("Academics: list academic years."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listAcademicYears(page)),
  );
  server.tool(name("create_academic_year"), desc("Academics: create an academic year (admin only)."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.createAcademicYear(payload)),
  );
  server.tool(name("list_courses"), desc("Academics: list courses/classes."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listCourses(page)),
  );
  server.tool(name("create_course"), desc("Academics: create a course/class (admin only)."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.createCourse(payload)),
  );
  server.tool(name("list_subjects"), desc("Academics: list subjects."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listSubjects(page)),
  );
  server.tool(name("create_subject"), desc("Academics: create a subject (admin only)."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.createSubject(payload)),
  );
  server.tool(name("list_teaching_assignments"), desc("Academics: list teacher-to-class/subject assignments."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listTeachingAssignments(page)),
  );
  server.tool(name("create_teaching_assignment"), desc("Academics: assign a teacher to a classroom and subject (admin only)."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.createTeachingAssignment(payload)),
  );

  // ---- Accounts Advanced ----
  server.tool(name("verify_admin_login_otp"), desc("Auth: complete admin email OTP second step during login."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.verifyAdminLoginOtp(payload)),
  );
  server.tool(name("resend_admin_login_otp"), desc("Auth: resend admin login OTP challenge."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.resendAdminLoginOtp(payload)),
  );
  server.tool(name("get_login_activity"), desc("Auth: view recent admin login activity for current user."), {}, READ_ONLY, () =>
    run(() => service.getLoginActivity()),
  );
  server.tool(name("list_admin_logins"), desc("Auth: list admin login history across platform (Super Admin only)."), {}, READ_ONLY, () =>
    run(() => service.listAdminLogins()),
  );
  server.tool(name("get_profile"), desc("Accounts: get current user profile."), {}, READ_ONLY, () =>
    run(() => service.getProfile()),
  );
  server.tool(name("update_profile"), desc("Accounts: update current user profile fields."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.updateProfile(payload)),
  );
  server.tool(name("get_notification_preferences"), desc("Accounts: get notification preferences."), {}, READ_ONLY, () =>
    run(() => service.getNotificationPreferences()),
  );
  server.tool(name("update_notification_preferences"), desc("Accounts: update notification preferences."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.updateNotificationPreferences(payload)),
  );
  server.tool(name("change_password"), desc("Accounts: change current user password."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.changePassword(payload)),
  );
  server.tool(name("list_registration_requests"), desc("Accounts: list pending/reviewed registration requests (admin only)."), { page: z.number().int().positive().optional(), status: z.string().optional() }, READ_ONLY, ({ page, status }) =>
    run(() => service.listRegistrationRequests(page, status)),
  );
  server.tool(name("review_registration_request"), desc("Accounts: approve or reject a registration request (admin only)."), { request_id: z.string().uuid(), action: z.enum(["approve", "reject"]), payload: AnyPayloadSchema.optional() }, WRITE_SAFE, ({ request_id, action, payload }) =>
    run(() => service.reviewRegistrationRequest(request_id, action, payload ?? {})),
  );

  // ---- Students Advanced ----
  server.tool(name("list_id_cards"), desc("Students: list student/teacher ID cards."), { page: z.number().int().positive().optional(), student: z.string().uuid().optional(), class_level: z.string().optional() }, READ_ONLY, (args) =>
    run(() => service.listIdCards(args)),
  );
  server.tool(name("verify_id_card"), desc("Students: verify an ID card QR code."), { code: z.string().min(1) }, READ_ONLY, ({ code }) =>
    run(() => service.verifyIdCard(code)),
  );
  server.tool(name("reissue_id_card"), desc("Students: reissue an ID card (invalidates old QR)."), { card_id: z.string().uuid() }, WRITE_SAFE, ({ card_id }) =>
    run(() => service.reissueIdCard(card_id)),
  );
  server.tool(name("revoke_id_card"), desc("Students: revoke an ID card."), { card_id: z.string().uuid(), reason: z.string().optional() }, WRITE_SAFE, ({ card_id, reason }) =>
    run(() => service.revokeIdCard(card_id, reason)),
  );
  server.tool(name("issue_missing_id_cards"), desc("Students: issue missing ID cards for older records (admin only)."), {}, WRITE_SAFE, () =>
    run(() => service.issueMissingIdCards()),
  );
  server.tool(name("get_student_records"), desc("Students: view student lifecycle records."), { student_id: z.string().uuid() }, READ_ONLY, ({ student_id }) =>
    run(() => service.getStudentRecords(student_id)),
  );
  server.tool(name("get_parent_portal"), desc("Parent Portal: fetch linked children overview for current parent account."), {}, READ_ONLY, () =>
    run(() => service.getParentPortal()),
  );
  server.tool(name("list_parent_links"), desc("Parent Portal: list parent-student links."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listParentLinks(page)),
  );
  server.tool(name("promote_students"), desc("Students: promote/detain/pass-out students in a session transition (admin only)."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.promoteStudents(payload)),
  );
  server.tool(name("list_promotions"), desc("Students: list recent student promotion batches (admin only)."), { school: z.string().uuid().optional() }, READ_ONLY, ({ school }) =>
    run(() => service.listPromotions(school)),
  );
  server.tool(name("undo_promotion"), desc("Students: undo a student promotion batch by UUID (admin only)."), { batch: z.string().uuid() }, WRITE_SAFE, ({ batch }) =>
    run(() => service.undoPromotion(batch)),
  );
  server.tool(name("get_student_import_status"), desc("Students: check bulk import job status by UUID."), { job_id: z.string().uuid() }, READ_ONLY, ({ job_id }) =>
    run(() => service.getStudentImportStatus(job_id)),
  );

  // ---- Exams Advanced ----
  server.tool(name("list_exam_schedules"), desc("Exams: list exam subject schedules."), { exam: z.string().uuid().optional(), page: z.number().int().positive().optional() }, READ_ONLY, (args) =>
    run(() => service.listExamSchedules(args)),
  );
  server.tool(name("create_exam_schedule"), desc("Exams: create an exam subject schedule."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.createExamSchedule(payload)),
  );
  server.tool(name("list_admit_cards"), desc("Exams: list generated exam admit cards."), { exam: z.string().uuid().optional(), student: z.string().uuid().optional(), page: z.number().int().positive().optional() }, READ_ONLY, (args) =>
    run(() => service.listAdmitCards(args)),
  );
  server.tool(name("generate_admit_cards"), desc("Exams: generate admit cards for an exam."), { exam_id: z.string().uuid() }, WRITE_SAFE, ({ exam_id }) =>
    run(() => service.generateAdmitCards(exam_id)),
  );
  server.tool(name("verify_admit_card"), desc("Exams: verify an admit card QR code."), { code: z.string().min(1) }, READ_ONLY, ({ code }) =>
    run(() => service.verifyAdmitCard(code)),
  );
  server.tool(name("revoke_admit_card"), desc("Exams: revoke an admit card."), { card_id: z.string().uuid() }, WRITE_SAFE, ({ card_id }) =>
    run(() => service.revokeAdmitCard(card_id)),
  );
  server.tool(name("publish_exam_results"), desc("Exams: publish and lock results for an exam."), { exam_id: z.string().uuid() }, WRITE_SAFE, ({ exam_id }) =>
    run(() => service.publishExamResults(exam_id)),
  );
  server.tool(name("unlock_exam_results"), desc("Exams: unlock published results for an exam (admin only)."), { exam_id: z.string().uuid() }, WRITE_SAFE, ({ exam_id }) =>
    run(() => service.unlockExamResults(exam_id)),
  );
  server.tool(name("bulk_save_exam_results"), desc("Exams: bulk enter marks for a class and subject."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.bulkSaveExamResults(payload)),
  );

  // ---- Campus ERP Modules ----
  server.tool(name("list_timetable"), desc("Campus: list class/teacher timetable entries."), { classroom: z.string().uuid().optional(), teacher: z.string().uuid().optional(), page: z.number().int().positive().optional() }, READ_ONLY, (args) =>
    run(() => service.listTimetable(args)),
  );
  server.tool(name("create_timetable_entry"), desc("Campus: create a timetable period entry."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.createTimetableEntry(payload)),
  );
  server.tool(name("list_homework"), desc("Campus: list homework assignments."), { classroom: z.string().uuid().optional(), page: z.number().int().positive().optional() }, READ_ONLY, (args) =>
    run(() => service.listHomework(args)),
  );
  server.tool(name("create_homework"), desc("Campus: post homework for a classroom."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.createHomework(payload)),
  );
  server.tool(name("list_library_books"), desc("Library: list library catalog books."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listLibraryBooks(page)),
  );
  server.tool(name("create_library_book"), desc("Library: add a new book to the library catalog."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.createLibraryBook(payload)),
  );
  server.tool(name("list_library_loans"), desc("Library: list issued/returned book loans."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listLibraryLoans(page)),
  );
  server.tool(name("issue_library_loan"), desc("Library: issue a book loan to a student."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.issueLibraryLoan(payload)),
  );
  server.tool(name("return_library_book"), desc("Library: mark a loaned book as returned."), { loan_id: z.string().uuid() }, WRITE_SAFE, ({ loan_id }) =>
    run(() => service.returnLibraryBook(loan_id)),
  );
  server.tool(name("list_transport_vehicles"), desc("Transport: list transport vehicles."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listTransportVehicles(page)),
  );
  server.tool(name("list_transport_routes"), desc("Transport: list transport routes."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listTransportRoutes(page)),
  );
  server.tool(name("list_transport_stops"), desc("Transport: list transport stops."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listTransportStops(page)),
  );
  server.tool(name("list_transport_assignments"), desc("Transport: list student transport assignments."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listTransportAssignments(page)),
  );
  server.tool(name("list_inventory_items"), desc("Inventory: list inventory items."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listInventoryItems(page)),
  );
  server.tool(name("create_inventory_item"), desc("Inventory: create an inventory item."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.createInventoryItem(payload)),
  );
  server.tool(name("list_inventory_transactions"), desc("Inventory: list inventory stock transactions."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listInventoryTransactions(page)),
  );
  server.tool(name("list_salary_structures"), desc("Payroll: list staff salary structures."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listSalaryStructures(page)),
  );
  server.tool(name("list_payroll_runs"), desc("Payroll: list payroll runs."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listPayrollRuns(page)),
  );
  server.tool(name("process_payroll_run"), desc("Payroll: process a payroll run."), { run_id: z.string().uuid() }, WRITE_SAFE, ({ run_id }) =>
    run(() => service.processPayrollRun(run_id)),
  );
  server.tool(name("list_payslips"), desc("Payroll: list generated payslips."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listPayslips(page)),
  );
  server.tool(name("list_parent_teacher_appointments"), desc("Campus: list parent-teacher appointments."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listParentTeacherAppointments(page)),
  );

  // ---- Core / Comms / Support / Teachers ----
  server.tool(name("get_communication_hub"), desc("Communication: list announcements/messages for current school account."), {}, READ_ONLY, () =>
    run(() => service.getCommunicationHub()),
  );
  server.tool(name("publish_communication"), desc("Communication: publish an announcement to school audiences."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.publishCommunication(payload)),
  );
  server.tool(name("list_notifications"), desc("Notifications: list student/parent notifications."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listNotifications(page)),
  );
  server.tool(name("mark_notifications_read"), desc("Notifications: mark notifications as read."), { payload: AnyPayloadSchema.optional() }, WRITE_SAFE, ({ payload }) =>
    run(() => service.markNotificationsRead(payload ?? {})),
  );
  server.tool(name("list_support_requests"), desc("Support: list support requests/enquiries."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listSupportRequests(page)),
  );
  server.tool(name("create_support_request"), desc("Support: submit a new support request."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.createSupportRequest(payload)),
  );
  server.tool(name("get_public_overview"), desc("Public: fetch public site overview metrics."), {}, READ_ONLY, () =>
    run(() => service.getPublicOverview()),
  );
  server.tool(name("get_my_teacher_ratings"), desc("Teachers: view ratings received by current teacher."), {}, READ_ONLY, () =>
    run(() => service.getMyTeacherRatings()),
  );
  server.tool(name("get_admin_teacher_ratings"), desc("Teachers: view teacher ratings summary (admin only)."), {}, READ_ONLY, () =>
    run(() => service.getAdminTeacherRatings()),
  );

  // ---- Subscriptions ----
  server.tool(name("get_subscription_catalog"), desc("Subscriptions: list available subscription plans."), {}, READ_ONLY, () =>
    run(() => service.getSubscriptionCatalog()),
  );
  server.tool(name("get_subscription_me"), desc("Subscriptions: get current school's subscription status."), {}, READ_ONLY, () =>
    run(() => service.getSubscriptionMe()),
  );
  server.tool(name("get_subscription_usage"), desc("Subscriptions: get current school's plan usage metrics."), {}, READ_ONLY, () =>
    run(() => service.getSubscriptionUsage()),
  );

  // ---- STRE Operations ----
  server.tool(name("list_stre_exams"), desc("STRE: list STRE exams (STRE Admin only)."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listStreExams(page)),
  );
  server.tool(name("list_stre_subjects"), desc("STRE: list STRE subjects (STRE Admin only)."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listStreSubjects(page)),
  );
  server.tool(name("list_stre_registrations"), desc("STRE: list/search STRE candidate registrations (STRE Admin only)."), { page: z.number().int().positive().optional(), search: z.string().optional(), status: z.string().optional() }, READ_ONLY, (args) =>
    run(() => service.listStreRegistrations(args)),
  );
  server.tool(name("list_stre_results"), desc("STRE: list STRE exam results (STRE Admin only)."), { page: z.number().int().positive().optional(), exam: z.string().uuid().optional() }, READ_ONLY, (args) =>
    run(() => service.listStreResults(args)),
  );
  server.tool(name("publish_stre_results"), desc("STRE: publish/toggle STRE results visibility (STRE Admin only)."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.publishStreResults(payload)),
  );
  server.tool(name("list_stre_support_tickets"), desc("STRE: list STRE support tickets (STRE Admin only)."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listStreSupportTickets(page)),
  );
  server.tool(name("list_stre_notices"), desc("STRE: list STRE notices (STRE Admin only)."), { page: z.number().int().positive().optional() }, READ_ONLY, ({ page }) =>
    run(() => service.listStreNotices(page)),
  );
  server.tool(name("create_stre_notice"), desc("STRE: create a STRE notice (STRE Admin only)."), { payload: AnyPayloadSchema }, WRITE_SAFE, ({ payload }) =>
    run(() => service.createStreNotice(payload)),
  );
  server.tool(name("get_stre_online_monitor"), desc("STRE: view live online exam monitor (STRE Admin only)."), { page: z.number().int().positive().optional(), exam: z.string().uuid().optional() }, READ_ONLY, (args) =>
    run(() => service.getStreOnlineMonitor(args)),
  );
  server.tool(
    name("get_stre_exam_attendance"),
    desc("STRE: full online + offline candidate sheet with mode, payment, attendance, and counts (STRE Admin only)."),
    {
      exam: z.string().uuid().optional(),
      mode: z.enum(["online", "offline"]).optional(),
    },
    READ_ONLY,
    (args) => run(() => service.getStreExamAttendance(args)),
  );
  server.tool(
    name("get_stre_exam_payments"),
    desc("STRE: fee payments ledger with totals, method breakdown, and who recorded each payment (STRE Admin only)."),
    {
      exam: z.string().uuid().optional(),
      method: z.string().optional(),
      mode: z.enum(["online", "offline"]).optional(),
      q: z.string().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.getStreExamPayments(args)),
  );
  server.tool(
    name("list_stre_exam_slots"),
    desc("STRE: list exam shifts/slots and seating schedules (STRE Admin only)."),
    {
      page: z.number().int().positive().optional(),
      exam: z.string().uuid().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.listStreExamSlots(args)),
  );
  server.tool(
    name("list_stre_questions"),
    desc("STRE: list MCQ question bank items (STRE Admin only)."),
    {
      page: z.number().int().positive().optional(),
      exam: z.string().uuid().optional(),
      subject: z.string().optional(),
      section: z.string().optional(),
      is_active: z.boolean().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.listStreQuestions(args)),
  );
  server.tool(
    name("list_stre_email_logs"),
    desc("STRE: list individual email delivery logs and failures (STRE Admin only)."),
    {
      page: z.number().int().positive().optional(),
      status: z.string().optional(),
      kind: z.string().optional(),
      batch: z.string().optional(),
      search: z.string().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.listStreEmailLogs(args)),
  );
  server.tool(
    name("list_stre_feedback"),
    desc("STRE: list candidate exam feedback submissions and ratings (STRE Admin only)."),
    {
      page: z.number().int().positive().optional(),
      rating: z.number().int().min(1).max(5).optional(),
      search: z.string().optional(),
    },
    READ_ONLY,
    (args) => run(() => service.listStreFeedback(args)),
  );
}
