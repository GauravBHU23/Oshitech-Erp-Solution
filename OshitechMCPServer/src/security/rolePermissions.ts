/**
 * Essential Read-Only Workspace UI policy.
 * Shows every essential view/monitoring action each role has backend permission to read —
 * zero write/delete clutter, zero duplicate profile items, zero internal plumbing.
 * (Full 292 MCP tools remain available on /mcp for authenticated AI clients.)
 */

const ESSENTIAL_READ_BY_ROLE: Record<string, string[]> = {
  stre_admin: [
    "get_stre_dashboard_analytics",
    "get_stre_exam_attendance",
    "list_stre_registrations",
    "get_stre_exam_payments",
    "get_stre_online_monitor",
    "list_stre_exams",
    "list_stre_exam_slots",
    "list_stre_subjects",
    "list_stre_questions",
    "list_stre_results",
    "list_stre_support_tickets",
    "list_stre_notices",
    "list_stre_feedback",
    "get_stre_email_logs_summary",
    "list_stre_email_logs",
    "get_current_user",
  ],
  school_admin: [
    "get_admin_analytics_overview",
    "search_students",
    "list_registration_requests",
    "list_teachers",
    "list_classrooms",
    "get_fee_invoice_summary",
    "list_fee_invoices",
    "list_fee_payments",
    "list_attendance",
    "list_exams",
    "list_exam_results",
    "list_notices",
    "list_leave_requests",
    "list_support_requests",
    "list_users",
    "get_current_user",
  ],
  super_admin: [
    "get_admin_analytics_overview",
    "list_schools",
    "search_students",
    "list_teachers",
    "get_fee_invoice_summary",
    "list_users",
    "list_support_requests",
    "list_security_alerts",
    "list_audit_logs",
    "get_stre_dashboard_analytics",
    "get_stre_exam_attendance",
    "list_stre_registrations",
    "get_stre_exam_payments",
    "get_stre_online_monitor",
    "list_stre_exams",
    "list_stre_results",
    "list_stre_support_tickets",
    "list_stre_notices",
    "get_stre_email_logs_summary",
    "get_current_user",
  ],
  accountant: [
    "get_fee_invoice_summary",
    "get_fee_collection_analytics",
    "list_fee_invoices",
    "list_fee_payments",
    "list_fee_structures",
    "get_current_user",
  ],
  teacher: [
    "search_students",
    "list_attendance",
    "list_classrooms",
    "list_timetable",
    "list_homework",
    "list_exams",
    "list_exam_results",
    "list_leave_requests",
    "list_notices",
    "get_current_user",
  ],
  exam_controller: [
    "list_exams",
    "list_exam_schedules",
    "list_admit_cards",
    "list_exam_results",
    "search_students",
    "list_classrooms",
    "list_notices",
    "get_current_user",
  ],
  student: [
    "get_current_user",
    "list_attendance",
    "list_timetable",
    "list_homework",
    "list_fee_invoices",
    "list_exams",
    "list_admit_cards",
    "list_exam_results",
    "list_notices",
    "list_leave_requests",
  ],
  parent: [
    "get_parent_portal",
    "list_fee_invoices",
    "list_fee_payments",
    "list_exam_results",
    "list_admit_cards",
    "list_parent_teacher_appointments",
    "get_current_user",
  ],
};

// Friendly product titles (no "Get", "List", "STRE" raw API naming)
export const FRIENDLY_ACTION_TITLES: Record<string, string> = {
  get_stre_dashboard_analytics: "Exam Overview",
  get_stre_exam_attendance: "Online & Offline Candidates",
  list_stre_registrations: "Candidate Registrations",
  get_stre_exam_payments: "Fee Payments Ledger",
  list_stre_exams: "Exams & Fees",
  list_stre_exam_slots: "Exam Slots",
  list_stre_subjects: "Exam Subjects",
  list_stre_questions: "Question Bank",
  list_stre_results: "Exam Results",
  get_stre_online_monitor: "Live Exam Monitor",
  get_stre_support_counts: "Support Counts",
  list_stre_support_tickets: "Support & Objections",
  list_stre_notices: "Exam Notices",
  list_stre_feedback: "Candidate Feedback",
  get_stre_email_logs_summary: "Email Summary",
  list_stre_email_logs: "Email Logs",
  get_admin_analytics_overview: "Organization Overview",
  get_public_overview: "Public Overview",
  list_schools: "Schools",
  search_students: "Students",
  list_registration_requests: "Pending Requests",
  list_id_cards: "ID Cards",
  list_parent_links: "Parent Links",
  list_promotions: "Student Promotions",
  list_teachers: "Teachers",
  get_admin_teacher_ratings: "Teacher Ratings",
  list_classrooms: "Classrooms",
  list_academic_years: "Academic Years",
  list_courses: "Courses",
  list_subjects: "Subjects",
  list_teaching_assignments: "Teaching Assignments",
  get_fee_invoice_summary: "Fee Summary",
  get_fee_collection_analytics: "Fee Collection",
  list_fee_invoices: "Fee Invoices",
  list_fee_payments: "Fee Payments",
  list_fee_structures: "Fee Structures",
  list_attendance: "Attendance",
  get_attendance_summary: "Attendance Summary",
  list_timetable: "Timetable",
  list_homework: "Homework",
  list_library_books: "Library Books",
  list_library_loans: "Library Loans",
  list_transport_vehicles: "Transport Vehicles",
  list_transport_routes: "Transport Routes",
  list_transport_stops: "Transport Stops",
  list_transport_assignments: "Transport Assignments",
  list_inventory_items: "Inventory Items",
  list_inventory_transactions: "Inventory Transactions",
  list_exams: "Exams",
  list_exam_schedules: "Exam Schedules",
  list_admit_cards: "Admit Cards",
  list_exam_results: "Exam Results",
  list_notices: "Notices",
  list_leave_requests: "Leave Requests",
  get_communication_hub: "Communications",
  list_notifications: "Notifications",
  list_support_requests: "Support Inbox",
  list_users: "Users & Roles",
  list_salary_structures: "Salary Structures",
  list_payroll_runs: "Payroll Runs",
  list_payslips: "Payslips",
  list_parent_teacher_appointments: "Appointments",
  get_parent_portal: "My Children",
  get_my_teacher_ratings: "My Ratings",
  get_subscription_catalog: "Subscription Plans",
  get_subscription_me: "My Subscription",
  get_subscription_usage: "Plan Usage",
  list_scheduled_reports: "Scheduled Reports",
  list_security_events: "Security Events",
  list_security_alerts: "Security Alerts",
  list_audit_logs: "Audit Logs",
  list_admin_logins: "Admin Logins",
  get_login_activity: "Login Activity",
  get_current_user: "My Account",
};

export function getEssentialActionsForRole(role: string): string[] {
  const normalizedRole = role.trim().toLowerCase();
  return ESSENTIAL_READ_BY_ROLE[normalizedRole] ?? ["get_public_overview", "get_current_user"];
}

export function isActionAllowedForRole(role: string, actionId: string): boolean {
  const normalizedRole = role.trim().toLowerCase();
  const allowed = ESSENTIAL_READ_BY_ROLE[normalizedRole] ?? ["get_public_overview", "get_current_user"];
  if (allowed.includes(actionId)) return true;
  // Allow public overview as safe fallback when permitted
  if (actionId === "get_public_overview") return true;
  return false;
}

export function getSuggestedPromptsForRole(role: string): string[] {
  switch (role.trim().toLowerCase()) {
    case "stre_admin":
      return [
        "Exam overview",
        "Online and offline candidates",
        "Candidate registrations",
        "Fee payments ledger",
        "Live exam monitor",
        "Exam slots",
        "Question bank",
        "Candidate feedback",
        "Support tickets",
        "Exam notices",
        "Email logs",
        "My account",
      ];
    case "accountant":
      return ["Fee summary", "Overdue fees", "Fee collection", "Fee payments", "Fee structures", "My account"];
    case "teacher":
      return ["Students", "Attendance", "Timetable", "Homework", "Exam results", "Notices", "My account"];
    case "student":
      return ["My account", "Attendance", "Fee invoices", "Timetable", "Homework", "Exam results", "Notices"];
    case "parent":
      return ["My children", "Fee invoices", "Fee payments", "Exam results", "Appointments", "My account"];
    case "exam_controller":
      return ["Exams", "Exam schedules", "Admit cards", "Exam results", "Students", "Notices"];
    default:
      return ["Overview", "Students", "Fee summary", "Overdue fees", "Pending requests", "Notices", "My account"];
  }
}

export function getDefaultOverviewActionForRole(role: string): { tool: string; service: "core" | "analytics"; title: string } {
  const r = role.trim().toLowerCase();
  if (r === "stre_admin") return { tool: "get_stre_dashboard_analytics", service: "analytics", title: "Exam Overview" };
  if (r === "school_admin" || r === "super_admin") return { tool: "get_admin_analytics_overview", service: "analytics", title: "Organization Overview" };
  if (r === "accountant") return { tool: "get_fee_invoice_summary", service: "core", title: "Fee Summary" };
  return { tool: "get_public_overview", service: "core", title: "Public Overview" };
}
