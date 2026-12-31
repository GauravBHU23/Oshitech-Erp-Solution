package `in`.oshitech.erp.ui.navigation

import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import `in`.oshitech.erp.core.auth.AuthRepository
import `in`.oshitech.erp.core.auth.Portals
import `in`.oshitech.erp.core.auth.SessionState
import `in`.oshitech.erp.core.network.ApiClient
import `in`.oshitech.erp.ui.screens.account.*
import `in`.oshitech.erp.ui.screens.accountant.*
import `in`.oshitech.erp.ui.screens.admin.*
import `in`.oshitech.erp.ui.screens.auth.*
import `in`.oshitech.erp.ui.screens.examcontroller.*
import `in`.oshitech.erp.ui.screens.parent.*
import `in`.oshitech.erp.ui.screens.public_hub.*
import `in`.oshitech.erp.ui.screens.streadmin.*
import `in`.oshitech.erp.ui.screens.student.*
import `in`.oshitech.erp.ui.screens.teacher.*
import kotlinx.coroutines.launch

private fun encodeRoute(value: String): String = Uri.encode(value)

@Composable
fun OshitechNavApp(
    api: ApiClient,
    authRepo: AuthRepository,
    darkTheme: Boolean,
    onToggleTheme: () -> Unit
) {
    val sessionState by authRepo.state.collectAsState()
    val scope = rememberCoroutineScope()

    when (val state = sessionState) {
        SessionState.Loading -> BrandedSplashScreen()

        SessionState.SignedOut -> {
            val nav = rememberNavController()
            NavHost(navController = nav, startDestination = "portals") {
                composable("portals") {
                    MainTabbedHomeScreen(
                        darkTheme = darkTheme,
                        onToggleTheme = onToggleTheme,
                        onSelectLoginPortal = { slug -> nav.navigate("login/$slug") },
                        onOpenRegister = { r -> nav.navigate("register/$r") },
                        onOpenStreRegister = { nav.navigate("public/stre-register") },
                        onOpenStreStatus = { nav.navigate("public/stre-status") },
                        onOpenStreResult = { nav.navigate("public/stre-result") },
                        onOpenStreVerifyCert = { nav.navigate("public/stre-verify-cert") },
                        onOpenStreHub = { nav.navigate("public/stre") },
                        onOpenStreCandidate = { nav.navigate("public/stre-candidate") },
                        onOpenVerifyId = { nav.navigate("public/verify-id") },
                        onOpenSupport = { nav.navigate("public/support") },
                        onOpenPublicHub = { nav.navigate("public/hub") },
                        onOpenBackendStatus = { nav.navigate("backend-status") }
                    )
                }
                composable("backend-status") {
                    BackendStatusScreen(api, darkTheme, { nav.popBackStack() })
                }
                composable("login/{slug}", arguments = listOf(navArgument("slug") { type = NavType.StringType })) { entry ->
                    val slug = entry.arguments?.getString("slug") ?: "student"
                    val portal = Portals.bySlug(slug) ?: Portals.ALL.first()
                    LoginScreen(
                        portal = portal,
                        api = api,
                        authRepo = authRepo,
                        darkTheme = darkTheme,
                        onBack = { nav.popBackStack() },
                        onForgotPassword = { s -> nav.navigate("forgot/$s") },
                        onRegister = { r -> nav.navigate("register/$r") }
                    )
                }
                composable("forgot/{slug}", arguments = listOf(navArgument("slug") { type = NavType.StringType })) { entry ->
                    val slug = entry.arguments?.getString("slug") ?: "student"
                    ForgotPasswordScreen(portalSlug = slug, api = api, darkTheme = darkTheme, onBack = { nav.popBackStack() })
                }
                composable("register/{role}", arguments = listOf(navArgument("role") { type = NavType.StringType })) { entry ->
                    val role = entry.arguments?.getString("role") ?: "student"
                    FullRegistrationFormScreen(
                        role = role,
                        api = api,
                        darkTheme = darkTheme,
                        onGoToLogin = { r ->
                            nav.popBackStack()
                            nav.navigate("login/$r")
                        },
                        onBack = { nav.popBackStack() }
                    )
                }
                composable("public/hub") {
                    PublicHubScreen(
                        api = api,
                        darkTheme = darkTheme,
                        onOpenStreRegister = { nav.navigate("public/stre-register") },
                        onOpenStreHub = { nav.navigate("public/stre") },
                        onOpenStudentRegister = { nav.navigate("register/student") },
                        onBack = { nav.popBackStack() }
                    )
                }
                composable("public/stre") {
                    StrePublicPortalScreen(
                        api = api,
                        darkTheme = darkTheme,
                        onOpenStreRegister = { nav.navigate("public/stre-register") },
                        onOpenCheckStatus = { nav.navigate("public/stre-status") },
                        onBack = { nav.popBackStack() }
                    )
                }
                composable("public/stre-status") {
                    StreStatusScreen(
                        api = api,
                        darkTheme = darkTheme,
                        onOpenStreRegister = { nav.navigate("public/stre-register") },
                        onOpenOnlineExam = { t -> nav.navigate("public/stre-exam/${encodeRoute(t)}") },
                        onOpenPaymentCheckout = { title, url ->
                            nav.navigate("pay-webview/${encodeRoute(title)}/${encodeRoute(url)}")
                        },
                        onBack = { nav.popBackStack() }
                    )
                }
                composable("public/stre-exam/{token}", arguments = listOf(navArgument("token") { type = NavType.StringType })) { entry ->
                    StreOnlineExamScreen(
                        token = Uri.decode(entry.arguments?.getString("token").orEmpty()),
                        api = api,
                        darkTheme = darkTheme,
                        onOpenFeedback = { t -> nav.navigate("public/stre-feedback/${encodeRoute(t)}") },
                        onBack = { nav.popBackStack() }
                    )
                }
                composable("public/stre-register") {
                    StreRegistrationScreen(
                        api = api,
                        darkTheme = darkTheme,
                        onOpenCheckStatus = { nav.navigate("public/stre-status") },
                        onOpenCandidatePortal = { nav.navigate("public/stre-candidate") },
                        onOpenPaymentCheckout = { title, url ->
                            nav.navigate("pay-webview/${encodeRoute(title)}/${encodeRoute(url)}")
                        },
                        onBack = { nav.popBackStack() }
                    )
                }
                composable(
                    "pay-webview/{title}/{url}",
                    arguments = listOf(
                        navArgument("title") { type = NavType.StringType },
                        navArgument("url") { type = NavType.StringType }
                    )
                ) { entry ->
                    InAppWebViewScreen(
                        title = Uri.decode(entry.arguments?.getString("title").orEmpty()),
                        url = Uri.decode(entry.arguments?.getString("url").orEmpty()),
                        darkTheme = darkTheme,
                        onPaymentReturn = { nav.popBackStack() },
                        onBack = { nav.popBackStack() }
                    )
                }
                composable("public/stre-result") {
                    StreResultScreen(api = api, darkTheme = darkTheme, onBack = { nav.popBackStack() })
                }
                composable("public/stre-verify-cert") {
                    StreCertificateVerifyScreen(api = api, darkTheme = darkTheme, onBack = { nav.popBackStack() })
                }
                composable("public/stre-forgot") {
                    StreForgotRegNoScreen(api = api, darkTheme = darkTheme, onBack = { nav.popBackStack() })
                }
                composable("public/stre-feedback/{token}", arguments = listOf(navArgument("token") { type = NavType.StringType })) { entry ->
                    StreExamFeedbackScreen(
                        token = Uri.decode(entry.arguments?.getString("token").orEmpty()),
                        api = api,
                        darkTheme = darkTheme,
                        onBack = { nav.popBackStack() }
                    )
                }
                composable("public/stre-candidate") {
                    StreCandidatePortalScreen(
                        api = api,
                        darkTheme = darkTheme,
                        onForgotRegNo = { nav.navigate("public/stre-forgot") },
                        onOpenOnlineExam = { t -> nav.navigate("public/stre-exam/${encodeRoute(t)}") },
                        onOpenResult = { nav.navigate("public/stre-result") },
                        onOpenFeedback = { t -> nav.navigate("public/stre-feedback/${encodeRoute(t)}") },
                        onBack = { nav.popBackStack() }
                    )
                }
                composable("public/verify-id") { VerifyIdCardScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("public/support") { PublicSupportScreen(api, darkTheme, { nav.popBackStack() }) }
            }
        }

        is SessionState.SignedIn -> {
            val user = state.user
            val nav = rememberNavController()
            val logoutAction: () -> Unit = { scope.launch { authRepo.logout() } }
            val openWebView: (String, String) -> Unit = { title, url ->
                nav.navigate("webview/${encodeRoute(title)}/${encodeRoute(url)}")
            }
            val start = when (user.role) {
                "student" -> "student/home"
                "parent" -> "parent/home"
                "teacher" -> "teacher/home"
                "accountant" -> "accountant/home"
                "exam_controller" -> "exam-controller/home"
                "school_admin", "super_admin" -> "admin/home"
                "stre_admin" -> "stre/home"
                else -> "profile"
            }

            NavHost(navController = nav, startDestination = start) {
                // Common account & diagnostics routes
                composable("profile") {
                    ProfileScreen(api, authRepo, darkTheme, onToggleTheme, { nav.navigate("change-password") }, { nav.navigate("backend-status") }, { nav.popBackStack() })
                }
                composable("change-password") { ChangePasswordScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("backend-status") { BackendStatusScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("notifications") { NotificationsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable(
                    "webview/{title}/{url}",
                    arguments = listOf(
                        navArgument("title") { type = NavType.StringType },
                        navArgument("url") { type = NavType.StringType }
                    )
                ) { entry ->
                    InAppWebViewScreen(
                        title = Uri.decode(entry.arguments?.getString("title").orEmpty()),
                        url = Uri.decode(entry.arguments?.getString("url").orEmpty()),
                        darkTheme = darkTheme,
                        onBack = { nav.popBackStack() }
                    )
                }

                // Student portal
                composable("student/home") { StudentHomeScreen(user, api, darkTheme, onToggleTheme, { nav.navigate(it) }, logoutAction) }
                composable("student/attendance") { StudentAttendanceScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("student/homework") { StudentHomeworkScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("student/timetable") { TimetableScreen(api, darkTheme, false, { nav.popBackStack() }) }
                composable("student/fees") { StudentFeesScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("student/exams") { StudentExamsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("student/admit-cards") { AdmitCardsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("student/results") { StudentResultsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("student/report-card") { StudentReportCardScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("student/id-card") { IdCardsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("student/leave") { LeaveRequestsScreen(api, darkTheme, false, { nav.popBackStack() }) }
                composable("student/notices") { NoticesScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("student/library") { LibraryBrowseScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("student/rate-teachers") { StudentRateTeachersScreen(api, darkTheme, { nav.popBackStack() }) }

                // Parent portal (+ online fee payment checkout)
                composable("parent/home") { ParentDashboardScreen(user, api, darkTheme, onToggleTheme, { nav.navigate(it) }, openWebView, logoutAction) }
                composable("parent/id-cards") { IdCardsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("parent/admit-cards") { AdmitCardsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("parent/communication") { CommunicationHubScreen(api, darkTheme, false, { nav.popBackStack() }) }
                composable("parent/appointments") { ParentAppointmentsScreen(api, darkTheme, { nav.popBackStack() }) }

                // Teacher portal (+ leave review enabled)
                composable("teacher/home") { TeacherHomeScreen(user, api, darkTheme, onToggleTheme, { nav.navigate(it) }, logoutAction) }
                composable("teacher/classes") { TeacherClassesScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("teacher/students") { StudentsRosterScreen(api, darkTheme, "My Students", { nav.popBackStack() }) }
                composable("teacher/attendance") { MarkAttendanceScreen(api, darkTheme, "Mark Attendance", { nav.popBackStack() }) }
                composable("teacher/homework") { TeacherHomeworkScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("teacher/marks") { BulkMarksEntryScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("teacher/timetable") { TimetableScreen(api, darkTheme, true, { nav.popBackStack() }) }
                composable("teacher/leave") { LeaveRequestsScreen(api, darkTheme, true, { nav.popBackStack() }) }
                composable("teacher/notices") { NoticesScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("teacher/id-card") { IdCardsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("teacher/library") { LibraryBrowseScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("teacher/communication") { CommunicationHubScreen(api, darkTheme, true, { nav.popBackStack() }) }

                // Accountant portal (+ shared by Admin)
                composable("accountant/home") { AccountantHomeScreen(user, api, darkTheme, onToggleTheme, { nav.navigate(it) }, logoutAction) }
                composable("fees/structures") { FeeStructuresScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("fees/invoices") { FeeInvoicesScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("fees/payments") { FeePaymentsScreen(api, darkTheme, { nav.popBackStack() }) }

                // Exam Controller portal (+ shared by Admin)
                composable("exam-controller/home") { ExamControllerHomeScreen(user, api, darkTheme, onToggleTheme, { nav.navigate(it) }, logoutAction) }
                composable("exams/manage") { ManageExamsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("exams/schedules") { ExamSchedulesManageScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("exams/admit-cards") { ManageAdmitCardsScreen(api, darkTheme, { nav.popBackStack() }) }

                // School Admin & Super Admin portal (ALL modules + FULL CRUD!)
                composable("admin/home") { AdminHomeScreen(user, api, darkTheme, onToggleTheme, { nav.navigate(it) }, logoutAction) }
                composable("admin/teachers") { AdminTeachersScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/students") { AdminStudentsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/academics") { AdminAcademicsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/attendance") { MarkAttendanceScreen(api, darkTheme, "School Attendance", { nav.popBackStack() }) }
                composable("admin/notices") { AdminNoticesScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/id-cards") { AdminIdCardsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/library") { AdminLibraryScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/communication") { CommunicationHubScreen(api, darkTheme, true, { nav.popBackStack() }) }
                composable("admin/teacher-ratings") { AdminTeacherRatingsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/parent-access") { AdminParentAccessScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/promote") { PromoteStudentsFullScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/student-docs") { AdminStudentDocumentsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/import-students") { AdminImportStudentsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/scheduled-reports") { AdminScheduledReportsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/support-inbox") { AdminSupportInboxScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/audit-logs") { AdminAuditLogsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/security") { AdminSecurityScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/login-activity") { AdminLoginActivityScreen(api, user.role == "super_admin", darkTheme, { nav.popBackStack() }) }
                composable("admin/accounts-staff") { AdminAccountsStaffScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/users") { AdminUsersDirectoryScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/schools-staff") { AdminSchoolsProvisionScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/direct-email") { AdminDirectEmailScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/mentors") { AdminTeamCrudScreen("Public Mentors", "/api/v1/manage/mentors/", api, darkTheme, { nav.popBackStack() }) }
                composable("admin/web-team") { AdminTeamCrudScreen("Web Team", "/api/v1/manage/web-team/", api, darkTheme, { nav.popBackStack() }) }
                composable("admin/website-feedback") { AdminWebsiteFeedbackScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/mfa") { AdminMfaSecurityScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/subscriptions") { AdminSubscriptionsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/transport") { TransportManagementScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/inventory") { InventoryManagementScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("admin/payroll") { PayrollManagementScreen(api, darkTheme, { nav.popBackStack() }) }

                // STRE Admin portal (ALL modules!)
                composable("stre/home") { StreAdminHomeScreen(user, api, darkTheme, onToggleTheme, { nav.navigate(it) }, logoutAction) }
                composable("stre/exams") { StreAdminExamsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("stre/registrations") { StreAdminRegistrationsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("stre/results") { StreAdminResultsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("stre/online-monitor") { StreOnlineMonitorScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("stre/attendance") { StreAdminAttendanceScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("stre/exam-center") { StreExamCenterScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("stre/questions") { StreQuestionsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("stre/payments") { StrePaymentsScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("stre/support") { StreAdminSupportScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("stre/feedback") { StreAdminFeedbackScreen(api, darkTheme, { nav.popBackStack() }) }
                composable("stre/notices") { StreAdminNoticesScreen(api, darkTheme, { nav.popBackStack() }) }
            }
        }
    }
}
