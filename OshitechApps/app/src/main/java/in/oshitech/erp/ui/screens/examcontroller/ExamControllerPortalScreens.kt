package `in`.oshitech.erp.ui.screens.examcontroller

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
fun ExamControllerHomeScreen(
    user: AuthUser,
    api: ApiClient,
    darkTheme: Boolean,
    onToggleTheme: () -> Unit,
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit
) {
    val state = rememberAsyncData {
        coroutineScope {
            val exams = async { runCatching { api.getAllPages("/api/v1/exams/exams/?page_size=50") }.getOrDefault(emptyList()) }
            val admits = async { runCatching { api.getAllPages("/api/v1/exams/admit-cards/?page_size=200") }.getOrDefault(emptyList()) }
            exams.await().size to admits.await().size
        }
    }
    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        GradientHeroHeader(
            title = "Hi, ${user.firstName.ifBlank { "Controller" }}",
            subtitle = "Exam Controller Dashboard",
            badgeIcon = Icons.Filled.Assignment,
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
                        Triple(Icons.Filled.Assignment, "Total Exams", state.data?.first?.toString() ?: "—"),
                        Triple(Icons.Filled.Badge, "Admit Cards", state.data?.second?.toString() ?: "—"),
                    )
                ) { (icon, label, valStr), mod -> StatTile(icon, label, valStr, modifier = mod) }
            }
            item {
                SectionLabel("Exam Management")
                val ePalette = listOf(
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalRose,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalBlue,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalAmber,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalTeal
                )
                TwoColumnGrid(
                    items = listOf(
                        Triple("exams/manage", "Manage Exams", Icons.Filled.EventNote),
                        Triple("exams/schedules", "Exam Schedules", Icons.Filled.Schedule),
                        Triple("teacher/marks", "Bulk Marks Entry", Icons.Filled.Grade),
                        Triple("exams/admit-cards", "Admit Cards", Icons.Filled.Badge),
                    ).mapIndexed { idx, item -> idx to item }
                ) { (idx, entry), mod ->
                    val (route, label, icon) = entry
                    QuickActionTile(icon, label, tintColor = ePalette[idx % ePalette.size], modifier = mod, onClick = { onNavigate(route) })
                }
            }
        }
    }
}

@Composable
fun ManageExamsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val exams = async { api.getAllPages("/api/v1/exams/exams/?page_size=50") }
            val courses = async { api.getAllPages("/api/v1/academics/courses/?page_size=200") }
            val years = async { api.getAllPages("/api/v1/academics/academic-years/?page_size=200") }
            Triple(exams.await(), courses.await(), years.await())
        }
    }
    var name by remember { mutableStateOf("") }
    var courseId by remember { mutableStateOf("") }
    var yearId by remember { mutableStateOf("") }
    var startDate by remember { mutableStateOf(FormatUtils.todayIso()) }
    var endDate by remember { mutableStateOf(FormatUtils.todayIso()) }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Manage Exams", "Create exams, admit cards & publish results", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val exams = state.data?.first.orEmpty()
        val courses = state.data?.second.orEmpty()
        val years = state.data?.third.orEmpty()

        OshitechCard {
            Text("Create New Exam", style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Exam Name *", name, { name = it }, placeholder = "e.g. Half Yearly 2026")
            Spacer(Modifier.height(8.dp))
            FilterChipRow(courses.map { it.str("id") to it.str("name") }, courseId, { courseId = it })
            Spacer(Modifier.height(6.dp))
            FilterChipRow(years.map { it.str("id") to it.str("name") }, yearId, { yearId = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Start Date", startDate, { startDate = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("End Date", endDate, { endDate = it })
            msg?.let { Spacer(Modifier.height(6.dp)); SuccessBanner(it) }
            err?.let { Spacer(Modifier.height(6.dp)); ErrorBanner(it) }
            Spacer(Modifier.height(10.dp))
            PrimaryButton("Create Exam", loading = busy, onClick = {
                if (name.isBlank() || courseId.isBlank() || yearId.isBlank()) {
                    err = "Enter exam name, course, and academic year."
                    return@PrimaryButton
                }
                busy = true; msg = null; err = null
                scope.launch {
                    try {
                        api.postObject("/api/v1/exams/exams/", buildJsonObject {
                            put("name", name.trim())
                            put("course", courseId)
                            put("academic_year", yearId)
                            put("start_date", startDate.trim())
                            put("end_date", endDate.trim())
                        })
                        name = ""; msg = "Exam created."; state.reload()
                    } catch (e: Exception) { err = e.message } finally { busy = false }
                }
            })
        }

        SectionLabel("Exams (${exams.size})")
        exams.forEach { ex ->
            val id = ex.str("id")
            val published = ex.bool("results_published")
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(ex.str("name"), style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                    StatusPill(if (published) "Published" else ex.str("status"), if (published) StatusTone.SUCCESS else StatusTone.INFO)
                }
                Text("${FormatUtils.shortDate(ex.str("start_date"))} – ${FormatUtils.shortDate(ex.str("end_date"))}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = {
                        scope.launch {
                            runCatching { api.postObject("/api/v1/exams/exams/$id/generate-admit-cards/", buildJsonObject {}) }
                                .onSuccess { msg = "Generated ${it.int("created")} admit card(s)."; state.reload() }
                                .onFailure { err = it.message }
                        }
                    }) { Text("Admit Cards") }
                    Button(onClick = {
                        scope.launch {
                            val action = if (published) "unlock-results" else "publish-results"
                            runCatching { api.postObject("/api/v1/exams/exams/$id/$action/", buildJsonObject {}) }
                                .onSuccess { msg = it.str("detail").ifBlank { "Updated!" }; state.reload() }
                                .onFailure { err = it.message }
                        }
                    }) { Text(if (published) "Unlock" else "Publish") }
                }
            }
        }
    }
}

@Composable
fun ExamSchedulesManageScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val exams = async { api.getAllPages("/api/v1/exams/exams/?page_size=50") }
            val subjects = async { api.getAllPages("/api/v1/academics/subjects/?page_size=200") }
            val schedules = async { api.getAllPages("/api/v1/exams/schedules/?page_size=100") }
            Triple(exams.await(), subjects.await(), schedules.await())
        }
    }
    var examId by remember { mutableStateOf("") }
    var subjectId by remember { mutableStateOf("") }
    var date by remember { mutableStateOf(FormatUtils.todayIso()) }
    var startTime by remember { mutableStateOf("09:00") }
    var endTime by remember { mutableStateOf("12:00") }
    var maxMarks by remember { mutableStateOf("100") }
    var passMarks by remember { mutableStateOf("33") }
    var venue by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Exam Schedules", "Set subject dates, timings & venue", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val exams = state.data?.first.orEmpty()
        val subjects = state.data?.second.orEmpty()
        val schedules = state.data?.third.orEmpty()
        OshitechCard {
            Text("Add Schedule Entry", style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(6.dp))
            FilterChipRow(exams.map { it.str("id") to it.str("name") }, examId, { examId = it })
            Spacer(Modifier.height(6.dp))
            FilterChipRow(subjects.map { it.str("id") to it.str("name") }, subjectId, { subjectId = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Date (YYYY-MM-DD)", date, { date = it })
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Box(Modifier.weight(1f)) { LabeledTextField("Start (HH:MM)", startTime, { startTime = it }) }
                Box(Modifier.weight(1f)) { LabeledTextField("End (HH:MM)", endTime, { endTime = it }) }
            }
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Box(Modifier.weight(1f)) { LabeledTextField("Max Marks", maxMarks, { maxMarks = it }) }
                Box(Modifier.weight(1f)) { LabeledTextField("Pass Marks", passMarks, { passMarks = it }) }
            }
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Venue / Room", venue, { venue = it })
            msg?.let { Spacer(Modifier.height(6.dp)); SuccessBanner(it) }
            err?.let { Spacer(Modifier.height(6.dp)); ErrorBanner(it) }
            Spacer(Modifier.height(10.dp))
            PrimaryButton("Add Schedule", onClick = {
                scope.launch {
                    runCatching {
                        api.postObject("/api/v1/exams/schedules/", buildJsonObject {
                            put("exam", examId)
                            put("subject", subjectId)
                            put("date", date.trim())
                            put("start_time", startTime.trim())
                            put("end_time", endTime.trim())
                            put("max_marks", maxMarks.toIntOrNull() ?: 100)
                            put("pass_marks", passMarks.toIntOrNull() ?: 33)
                            put("venue", venue.trim())
                        })
                    }.onSuccess { msg = "Schedule added."; state.reload() }.onFailure { err = it.message }
                }
            })
        }
        SectionLabel("Scheduled Papers (${schedules.size})")
        schedules.forEach { sc ->
            OshitechCard {
                Text("${sc.str("subject_name").ifBlank { "Subject" }} · ${FormatUtils.shortDate(sc.str("date"))}", style = MaterialTheme.typography.titleSmall)
                Text("${sc.str("start_time").take(5)}–${sc.str("end_time").take(5)} · Venue: ${sc.str("venue", "—")} · Max ${sc.int("max_marks")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
fun ManageAdmitCardsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/exams/admit-cards/?page_size=200") }
    var search by remember { mutableStateOf("") }
    val list = state.data.orEmpty().filter {
        val q = search.trim().lowercase()
        q.isEmpty() || it.str("student_name").lowercase().contains(q) || it.str("roll_no").lowercase().contains(q)
    }

    DataScreenScaffold("Admit Cards", "${list.size} issued", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        LabeledTextField("Search student / roll no", search, { search = it })
        list.forEach { card ->
            val revoked = card.bool("is_revoked")
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(card.str("student_name"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(if (revoked) "Revoked" else "Valid", if (revoked) StatusTone.DANGER else StatusTone.SUCCESS)
                }
                InfoRow("Exam", card.str("exam_name"))
                InfoRow("Roll No", card.str("roll_no"))
                InfoRow("Code", card.str("code"))
                if (!revoked) {
                    TextButton(onClick = {
                        scope.launch {
                            runCatching { api.postObject("/api/v1/exams/admit-cards/${card.str("id")}/revoke/", buildJsonObject {}) }
                            state.reload()
                        }
                    }) { Text("Revoke Admit Card", color = MaterialTheme.colorScheme.error) }
                }
            }
        }
    }
}
