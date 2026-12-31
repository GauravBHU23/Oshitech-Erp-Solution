package `in`.oshitech.erp.ui.screens.streadmin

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
import kotlinx.serialization.json.putJsonArray
import okhttp3.MultipartBody

@Composable
fun StreAdminHomeScreen(
    user: AuthUser,
    api: ApiClient,
    darkTheme: Boolean,
    onToggleTheme: () -> Unit,
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit
) {
    val state = rememberAsyncData { api.getObject("/api/v1/stre/admin/dashboard/") }
    val d = state.data

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        GradientHeroHeader(
            title = "STRE Admin Portal",
            subtitle = "Hi, ${user.firstName.ifBlank { "Admin" }}",
            badgeIcon = Icons.Filled.WorkspacePremium,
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
                        Triple(Icons.Filled.HowToReg, "Registrations", d?.int("registrations")?.toString() ?: "—") to StatusTone.INFO,
                        Triple(Icons.Filled.Paid, "Collected", FormatUtils.formatInr(d?.str("collected"))) to StatusTone.SUCCESS,
                        Triple(Icons.Filled.Badge, "Admit Cards", d?.int("admit_cards")?.toString() ?: "—") to StatusTone.INFO,
                        Triple(Icons.Filled.PendingActions, "Payment Pending", d?.int("payment_pending")?.toString() ?: "—") to StatusTone.WARNING,
                        Triple(Icons.Filled.Today, "Today", d?.int("today")?.toString() ?: "—") to StatusTone.SUCCESS,
                        Triple(Icons.Filled.SupportAgent, "Open Support", d?.int("support_open")?.toString() ?: "—") to StatusTone.DANGER,
                    )
                ) { (info, tone), mod ->
                    StatTile(info.first, info.second, info.third, accent = tone, modifier = mod)
                }
            }
            item {
                SectionLabel("STRE Modules")
                val sPalette = listOf(
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalTeal,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalBlue,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalAmber,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalRose,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalEmerald,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalViolet,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalIndigo,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalCyan
                )
                TwoColumnGrid(
                    items = listOf(
                        Triple("stre/exams", "Exams", Icons.Filled.EventNote),
                        Triple("stre/registrations", "Registrations", Icons.Filled.HowToReg),
                        Triple("stre/results", "Results & Merit", Icons.Filled.EmojiEvents),
                        Triple("stre/online-monitor", "Online Monitor", Icons.Filled.Monitor),
                        Triple("stre/attendance", "Exam Attendance", Icons.Filled.FactCheck),
                        Triple("stre/exam-center", "Slots & Subjects", Icons.Filled.MeetingRoom),
                        Triple("stre/questions", "Question Bank", Icons.Filled.Quiz),
                        Triple("stre/payments", "Payments & Emails", Icons.Filled.SyncAlt),
                        Triple("stre/support", "Support Tickets", Icons.Filled.SupportAgent),
                        Triple("stre/feedback", "Feedback", Icons.Filled.RateReview),
                        Triple("stre/notices", "STRE Notices", Icons.Filled.Campaign),
                    ).mapIndexed { idx, item -> idx to item }
                ) { (idx, entry), mod ->
                    val (route, label, icon) = entry
                    QuickActionTile(icon, label, tintColor = sPalette[idx % sPalette.size], modifier = mod, onClick = { onNavigate(route) })
                }
            }
        }
    }
}

@Composable
fun StreAdminExamsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/stre/admin/exams/?page_size=100") }
    var title by remember { mutableStateOf("") }
    var code by remember { mutableStateOf("") }
    var examDate by remember { mutableStateOf(FormatUtils.todayIso()) }
    var lastDate by remember { mutableStateOf(FormatUtils.todayIso()) }
    var fee by remember { mutableStateOf("200") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("STRE Exams", "Create & toggle registration windows", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        OshitechCard {
            Text("Create STRE Exam", style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Title", title, { title = it })
            Spacer(Modifier.height(6.dp))
            LabeledTextField("Code *", code, { code = it.uppercase() })
            Spacer(Modifier.height(6.dp))
            LabeledTextField("Exam Date (YYYY-MM-DD)", examDate, { examDate = it })
            Spacer(Modifier.height(6.dp))
            LabeledTextField("Last Date (YYYY-MM-DD)", lastDate, { lastDate = it })
            Spacer(Modifier.height(6.dp))
            LabeledTextField("Fee (INR)", fee, { fee = it })
            msg?.let { Spacer(Modifier.height(6.dp)); SuccessBanner(it) }
            err?.let { Spacer(Modifier.height(6.dp)); ErrorBanner(it) }
            Spacer(Modifier.height(8.dp))
            PrimaryButton("Create Exam", onClick = {
                scope.launch {
                    runCatching {
                        api.postObject("/api/v1/stre/admin/exams/", buildJsonObject {
                            put("title", title.trim())
                            put("code", code.trim())
                            put("exam_date", examDate.trim())
                            put("last_date", lastDate.trim())
                            put("fee", fee.trim())
                        })
                    }.onSuccess { msg = "STRE exam created."; title = ""; code = ""; state.reload() }
                        .onFailure { err = it.message }
                }
            })
        }

        state.data.orEmpty().forEach { ex ->
            val open = ex.bool("registration_open")
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(ex.str("title").ifBlank { ex.str("code") }, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                    StatusPill(if (open) "Open" else "Closed", if (open) StatusTone.SUCCESS else StatusTone.WARNING)
                }
                InfoRow("Code", ex.str("code"))
                InfoRow("Exam Date", FormatUtils.shortDate(ex.str("exam_date")))
                InfoRow("Fee", FormatUtils.formatInr(ex.str("fee")))
                InfoRow("Registrations", ex.int("registration_count").toString())
                Spacer(Modifier.height(6.dp))
                OutlinedButton(onClick = {
                    scope.launch {
                        runCatching {
                            api.patchObject("/api/v1/stre/admin/exams/${ex.str("id")}/", buildJsonObject {
                                put("registration_open", !open)
                            })
                        }.onSuccess { state.reload() }
                    }
                }) { Text(if (open) "Close Registration" else "Open Registration") }
            }
        }
    }
}

@Composable
fun StreAdminRegistrationsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var search by remember { mutableStateOf("") }
    var regStatus by remember { mutableStateOf("") }
    val state = rememberAsyncData(regStatus) {
        coroutineScope {
            val stats = async { runCatching { api.getObject("/api/v1/stre/admin/registrations/stats/") }.getOrNull() }
            val qs = if (regStatus.isNotBlank()) "&reg_status=${java.net.URLEncoder.encode(regStatus, "UTF-8")}" else ""
            val regs = async { api.getAllPages("/api/v1/stre/admin/registrations/?page_size=100$qs") }
            stats.await() to regs.await()
        }
    }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    val list = state.data?.second.orEmpty().filter {
        val q = search.trim().lowercase()
        q.isEmpty() || it.str("full_name").lowercase().contains(q) || it.str("registration_no").lowercase().contains(q) || it.str("roll_no").lowercase().contains(q)
    }

    DataScreenScaffold("STRE Registrations", "${list.size} shown", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val stats = state.data?.first
        if (stats != null) {
            TwoColumnGrid(
                items = listOf(
                    Triple(Icons.Filled.People, "Total", stats.int("total").toString()) to StatusTone.INFO,
                    Triple(Icons.Filled.Paid, "Collected", FormatUtils.formatInr(stats.str("collected"))) to StatusTone.SUCCESS,
                    Triple(Icons.Filled.ErrorOutline, "Pay Failed", stats.int("payment_failed").toString()) to StatusTone.DANGER,
                    Triple(Icons.Filled.MarkEmailRead, "Email Failed", stats.int("email_failed").toString()) to StatusTone.WARNING,
                )
            ) { (info, tone), mod -> StatTile(info.first, info.second, info.third, accent = tone, modifier = mod) }
        }
        FilterChipRow(
            listOf("" to "All", "paid" to "Paid", "pending" to "Pending", "admit_issued" to "Admit Issued", "cancelled" to "Cancelled"),
            regStatus,
            { regStatus = it }
        )
        LabeledTextField("Search candidate", search, { search = it }, placeholder = "Name, Reg No, or Roll No")
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }

        list.forEach { r ->
            val id = r.str("id")
            val st = r.str("status")
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(r.str("full_name"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(r.str("status_label").ifBlank { st }, when (st) { "paid", "admit_issued" -> StatusTone.SUCCESS; "cancelled" -> StatusTone.DANGER; else -> StatusTone.WARNING })
                }
                InfoRow("Reg No / Roll", "${r.str("registration_no")} / ${r.str("roll_no", "—")}")
                InfoRow("Class / School", "${r.str("class_level")} · ${r.str("school_name")}")
                InfoRow("Mobile", r.str("mobile"))
                Spacer(Modifier.height(6.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (st == "pending") {
                        OutlinedButton(onClick = {
                            scope.launch {
                                runCatching { api.postObject("/api/v1/stre/admin/registrations/$id/mark-paid/", buildJsonObject { put("reference", "MANUAL") }) }
                                    .onSuccess { msg = "Marked as paid."; state.reload() }
                                    .onFailure { err = it.message }
                            }
                        }) { Text("Mark Paid") }
                    }
                    if (st == "paid" || st == "admit_issued") {
                        OutlinedButton(onClick = {
                            scope.launch {
                                runCatching { api.postObject("/api/v1/stre/admin/registrations/$id/issue-admit-card/", buildJsonObject { put("send", true) }) }
                                    .onSuccess { msg = "Admit card issued & emailed."; state.reload() }
                                    .onFailure { err = it.message }
                            }
                        }) { Text("Admit Card") }
                    }
                }
            }
        }
    }
}

@Composable
fun StreAdminResultsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val examsState = rememberAsyncData { api.getAllPages("/api/v1/stre/admin/exams/?page_size=100") }
    var examId by remember { mutableStateOf("") }
    var rowsState by remember { mutableStateOf<kotlinx.serialization.json.JsonObject?>(null) }
    var marksDraft by remember { mutableStateOf<Map<String, String>>(emptyMap()) }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(examId) {
        if (examId.isNotBlank()) {
            runCatching { api.getObject("/api/v1/stre/admin/results/?exam=$examId") }
                .onSuccess { rowsState = it; marksDraft = emptyMap() }
                .onFailure { err = it.message }
        }
    }

    DataScreenScaffold("STRE Results", "Enter marks & publish merit list", onBack, darkTheme, examsState.loading, examsState.refreshing, examsState.error, examsState.reload) {
        FilterChipRow(examsState.data.orEmpty().map { it.str("id") to it.str("title").ifBlank { it.str("code") } }, examId, { examId = it })
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }

        rowsState?.let { rs ->
            val examObj = rs.obj("exam")
            val published = examObj?.bool("results_published") == true
            val rows = rs.arr("rows")
            OshitechCard {
                InfoRow("Candidates", rows.size.toString())
                InfoRow("Published", if (published) "YES" else "NO")
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = {
                        scope.launch {
                            runCatching {
                                api.postObject("/api/v1/stre/admin/results/publish/", buildJsonObject {
                                    put("exam", examId); put("publish", !published); put("email", true)
                                })
                            }.onSuccess { msg = it.str("detail"); rowsState = api.getObject("/api/v1/stre/admin/results/?exam=$examId") }
                                .onFailure { err = it.message }
                        }
                    }) { Text(if (published) "Unpublish" else "Publish Results") }
                }
            }
            rows.forEach { r ->
                val roll = r.str("roll_no")
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(r.str("full_name"), style = MaterialTheme.typography.titleSmall)
                            Text("Roll $roll · Rank ${r.int("rank").takeIf { it > 0 } ?: "—"} · ${r.str("award")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        OutlinedTextField(
                            value = marksDraft[roll] ?: r.str("marks"),
                            onValueChange = { marksDraft = marksDraft + (roll to it) },
                            placeholder = { Text("Marks") },
                            singleLine = true,
                            modifier = Modifier.width(86.dp)
                        )
                    }
                }
            }
            if (marksDraft.isNotEmpty()) {
                PrimaryButton("Save Marks (${marksDraft.size} edited)", onClick = {
                    scope.launch {
                        runCatching {
                            api.postObject("/api/v1/stre/admin/results/save/", buildJsonObject {
                                put("exam", examId)
                                putJsonArray("rows") {
                                    marksDraft.forEach { (roll, m) ->
                                        add(buildJsonObject {
                                            put("roll_no", roll)
                                            put("marks", m.trim())
                                        })
                                    }
                                }
                            })
                        }.onSuccess {
                            msg = it.str("detail").ifBlank { "Saved!" }
                            marksDraft = emptyMap()
                            rowsState = api.getObject("/api/v1/stre/admin/results/?exam=$examId")
                        }.onFailure { err = it.message }
                    }
                })
            }
        }
    }
}

@Composable
fun StreAdminSupportScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var filter by remember { mutableStateOf("") }
    val state = rememberAsyncData(filter) {
        val qs = if (filter.isNotBlank()) "?page_size=100&status_filter=$filter" else "?page_size=100"
        api.getAllPages("/api/v1/stre/admin/support/$qs")
    }
    var replyTarget by remember { mutableStateOf<kotlinx.serialization.json.JsonObject?>(null) }
    var replyText by remember { mutableStateOf("") }

    DataScreenScaffold("STRE Support", "Candidate helpdesk tickets", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        FilterChipRow(listOf("" to "All", "open" to "Open", "in_progress" to "In Progress", "resolved" to "Resolved"), filter, { filter = it })
        state.data.orEmpty().forEach { t ->
            val st = t.str("status")
            OshitechCard(onClick = { replyTarget = t; replyText = t.str("admin_reply") }) {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("${t.str("ticket_no")} · ${t.str("name")}", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(st, when (st) { "resolved" -> StatusTone.SUCCESS; "open" -> StatusTone.DANGER; else -> StatusTone.WARNING })
                }
                Text(t.str("subject"), style = MaterialTheme.typography.bodyMedium)
                Text(t.str("message"), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }

    replyTarget?.let { t ->
        AlertDialog(
            onDismissRequest = { replyTarget = null },
            title = { Text("Reply ${t.str("ticket_no")}") },
            text = { LabeledTextField("Admin Reply", replyText, { replyText = it }, singleLine = false) },
            confirmButton = {
                Button(onClick = {
                    scope.launch {
                        runCatching {
                            api.patchObject("/api/v1/stre/admin/support/${t.str("id")}/", buildJsonObject {
                                put("status", "resolved")
                                put("admin_reply", replyText.trim())
                            })
                        }
                        replyTarget = null
                        state.reload()
                    }
                }) { Text("Resolve & Reply") }
            },
            dismissButton = { TextButton(onClick = { replyTarget = null }) { Text("Cancel") } }
        )
    }
}

@Composable
fun StreAdminNoticesScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/stre/admin/notices/?page_size=100") }
    var title by remember { mutableStateOf("") }
    var body by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("STRE Notices", "Publish & remove exam notices", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        OshitechCard {
            LabeledTextField("Title", title, { title = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Body", body, { body = it }, singleLine = false)
            msg?.let { Spacer(Modifier.height(6.dp)); SuccessBanner(it) }
            Spacer(Modifier.height(8.dp))
            PrimaryButton("Publish Notice", onClick = {
                scope.launch {
                    val form = MultipartBody.Builder().setType(MultipartBody.FORM)
                        .addFormDataPart("title", title.trim())
                        .addFormDataPart("body", body.trim())
                        .addFormDataPart("is_active", "true")
                        .build()
                    runCatching { api.postMultipart("/api/v1/stre/admin/notices/", form) }
                        .onSuccess { title = ""; body = ""; msg = "Notice published."; state.reload() }
                }
            })
        }
        state.data.orEmpty().forEach { n ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(n.str("title"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    IconButton(onClick = {
                        scope.launch {
                            runCatching { api.delete("/api/v1/stre/admin/notices/${n.str("id")}/") }
                            state.reload()
                        }
                    }) { Icon(Icons.Filled.DeleteOutline, contentDescription = "Delete", tint = MaterialTheme.colorScheme.error) }
                }
                Text(n.str("body"), style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}
