package `in`.oshitech.erp.ui.screens.teacher

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import `in`.oshitech.erp.core.auth.AuthUser
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray

@Composable
fun TeacherHomeScreen(
    user: AuthUser,
    api: ApiClient,
    darkTheme: Boolean,
    onToggleTheme: () -> Unit,
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit
) {
    val state = rememberAsyncData {
        coroutineScope {
            val classes = async { runCatching { api.getAllPages("/api/v1/academics/classrooms/?page_size=200") }.getOrDefault(emptyList()) }
            val students = async { runCatching { api.getAllPages("/api/v1/students/?page_size=200") }.getOrDefault(emptyList()) }
            val hw = async { runCatching { api.getAllPages("/api/v1/homework/?page_size=100") }.getOrDefault(emptyList()) }
            listOf(classes.await().size, students.await().size, hw.await().size)
        }
    }
    val counts = state.data ?: listOf(-1, -1, -1)
    val show: (Int) -> String = { if (it < 0) "—" else it.toString() }

    val links = listOf(
        Triple("teacher/classes", "My Classes", Icons.Filled.Class),
        Triple("teacher/students", "My Students", Icons.Filled.People),
        Triple("teacher/attendance", "Mark Attendance", Icons.Filled.FactCheck),
        Triple("teacher/homework", "Homework", Icons.Filled.MenuBook),
        Triple("teacher/marks", "Marks Entry", Icons.Filled.Grade),
        Triple("teacher/timetable", "My Schedule", Icons.Filled.CalendarMonth),
        Triple("teacher/leave", "Leave Apply", Icons.Filled.EventBusy),
        Triple("teacher/notices", "Notices", Icons.Filled.Campaign),
        Triple("teacher/id-card", "My ID Card", Icons.Filled.QrCode2),
        Triple("teacher/library", "Library", Icons.Filled.LocalLibrary),
        Triple("teacher/communication", "Communication", Icons.Filled.Forum),
    )

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        GradientHeroHeader(
            title = "Hi, ${user.firstName.ifBlank { "Teacher" }}",
            subtitle = "Teacher Dashboard",
            badgeIcon = Icons.Filled.CastForEducation,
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
                        Triple(Icons.Filled.Class, "Classrooms", show(counts[0])),
                        Triple(Icons.Filled.People, "Students", show(counts[1])),
                    )
                ) { (icon, label, value), mod ->
                    StatTile(icon = icon, label = label, value = value, modifier = mod)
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
                TwoColumnGrid(items = links.mapIndexed { idx, item -> idx to item }) { (idx, entry), mod ->
                    val (route, label, icon) = entry
                    QuickActionTile(icon = icon, label = label, tintColor = palette[idx % palette.size], modifier = mod, onClick = { onNavigate(route) })
                }
            }
            item { Spacer(Modifier.navigationBarsPadding().height(16.dp)) }
        }
    }
}

@Composable
fun TeacherClassesScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val state = rememberAsyncData {
        coroutineScope {
            val classes = async { api.getAllPages("/api/v1/academics/classrooms/?page_size=200") }
            val assignments = async { api.getAllPages("/api/v1/academics/teaching-assignments/?page_size=200") }
            classes.await() to assignments.await()
        }
    }
    DataScreenScaffold("My Classes", "Assigned classrooms & subjects", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val classes = state.data?.first.orEmpty()
        val assignments = state.data?.second.orEmpty()
        if (classes.isEmpty()) EmptyState("No classrooms assigned yet.")
        classes.forEach { c ->
            OshitechCard {
                Text(c.str("label").ifBlank { "Section ${c.str("section")}" }, style = MaterialTheme.typography.titleMedium)
                InfoRow("Capacity", c.int("capacity").toString())
                InfoRow("Assignments", assignments.count { it.str("classroom") == c.str("id") }.toString())
            }
        }
    }
}

@Composable
fun StudentsRosterScreen(api: ApiClient, darkTheme: Boolean, title: String = "Students", onBack: () -> Unit) {
    val state = rememberAsyncData { api.getAllPages("/api/v1/students/?page_size=200") }
    var search by remember { mutableStateOf("") }
    val filtered = state.data.orEmpty().filter { s ->
        val q = search.trim().lowercase()
        if (q.isEmpty()) true else {
            val u = s.obj("user")
            val name = "${u?.str("first_name")} ${u?.str("last_name")}".lowercase()
            name.contains(q) || s.str("admission_no").lowercase().contains(q) || s.str("roll_no").lowercase().contains(q)
        }
    }
    DataScreenScaffold(title, "${filtered.size} students", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        LabeledTextField("Search student", search, { search = it }, placeholder = "Name, admission no, or roll no")
        if (filtered.isEmpty()) EmptyState("No matching students found.")
        filtered.forEach { s ->
            val u = s.obj("user")
            val name = "${u?.str("first_name")} ${u?.str("last_name")}".trim().ifBlank { u?.str("email").orEmpty() }
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(name, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(if (s.bool("is_active", true)) "Active" else "Inactive", if (s.bool("is_active", true)) StatusTone.SUCCESS else StatusTone.DANGER)
                }
                Text("Adm ${s.str("admission_no")} · Roll ${s.str("roll_no", "—")} · ${s.str("classroom_name").ifBlank { "Class ${s.str("class_level")}" }}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

/**
 * Attendance marking screen with DIFF-ONLY save matching Audit Item 03:
 * Loads existing records & remarks for selected classroom+date, and only sends changed entries.
 */
@Composable
fun MarkAttendanceScreen(api: ApiClient, darkTheme: Boolean, title: String = "Mark Attendance", onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val classes = async { api.getAllPages("/api/v1/academics/classrooms/?page_size=200") }
            val students = async { api.getAllPages("/api/v1/students/?page_size=200") }
            classes.await() to students.await()
        }
    }
    var classroomId by remember { mutableStateOf("") }
    var date by remember { mutableStateOf(FormatUtils.todayIso()) }
    var existingMap by remember { mutableStateOf<Map<String, Pair<String, String>>>(emptyMap()) }
    var drafts by remember { mutableStateOf<Map<String, String>>(emptyMap()) }
    var loadingAtt by remember { mutableStateOf(false) }
    var saving by remember { mutableStateOf(false) }
    var attError by remember { mutableStateOf<String?>(null) }
    var message by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(classroomId, date) {
        if (classroomId.isBlank() || !FormatUtils.isValidIsoDate(date)) return@LaunchedEffect
        loadingAtt = true; attError = null; drafts = emptyMap()
        runCatching {
            val qs = "classroom=${java.net.URLEncoder.encode(classroomId, "UTF-8")}&date=${java.net.URLEncoder.encode(date.trim(), "UTF-8")}&page_size=200"
            api.getAllPages("/api/v1/attendance/?$qs")
        }.onSuccess { rows ->
            existingMap = rows.associate { it.str("student") to (it.str("status") to it.str("remarks")) }
        }.onFailure {
            attError = "Could not load existing attendance: ${it.message}"
        }
        loadingAtt = false
    }

    val classStudents = state.data?.second.orEmpty().filter { it.str("classroom") == classroomId }
    val statuses = listOf("present", "absent", "late", "leave")

    DataScreenScaffold(title, "Loads saved marks & saves only changes", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val classes = state.data?.first.orEmpty()
        OshitechCard {
            Text("Select Classroom", style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(6.dp))
            FilterChipRow(classes.map { it.str("id") to it.str("label").ifBlank { it.str("section") } }, classroomId, {
                classroomId = it; message = null; attError = null
            })
            Spacer(Modifier.height(10.dp))
            LabeledTextField("Date (YYYY-MM-DD)", date, { date = it; message = null })
        }

        message?.let { SuccessBanner(it) }
        attError?.let { ErrorBanner(it) }

        if (classroomId.isNotBlank()) {
            if (loadingAtt) {
                Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
            } else {
                Text("Students (${classStudents.size})", style = MaterialTheme.typography.titleSmall)
                classStudents.forEach { st ->
                    val sid = st.str("id")
                    val u = st.obj("user")
                    val prev = existingMap[sid]
                    val current = drafts[sid] ?: prev?.first ?: "present"
                    OshitechCard {
                        Text("${u?.str("first_name")} ${u?.str("last_name")}".trim(), style = MaterialTheme.typography.titleSmall)
                        Spacer(Modifier.height(6.dp))
                        FilterChipRow(statuses.map { it to it.replaceFirstChar(Char::uppercase) }, current, {
                            drafts = drafts + (sid to it)
                            message = null
                        })
                    }
                }
                PrimaryButton(
                    text = "Save Changed Attendance",
                    loading = saving,
                    enabled = !loadingAtt && attError == null && classStudents.isNotEmpty(),
                    onClick = {
                        // Diff-only payload preserving remarks for unchanged/edited rows
                        val entries = classStudents.mapNotNull { st ->
                            val sid = st.str("id")
                            val prev = existingMap[sid]
                            val nextStatus = drafts[sid] ?: prev?.first ?: "present"
                            if (prev != null && prev.first == nextStatus) null
                            else Triple(sid, nextStatus, prev?.second)
                        }
                        if (entries.isEmpty()) {
                            attError = "No attendance changes to save."
                            return@PrimaryButton
                        }
                        saving = true; attError = null; message = null
                        scope.launch {
                            try {
                                val res = api.postObject("/api/v1/attendance/mark/", buildJsonObject {
                                    put("classroom", classroomId)
                                    put("date", date.trim())
                                    putJsonArray("entries") {
                                        entries.forEach { (sid, st, remark) ->
                                            add(buildJsonObject {
                                                put("student", sid)
                                                put("status", st)
                                                if (remark != null) put("remarks", remark)
                                            })
                                        }
                                    }
                                })
                                drafts = emptyMap()
                                message = "Saved attendance for ${res.int("saved", entries.size)} student(s)."
                                // Reload existing
                                val qs = "classroom=${java.net.URLEncoder.encode(classroomId, "UTF-8")}&date=${java.net.URLEncoder.encode(date.trim(), "UTF-8")}&page_size=200"
                                val rows = api.getAllPages("/api/v1/attendance/?$qs")
                                existingMap = rows.associate { it.str("student") to (it.str("status") to it.str("remarks")) }
                            } catch (e: Exception) {
                                attError = e.message
                            } finally {
                                saving = false
                            }
                        }
                    }
                )
            }
        }
    }
}

@Composable
fun TeacherHomeworkScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val classes = async { api.getAllPages("/api/v1/academics/classrooms/?page_size=200") }
            val subjects = async { api.getAllPages("/api/v1/academics/subjects/?page_size=200") }
            val homework = async { api.getAllPages("/api/v1/homework/?page_size=100") }
            Triple(classes.await(), subjects.await(), homework.await())
        }
    }
    var classroomId by remember { mutableStateOf("") }
    var subjectId by remember { mutableStateOf("") }
    var title by remember { mutableStateOf("") }
    var description by remember { mutableStateOf("") }
    var dueDate by remember { mutableStateOf(FormatUtils.todayIso()) }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Homework", "Post & view class assignments", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val classes = state.data?.first.orEmpty()
        val subjects = state.data?.second.orEmpty()
        val hwList = state.data?.third.orEmpty()

        OshitechCard {
            Text("Post Homework", style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(8.dp))
            FilterChipRow(classes.map { it.str("id") to it.str("label").ifBlank { it.str("section") } }, classroomId, { classroomId = it })
            Spacer(Modifier.height(6.dp))
            FilterChipRow(subjects.map { it.str("id") to it.str("name") }, subjectId, { subjectId = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Title *", title, { title = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Description", description, { description = it }, singleLine = false)
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Due Date (YYYY-MM-DD)", dueDate, { dueDate = it })
            msg?.let { Spacer(Modifier.height(6.dp)); SuccessBanner(it) }
            err?.let { Spacer(Modifier.height(6.dp)); ErrorBanner(it) }
            Spacer(Modifier.height(10.dp))
            PrimaryButton("Publish Homework", loading = busy, onClick = {
                if (classroomId.isBlank() || subjectId.isBlank() || title.isBlank()) {
                    err = "Select classroom, subject, and enter title."
                    return@PrimaryButton
                }
                busy = true; msg = null; err = null
                scope.launch {
                    try {
                        api.postObject("/api/v1/homework/", buildJsonObject {
                            put("classroom", classroomId)
                            put("subject", subjectId)
                            put("title", title.trim())
                            put("description", description.trim())
                            put("due_date", dueDate.trim())
                        })
                        title = ""; description = ""
                        msg = "Homework published."
                        state.reload()
                    } catch (e: Exception) {
                        err = e.message
                    } finally {
                        busy = false
                    }
                }
            })
        }

        SectionLabel("Posted Homework (${hwList.size})")
        hwList.forEach { hw ->
            OshitechCard {
                Text(hw.str("title"), style = MaterialTheme.typography.titleSmall)
                Text("${hw.str("subject_name")} · Due ${FormatUtils.shortDate(hw.str("due_date"))}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
fun BulkMarksEntryScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val exams = async { api.getAllPages("/api/v1/exams/exams/?page_size=50") }
            val subjects = async { api.getAllPages("/api/v1/academics/subjects/?page_size=200") }
            val students = async { api.getAllPages("/api/v1/students/?page_size=200") }
            Triple(exams.await(), subjects.await(), students.await())
        }
    }
    var examId by remember { mutableStateOf("") }
    var subjectId by remember { mutableStateOf("") }
    var marks by remember { mutableStateOf<Map<String, String>>(emptyMap()) }
    var absentSet by remember { mutableStateOf<Set<String>>(emptySet()) }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Bulk Marks Entry", "Enter exam marks for a subject", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val exams = state.data?.first.orEmpty()
        val subjects = state.data?.second.orEmpty()
        val students = state.data?.third.orEmpty()

        OshitechCard {
            Text("Exam", style = MaterialTheme.typography.labelMedium)
            FilterChipRow(exams.map { it.str("id") to it.str("name") }, examId, { examId = it })
            Spacer(Modifier.height(8.dp))
            Text("Subject", style = MaterialTheme.typography.labelMedium)
            FilterChipRow(subjects.map { it.str("id") to it.str("name") }, subjectId, { subjectId = it })
        }

        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }

        if (examId.isNotBlank() && subjectId.isNotBlank()) {
            students.forEach { st ->
                val sid = st.str("id")
                val u = st.obj("user")
                val isAbsent = sid in absentSet
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text("${u?.str("first_name")} ${u?.str("last_name")}".trim(), style = MaterialTheme.typography.titleSmall)
                            Text("Roll ${st.str("roll_no", "—")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        FilterChip(
                            selected = isAbsent,
                            onClick = { absentSet = if (isAbsent) absentSet - sid else absentSet + sid },
                            label = { Text("AB") }
                        )
                        OutlinedTextField(
                            value = if (isAbsent) "" else marks[sid].orEmpty(),
                            onValueChange = { marks = marks + (sid to it) },
                            enabled = !isAbsent,
                            placeholder = { Text("Marks") },
                            singleLine = true,
                            modifier = Modifier.width(88.dp)
                        )
                    }
                }
            }
            PrimaryButton("Save Bulk Marks", loading = busy, onClick = {
                val entries = students.filter { it.str("id") in absentSet || !marks[it.str("id")].isNullOrBlank() }
                if (entries.isEmpty()) {
                    err = "Enter marks or mark absent for at least one student."
                    return@PrimaryButton
                }
                busy = true; msg = null; err = null
                scope.launch {
                    try {
                        val res = api.postObject("/api/v1/exams/results/bulk/", buildJsonObject {
                            put("exam", examId)
                            put("subject", subjectId)
                            putJsonArray("entries") {
                                entries.forEach { st ->
                                    val sid = st.str("id")
                                    val ab = sid in absentSet
                                    add(buildJsonObject {
                                        put("student", sid)
                                        put("is_absent", ab)
                                        if (!ab) put("marks_obtained", marks[sid]?.toDoubleOrNull() ?: 0.0)
                                    })
                                }
                            }
                        })
                        msg = "Saved marks for ${res.int("saved", entries.size)} student(s)."
                    } catch (e: Exception) {
                        err = e.message
                    } finally {
                        busy = false
                    }
                }
            })
        }
    }
}
