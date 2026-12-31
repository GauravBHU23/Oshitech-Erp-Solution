package `in`.oshitech.erp.ui.screens.admin

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import `in`.oshitech.erp.core.auth.AuthUser
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

@Composable
fun AdminHomeScreen(
    user: AuthUser,
    api: ApiClient,
    darkTheme: Boolean,
    onToggleTheme: () -> Unit,
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit
) {
    val isSuper = user.role == "super_admin"
    val state = rememberAsyncData { runCatching { api.getObject("/api/v1/admin-overview/") }.getOrNull() }
    val ov = state.data
    val students = ov?.obj("students")
    val teachers = ov?.obj("teachers")
    val pending = ov?.obj("pending_registrations")
    val academics = ov?.obj("academics")
    val analytics = ov?.obj("analytics")
    val att = analytics?.obj("attendance_last_30_days")
    val fees = analytics?.obj("fees")

    val baseLinks = listOf(
        Triple("admin/teachers", "Teachers", Icons.Filled.CastForEducation),
        Triple("admin/students", "Students", Icons.Filled.School),
        Triple("admin/academics", "Academics Setup", Icons.Filled.AccountTree),
        Triple("admin/attendance", "Attendance", Icons.Filled.FactCheck),
        Triple("fees/structures", "Fees & Invoices", Icons.Filled.Payments),
        Triple("exams/manage", "Exams & Results", Icons.Filled.Assignment),
        Triple("admin/notices", "Notices", Icons.Filled.Campaign),
        Triple("admin/id-cards", "ID Cards", Icons.Filled.QrCode2),
        Triple("admin/library", "Library", Icons.Filled.LocalLibrary),
        Triple("admin/communication", "Communication", Icons.Filled.Forum),
        Triple("admin/teacher-ratings", "Teacher Ratings", Icons.Filled.StarRate),
        Triple("admin/promote", "Promote Students", Icons.Filled.TrendingUp),
        Triple("admin/student-docs", "Student Documents", Icons.Filled.FolderShared),
        Triple("admin/import-students", "Import Students", Icons.Filled.UploadFile),
        Triple("admin/scheduled-reports", "Scheduled Reports", Icons.Filled.ScheduleSend),
        Triple("admin/support-inbox", "Support Inbox", Icons.Filled.SupportAgent),
        Triple("admin/audit-logs", "Audit Logs", Icons.Filled.History),
        Triple("admin/transport", "Transport", Icons.Filled.DirectionsBus),
        Triple("admin/inventory", "Inventory", Icons.Filled.Inventory2),
        Triple("admin/payroll", "Payroll", Icons.Filled.AccountBalanceWallet),
    )
    val roleLinks = if (isSuper) {
        listOf(
            Triple("admin/security", "Security & Alerts", Icons.Filled.Security),
            Triple("admin/mfa", "2FA / MFA Setup", Icons.Filled.PhonelinkLock),
            Triple("admin/users", "Users Directory", Icons.Filled.ManageAccounts),
            Triple("admin/schools-staff", "Schools & Staff", Icons.Filled.DomainAdd),
            Triple("admin/direct-email", "Send Admin Email", Icons.Filled.Email),
            Triple("admin/mentors", "Public Mentors", Icons.Filled.Psychology),
            Triple("admin/web-team", "Web Team", Icons.Filled.Groups),
            Triple("admin/website-feedback", "Website Feedback", Icons.Filled.Reviews),
            Triple("admin/subscriptions", "Subscription Plans", Icons.Filled.WorkspacePremium),
            Triple("admin/login-activity", "Admin Sign-Ins", Icons.Filled.Devices),
        )
    } else {
        listOf(
            Triple("admin/parent-access", "Parent Access", Icons.Filled.FamilyRestroom),
            Triple("admin/users", "Users Directory", Icons.Filled.ManageAccounts),
            Triple("admin/direct-email", "Send Email", Icons.Filled.Email),
            Triple("admin/mfa", "2FA / MFA Setup", Icons.Filled.PhonelinkLock),
            Triple("admin/login-activity", "My Sign-In History", Icons.Filled.Devices),
        )
    }

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        GradientHeroHeader(
            title = "Hi, ${user.firstName.ifBlank { "Admin" }}",
            subtitle = if (isSuper) "Super Admin Dashboard" else "School Admin Dashboard",
            badgeIcon = if (isSuper) Icons.Filled.VerifiedUser else Icons.Filled.Business,
            darkTheme = darkTheme,
            actions = {
                ThemeToggleButton(darkTheme, onToggleTheme)
                HeaderIconButton(Icons.Filled.Person, "Profile", { onNavigate("profile") })
                HeaderIconButton(Icons.Filled.Logout, "Logout", onLogout)
            }
        )
        LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            item {
                TwoColumnGrid(
                    items = listOf(
                        Triple(Icons.Filled.People, "Students", students?.int("total")?.toString() ?: "—") to StatusTone.INFO,
                        Triple(Icons.Filled.CastForEducation, "Teachers", teachers?.int("total")?.toString() ?: "—") to StatusTone.INFO,
                        Triple(Icons.Filled.Class, "Classrooms", academics?.int("classrooms")?.toString() ?: "—") to StatusTone.INFO,
                        Triple(Icons.Filled.HourglassTop, "Pending Regs", pending?.int("total")?.toString() ?: "—") to StatusTone.WARNING,
                        Triple(Icons.Filled.CheckCircle, "Attendance (30d)", att?.let { "${it.dbl("rate").toInt()}%" } ?: "—") to StatusTone.SUCCESS,
                        Triple(Icons.Filled.Paid, "Fees Collected", fees?.let { FormatUtils.formatInr(it.str("collected")) } ?: "—") to StatusTone.SUCCESS,
                    )
                ) { (info, tone), mod ->
                    StatTile(info.first, info.second, info.third, accent = tone, modifier = mod)
                }
            }
            item {
                SectionLabel("Quick Access")
                val palette = listOf(
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalBlue,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalEmerald,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalViolet,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalAmber,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalRose,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalTeal,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalIndigo,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalCyan
                )
                TwoColumnGrid(items = (baseLinks + roleLinks).mapIndexed { idx, item -> idx to item }) { (idx, entry), mod ->
                    val (route, label, icon) = entry
                    QuickActionTile(icon, label, tintColor = palette[idx % palette.size], modifier = mod, onClick = { onNavigate(route) })
                }
            }
            item { Spacer(Modifier.navigationBarsPadding().height(16.dp)) }
        }
    }
}

@Composable
fun AdminTeachersScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/teachers/?page_size=200") }
    var showAdd by remember { mutableStateOf(false) }
    var search by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    val list = state.data.orEmpty().filter {
        val q = search.trim().lowercase()
        val u = it.obj("user")
        q.isEmpty() || "${u?.str("first_name")} ${u?.str("last_name")}".lowercase().contains(q) || it.str("employee_id").lowercase().contains(q)
    }

    DataScreenScaffold(
        "Teachers", "${list.size} teachers", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload,
        floatingActionButton = {
            FloatingActionButton(onClick = { showAdd = true }) { Icon(Icons.Filled.Add, contentDescription = "Add Teacher") }
        }
    ) {
        LabeledTextField("Search teacher", search, { search = it })
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }
        list.forEach { t ->
            val u = t.obj("user")
            val active = t.bool("is_active", true)
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("${u?.str("first_name")} ${u?.str("last_name")}".trim(), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(if (active) "Active" else "Inactive", if (active) StatusTone.SUCCESS else StatusTone.DANGER)
                }
                InfoRow("Employee ID", t.str("employee_id"))
                InfoRow("Email", u?.str("email").orEmpty())
                InfoRow("Phone", t.str("phone"))
                TextButton(onClick = {
                    scope.launch {
                        runCatching { api.patchObject("/api/v1/teachers/${t.str("id")}/", buildJsonObject { put("is_active", !active) }) }
                            .onSuccess { state.reload() }
                            .onFailure { err = it.message }
                    }
                }) { Text(if (active) "Deactivate" else "Activate") }
            }
        }
    }

    if (showAdd) {
        var first by remember { mutableStateOf("") }
        var last by remember { mutableStateOf("") }
        var email by remember { mutableStateOf("") }
        var empId by remember { mutableStateOf("") }
        var pass by remember { mutableStateOf("") }
        AlertDialog(
            onDismissRequest = { showAdd = false },
            title = { Text("Add Teacher") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    LabeledTextField("First Name *", first, { first = it })
                    LabeledTextField("Last Name", last, { last = it })
                    LabeledTextField("Email *", email, { email = it })
                    LabeledTextField("Employee ID *", empId, { empId = it })
                    PasswordTextField("Temp Password *", pass, { pass = it }, placeholder = "Create temporary password")
                }
            },
            confirmButton = {
                Button(onClick = {
                    scope.launch {
                        runCatching {
                            api.postObject("/api/v1/teachers/", buildJsonObject {
                                put("first_name", first.trim()); put("last_name", last.trim())
                                put("email", email.trim()); put("employee_id", empId.trim()); put("password", pass)
                            })
                        }.onSuccess { msg = "Teacher added."; showAdd = false; state.reload() }
                            .onFailure { err = it.message }
                    }
                }) { Text("Save") }
            },
            dismissButton = { TextButton(onClick = { showAdd = false }) { Text("Cancel") } }
        )
    }
}

@Composable
fun AdminStudentsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/students/?page_size=200") }
    var showAdd by remember { mutableStateOf(false) }
    var search by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    val list = state.data.orEmpty().filter {
        val q = search.trim().lowercase()
        val u = it.obj("user")
        q.isEmpty() || "${u?.str("first_name")} ${u?.str("last_name")}".lowercase().contains(q) || it.str("admission_no").lowercase().contains(q)
    }

    DataScreenScaffold(
        "Students", "${list.size} students", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload,
        floatingActionButton = {
            FloatingActionButton(onClick = { showAdd = true }) { Icon(Icons.Filled.PersonAdd, contentDescription = "Add Student") }
        }
    ) {
        LabeledTextField("Search student", search, { search = it })
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }
        list.forEach { s ->
            val u = s.obj("user")
            val active = s.bool("is_active", true)
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("${u?.str("first_name")} ${u?.str("last_name")}".trim(), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(if (active) "Active" else "Inactive", if (active) StatusTone.SUCCESS else StatusTone.DANGER)
                }
                InfoRow("Adm / Roll", "${s.str("admission_no")} / ${s.str("roll_no", "—")}")
                InfoRow("Class", s.str("classroom_name").ifBlank { "Class ${s.str("class_level")}" })
            }
        }
    }

    if (showAdd) {
        var first by remember { mutableStateOf("") }
        var email by remember { mutableStateOf("") }
        var admNo by remember { mutableStateOf("") }
        var father by remember { mutableStateOf("") }
        var mother by remember { mutableStateOf("") }
        var pass by remember { mutableStateOf("") }
        var cls by remember { mutableStateOf("10") }
        AlertDialog(
            onDismissRequest = { showAdd = false },
            title = { Text("Add Student") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    LabeledTextField("First Name *", first, { first = it })
                    LabeledTextField("Email *", email, { email = it })
                    LabeledTextField("Admission No *", admNo, { admNo = it })
                    LabeledTextField("Class Level", cls, { cls = it })
                    LabeledTextField("Father Name *", father, { father = it })
                    LabeledTextField("Mother Name *", mother, { mother = it })
                    PasswordTextField("Temp Password *", pass, { pass = it }, placeholder = "Create temporary password")
                }
            },
            confirmButton = {
                Button(onClick = {
                    scope.launch {
                        runCatching {
                            api.postObject("/api/v1/students/", buildJsonObject {
                                put("first_name", first.trim()); put("email", email.trim())
                                put("admission_no", admNo.trim()); put("class_level", cls.trim())
                                put("father_name", father.trim()); put("mother_name", mother.trim())
                                put("password", pass)
                            })
                        }.onSuccess { msg = "Student admitted."; showAdd = false; state.reload() }
                            .onFailure { err = it.message }
                    }
                }) { Text("Admit") }
            },
            dismissButton = { TextButton(onClick = { showAdd = false }) { Text("Cancel") } }
        )
    }
}

@Composable
fun AdminAcademicsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val years = async { api.getAllPages("/api/v1/academics/academic-years/?page_size=200") }
            val courses = async { api.getAllPages("/api/v1/academics/courses/?page_size=200") }
            val subjects = async { api.getAllPages("/api/v1/academics/subjects/?page_size=200") }
            val rooms = async { api.getAllPages("/api/v1/academics/classrooms/?page_size=200") }
            listOf(years.await(), courses.await(), subjects.await(), rooms.await())
        }
    }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }
    var tab by remember { mutableStateOf("courses") }

    DataScreenScaffold("Academics Setup", "Years, classes, subjects & classrooms", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val years = state.data?.getOrNull(0).orEmpty()
        val courses = state.data?.getOrNull(1).orEmpty()
        val subjects = state.data?.getOrNull(2).orEmpty()
        val rooms = state.data?.getOrNull(3).orEmpty()

        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }

        OutlinedButton(
            modifier = Modifier.fillMaxWidth(),
            onClick = {
                scope.launch {
                    runCatching { api.postObject("/api/v1/academics/courses/seed-classes/", buildJsonObject {}) }
                        .onSuccess { msg = it.str("detail").ifBlank { "Created Classes 1–12!" }; state.reload() }
                        .onFailure { err = it.message }
                }
            }
        ) { Text("One-Click Setup: Create Class 1–12") }

        FilterChipRow(
            listOf("courses" to "Courses (${courses.size})", "years" to "Years (${years.size})", "subjects" to "Subjects (${subjects.size})", "rooms" to "Rooms (${rooms.size})"),
            tab, { tab = it }
        )

        when (tab) {
            "years" -> years.forEach { y ->
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(y.str("name"), style = MaterialTheme.typography.titleSmall)
                        if (y.bool("is_current")) StatusPill("Current", StatusTone.SUCCESS)
                    }
                    Text("${FormatUtils.shortDate(y.str("start_date"))} – ${FormatUtils.shortDate(y.str("end_date"))}", style = MaterialTheme.typography.bodySmall)
                }
            }
            "courses" -> courses.forEach { c ->
                OshitechCard { Text("${c.str("name")} (${c.str("code")})", style = MaterialTheme.typography.titleSmall) }
            }
            "subjects" -> subjects.forEach { s ->
                OshitechCard { Text("${s.str("name")} (${s.str("code")})", style = MaterialTheme.typography.titleSmall) }
            }
            "rooms" -> rooms.forEach { r ->
                OshitechCard {
                    Text(r.str("label").ifBlank { r.str("section") }, style = MaterialTheme.typography.titleSmall)
                    InfoRow("Capacity", r.int("capacity").toString())
                }
            }
        }
    }
}

@Composable
fun AdminNoticesScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/notices/?page_size=50") }
    var title by remember { mutableStateOf("") }
    var body by remember { mutableStateOf("") }
    var audience by remember { mutableStateOf("all") }
    var msg by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Manage Notices", "Publish school announcements", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        OshitechCard {
            FilterChipRow(listOf("all" to "Everyone", "students" to "Students", "teachers" to "Teachers", "staff" to "Staff"), audience, { audience = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Title", title, { title = it })
            Spacer(Modifier.height(6.dp))
            LabeledTextField("Body", body, { body = it }, singleLine = false)
            msg?.let { Spacer(Modifier.height(6.dp)); SuccessBanner(it) }
            Spacer(Modifier.height(8.dp))
            PrimaryButton("Publish Notice", onClick = {
                scope.launch {
                    runCatching {
                        api.postObject("/api/v1/notices/", buildJsonObject {
                            put("title", title.trim()); put("body", body.trim()); put("audience", audience)
                        })
                    }.onSuccess { title = ""; body = ""; msg = "Notice published."; state.reload() }
                }
            })
        }
        state.data.orEmpty().forEach { n ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(n.str("title"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(n.str("audience", "all"))
                }
                Text(n.str("body"), style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

@Composable
fun AdminIdCardsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/id-cards/?page_size=200") }
    var search by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf<String?>(null) }

    val list = state.data.orEmpty().filter {
        val q = search.trim().lowercase()
        q.isEmpty() || it.str("holder_name").lowercase().contains(q) || it.str("reference_no").lowercase().contains(q)
    }
    DataScreenScaffold("ID Cards", "${list.size} cards", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        LabeledTextField("Search holder / ref no", search, { search = it })
        msg?.let { SuccessBanner(it) }
        list.forEach { card ->
            val valid = card.bool("is_valid") && !card.bool("is_revoked")
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(card.str("holder_name"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(if (valid) "Valid" else "Revoked", if (valid) StatusTone.SUCCESS else StatusTone.DANGER)
                }
                InfoRow("Type / Ref", "${card.str("holder_type")} · ${card.str("reference_no")}")
                InfoRow("Valid Until", FormatUtils.shortDate(card.str("valid_until")))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = {
                        scope.launch {
                            runCatching { api.postObject("/api/v1/id-cards/${card.str("id")}/reissue/", buildJsonObject {}) }
                                .onSuccess { msg = "ID card reissued."; state.reload() }
                        }
                    }) { Text("Reissue") }
                    if (valid) {
                        TextButton(onClick = {
                            scope.launch {
                                runCatching { api.postObject("/api/v1/id-cards/${card.str("id")}/revoke/", buildJsonObject {}) }
                                    .onSuccess { msg = "ID card revoked."; state.reload() }
                            }
                        }) { Text("Revoke", color = MaterialTheme.colorScheme.error) }
                    }
                }
            }
        }
    }
}

@Composable
fun AdminLibraryScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val books = async { api.getAllPages("/api/v1/library-books/?page_size=200") }
            val loans = async { api.getAllPages("/api/v1/library-loans/?page_size=200") }
            books.await() to loans.await()
        }
    }
    var tab by remember { mutableStateOf("books") }
    var title by remember { mutableStateOf("") }
    var author by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Library Management", "Books & loan returns", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        FilterChipRow(listOf("books" to "Books", "loans" to "Loans"), tab, { tab = it })
        msg?.let { SuccessBanner(it) }
        if (tab == "books") {
            OshitechCard {
                LabeledTextField("Book Title *", title, { title = it })
                Spacer(Modifier.height(6.dp))
                LabeledTextField("Author", author, { author = it })
                Spacer(Modifier.height(8.dp))
                PrimaryButton("Add Book", onClick = {
                    scope.launch {
                        runCatching {
                            api.postObject("/api/v1/library-books/", buildJsonObject {
                                put("title", title.trim()); put("author", author.trim()); put("total_copies", 1); put("available_copies", 1)
                            })
                        }.onSuccess { title = ""; author = ""; msg = "Book added."; state.reload() }
                    }
                })
            }
            state.data?.first.orEmpty().forEach { b ->
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(b.str("title"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                        StatusPill("${b.int("available_copies")}/${b.int("total_copies")}")
                    }
                    Text(b.str("author"), style = MaterialTheme.typography.bodySmall)
                }
            }
        } else {
            state.data?.second.orEmpty().forEach { l ->
                val open = l.bool("is_open")
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text("${l.str("book_title")} → ${l.str("student_name")}", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                        StatusPill(if (open) "Issued" else "Returned", if (open) StatusTone.WARNING else StatusTone.SUCCESS)
                    }
                    InfoRow("Due", FormatUtils.shortDate(l.str("due_on")))
                    if (open) {
                        OutlinedButton(onClick = {
                            scope.launch {
                                runCatching { api.postObject("/api/v1/library-loans/${l.str("id")}/return_book/", buildJsonObject {}) }
                                    .onSuccess { msg = "Book returned."; state.reload() }
                            }
                        }) { Text("Mark Returned") }
                    }
                }
            }
        }
    }
}

@Composable
fun AdminTeacherRatingsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val state = rememberAsyncData { api.getAllPages("/api/v1/teachers/ratings/?page_size=200") }
    DataScreenScaffold("Teacher Ratings", "Student feedback overview", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No teacher ratings submitted yet.")
        list.forEach { r ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(r.str("teacher_name"), style = MaterialTheme.typography.titleSmall)
                    StatusPill("★ ${r.int("rating")}/5", StatusTone.WARNING)
                }
                Text("By ${r.str("student_name")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (r.str("feedback").isNotBlank()) Text(r.str("feedback"), style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

@Composable
fun AdminParentAccessScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/parent-links/?page_size=200") }
    DataScreenScaffold("Parent Access", "Linked parent-student accounts", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No parent accounts linked yet.")
        list.forEach { pl ->
            val p = pl.obj("parent")
            val s = pl.obj("student")
            OshitechCard {
                Text("${p?.str("name")} (${p?.str("email")})", style = MaterialTheme.typography.titleSmall)
                InfoRow("Linked Student", "${s?.str("name")} (${s?.str("admission_no")})")
                TextButton(onClick = {
                    scope.launch {
                        runCatching { api.delete("/api/v1/parent-links/${pl.str("id")}/") }
                        state.reload()
                    }
                }) { Text("Unlink", color = MaterialTheme.colorScheme.error) }
            }
        }
    }
}
