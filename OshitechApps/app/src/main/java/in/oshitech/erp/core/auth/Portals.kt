package `in`.oshitech.erp.core.auth

/** Exact mirror of mobile/src/auth/portals.ts & backend Role definitions. */
data class PortalInfo(
    val slug: String,
    val title: String,
    val shortTitle: String,
    val subtitle: String,
    val role: String,
    val emailPlaceholder: String,
    val requiresAuthenticatorCode: Boolean
)

object Portals {
    val ALL = listOf(
        PortalInfo("student", "Student Login", "Student", "Attendance, homework, fees & results", "student", "student@student.com", false),
        PortalInfo("parent", "Parent Login", "Parent", "Track children's progress & fees", "parent", "parent@example.com", false),
        PortalInfo("teacher", "Teacher Login", "Teacher", "Attendance, marks & homework", "teacher", "teacher@teacher.com", false),
        PortalInfo("accountant", "Accountant Login", "Accountant", "Fee structures, invoices & receipts", "accountant", "accountant@school.com", false),
        PortalInfo("exam-controller", "Exam Controller Login", "Exam Controller", "Exams, admit cards & results", "exam_controller", "exams@school.com", false),
        PortalInfo("school-admin", "School Admin Login", "School Admin", "Complete school management", "school_admin", "admin@school.com", true),
        PortalInfo("super-admin", "Super Admin Login", "Super Admin", "All schools, plans & security", "super_admin", "admin@admin.com", true),
        PortalInfo("stre-admin", "STRE Exam Admin", "STRE Admin", "Talent exam registrations & results", "stre_admin", "exam@stre.com", false),
    )

    fun bySlug(slug: String): PortalInfo? = ALL.find { it.slug == slug }
    fun byRole(role: String): PortalInfo? = ALL.find { it.role == role }
}
