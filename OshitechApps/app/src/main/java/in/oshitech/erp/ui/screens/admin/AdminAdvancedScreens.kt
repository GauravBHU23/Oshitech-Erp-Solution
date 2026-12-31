package `in`.oshitech.erp.ui.screens.admin

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody

@Composable
fun AdminPromoteStudentsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val batches = async { runCatching { api.getArray("/api/v1/students/promotions/").mapNotNull { it as? kotlinx.serialization.json.JsonObject } }.getOrDefault(emptyList()) }
            val years = async { api.getAllPages("/api/v1/academics/academic-years/?page_size=200") }
            batches.await() to years.await()
        }
    }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Promote Students", "Batch history & undo support", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }
        val batches = state.data?.first.orEmpty()
        SectionLabel("Promotion Batches (${batches.size})")
        if (batches.isEmpty()) EmptyState("No promotion batches yet.")
        batches.forEach { b ->
            val undone = b.bool("undone")
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("Class ${b.str("from_class_level")} → ${b.str("year")}", style = MaterialTheme.typography.titleSmall)
                    StatusPill(if (undone) "Undone" else "Completed", if (undone) StatusTone.WARNING else StatusTone.SUCCESS)
                }
                InfoRow("Promoted / Detained / Out", "${b.int("promoted")} / ${b.int("detained")} / ${b.int("passed_out")}")
                if (!undone) {
                    TextButton(onClick = {
                        scope.launch {
                            runCatching { api.postObject("/api/v1/students/undo-promotion/", buildJsonObject { put("batch", b.str("batch")) }) }
                                .onSuccess { msg = "Batch undone (${it.int("restored")} restored)."; state.reload() }
                                .onFailure { err = it.message }
                        }
                    }) { Text("Undo Promotion", color = MaterialTheme.colorScheme.error) }
                }
            }
        }
    }
}

@Composable
fun AdminStudentDocumentsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val studentsState = rememberAsyncData { api.getAllPages("/api/v1/students/?page_size=200") }
    var selectedId by remember { mutableStateOf("") }
    var record by remember { mutableStateOf<kotlinx.serialization.json.JsonObject?>(null) }
    var msg by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(selectedId) {
        if (selectedId.isNotBlank()) {
            record = runCatching { api.getObject("/api/v1/students/$selectedId/records/") }.getOrNull()
        }
    }

    DataScreenScaffold("Student Documents", "Records, TC & bonafide certificates", onBack, darkTheme, studentsState.loading, studentsState.refreshing, studentsState.error, studentsState.reload) {
        val list = studentsState.data.orEmpty()
        FilterChipRow(list.take(30).map { it.str("id") to "${it.obj("user")?.str("first_name")} (${it.str("admission_no")})" }, selectedId, { selectedId = it })
        msg?.let { SuccessBanner(it) }
        record?.let { r ->
            OshitechCard {
                Text(r.str("student_name"), style = MaterialTheme.typography.titleMedium)
                InfoRow("Admission No", r.str("admission_no"))
                InfoRow("Documents", r.arr("documents").size.toString())
                InfoRow("Certificates", r.arr("certificates").size.toString())
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = {
                        scope.launch {
                            runCatching { api.postObject("/api/v1/students/$selectedId/records/certificate/", buildJsonObject { put("kind", "bonafide") }) }
                                .onSuccess { record = it; msg = "Bonafide certificate issued." }
                        }
                    }) { Text("Issue Bonafide") }
                    OutlinedButton(onClick = {
                        scope.launch {
                            runCatching { api.postObject("/api/v1/students/$selectedId/records/certificate/", buildJsonObject { put("kind", "transfer") }) }
                                .onSuccess { record = it; msg = "Transfer certificate issued." }
                        }
                    }) { Text("Issue TC") }
                }
            }
        }
    }
}

@Composable
fun AdminImportStudentsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var result by remember { mutableStateOf<kotlinx.serialization.json.JsonObject?>(null) }
    var busy by remember { mutableStateOf(false) }
    var err by remember { mutableStateOf<String?>(null) }
    var dryRun by remember { mutableStateOf(true) }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        busy = true; err = null
        scope.launch {
            try {
                val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                    ?: throw IllegalStateException("Could not read file")
                val mime = context.contentResolver.getType(uri) ?: "text/csv"
                val ext = if (mime.contains("spreadsheet") || mime.contains("excel")) "xlsx" else "csv"
                val form = MultipartBody.Builder().setType(MultipartBody.FORM)
                    .addFormDataPart("file", "students.$ext", bytes.toRequestBody(mime.toMediaTypeOrNull()))
                    .build()
                result = api.postMultipart("/api/v1/students/import/?dry_run=${if (dryRun) "true" else "false"}", form)
            } catch (e: Exception) {
                err = e.message
            } finally {
                busy = false
            }
        }
    }

    DataScreenScaffold("Import Students", "Upload Excel / CSV with dry-run preview", onBack, darkTheme) {
        OshitechCard {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text("Dry-run Preview Only", style = MaterialTheme.typography.titleSmall)
                Switch(checked = dryRun, onCheckedChange = { dryRun = it })
            }
            Spacer(Modifier.height(10.dp))
            PrimaryButton(if (busy) "Uploading..." else "Pick CSV / Excel File", loading = busy, onClick = {
                picker.launch("*/*")
            })
        }
        err?.let { ErrorBanner(it) }
        result?.let { r ->
            OshitechCard {
                InfoRow("Total Rows", r.int("total").toString())
                InfoRow("Valid", r.int("valid").toString())
                InfoRow("Invalid", r.int("invalid").toString())
                if (r.str("detail").isNotBlank()) Text(r.str("detail"), style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

@Composable
fun AdminScheduledReportsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/scheduled-reports/?page_size=100") }
    var type by remember { mutableStateOf("attendance") }
    var email by remember { mutableStateOf("") }
    var freq by remember { mutableStateOf("weekly") }

    DataScreenScaffold("Scheduled Reports", "Automated email reports", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        OshitechCard {
            FilterChipRow(listOf("attendance" to "Attendance", "fees" to "Fees", "results" to "Results"), type, { type = it })
            Spacer(Modifier.height(6.dp))
            FilterChipRow(listOf("daily" to "Daily", "weekly" to "Weekly", "monthly" to "Monthly"), freq, { freq = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Recipient Email", email, { email = it })
            Spacer(Modifier.height(8.dp))
            PrimaryButton("Add Schedule", onClick = {
                scope.launch {
                    runCatching {
                        api.postObject("/api/v1/scheduled-reports/", buildJsonObject {
                            put("report_type", type); put("frequency", freq)
                            put("recipient_email", email.trim())
                            put("next_run_at", "${FormatUtils.todayIso()}T08:00:00Z")
                            put("is_active", true)
                        })
                    }.onSuccess { email = ""; state.reload() }
                }
            })
        }
        state.data.orEmpty().forEach { r ->
            val active = r.bool("is_active", true)
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("${r.str("report_type").uppercase()} (${r.str("frequency")})", style = MaterialTheme.typography.titleSmall)
                    StatusPill(if (active) "Active" else "Paused", if (active) StatusTone.SUCCESS else StatusTone.WARNING)
                }
                Text(r.str("recipient_email"), style = MaterialTheme.typography.bodySmall)
                Row {
                    TextButton(onClick = {
                        scope.launch {
                            runCatching { api.patchObject("/api/v1/scheduled-reports/${r.str("id")}/", buildJsonObject { put("is_active", !active) }) }
                            state.reload()
                        }
                    }) { Text(if (active) "Pause" else "Resume") }
                    TextButton(onClick = {
                        scope.launch {
                            runCatching { api.delete("/api/v1/scheduled-reports/${r.str("id")}/") }
                            state.reload()
                        }
                    }) { Text("Delete", color = MaterialTheme.colorScheme.error) }
                }
            }
        }
    }
}

@Composable
fun AdminSupportInboxScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getObject("/api/v1/support-requests/?page_size=100") }
    var selected by remember { mutableStateOf<kotlinx.serialization.json.JsonObject?>(null) }
    var replyText by remember { mutableStateOf("") }

    DataScreenScaffold("Support Inbox", "${state.data?.int("open_count") ?: 0} open enquiries", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data?.arr("results").orEmpty()
        if (list.isEmpty()) EmptyState("No support requests yet.")
        list.forEach { t ->
            val st = t.str("status")
            OshitechCard(onClick = { selected = t; replyText = "" }) {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(t.str("subject"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(st, when (st) { "resolved" -> StatusTone.SUCCESS; "open" -> StatusTone.DANGER; else -> StatusTone.WARNING })
                }
                Text("${t.str("name")} · ${t.str("email")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(t.str("message"), style = MaterialTheme.typography.bodySmall)
            }
        }
    }

    selected?.let { t ->
        AlertDialog(
            onDismissRequest = { selected = null },
            title = { Text("Reply: ${t.str("subject")}") },
            text = { LabeledTextField("Reply message", replyText, { replyText = it }, singleLine = false) },
            confirmButton = {
                Button(onClick = {
                    scope.launch {
                        if (replyText.isNotBlank()) {
                            runCatching { api.postObject("/api/v1/support-requests/${t.str("id")}/messages/", buildJsonObject { put("body", replyText.trim()) }) }
                        }
                        runCatching { api.patchObject("/api/v1/support-requests/${t.str("id")}/", buildJsonObject { put("status", "resolved") }) }
                        selected = null; state.reload()
                    }
                }) { Text("Reply & Resolve") }
            },
            dismissButton = { TextButton(onClick = { selected = null }) { Text("Close") } }
        )
    }
}

@Composable
fun AdminAuditLogsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val state = rememberAsyncData { api.getAllPages("/api/v1/audit-logs/?page_size=100") }
    DataScreenScaffold("Audit Logs", "Recent system activity trail", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No audit logs recorded yet.")
        list.forEach { log ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(log.str("action"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(log.str("model"))
                }
                Text("${log.str("user_name")} (${log.str("user_role")})", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text("${FormatUtils.shortDate(log.str("created_at"))} · IP ${log.str("ip_address", "—")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
fun AdminSecurityScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val alerts = async { runCatching { api.getObject("/api/v1/security-events/alerts/").arr("results") }.getOrDefault(emptyList()) }
            val events = async { runCatching { api.getObject("/api/v1/security-events/").arr("results") }.getOrDefault(emptyList()) }
            alerts.await() to events.await()
        }
    }
    DataScreenScaffold("Security & Alerts", "Failed logins, MFA & threat alerts", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        SectionLabel("Active Alerts")
        val alerts = state.data?.first.orEmpty()
        if (alerts.isEmpty()) EmptyState("No active security alerts.", Icons.Filled.VerifiedUser)
        alerts.forEach { a ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(a.str("email"), style = MaterialTheme.typography.titleSmall)
                    StatusPill(a.str("severity"), StatusTone.DANGER)
                }
                InfoRow("Attempts", a.int("attempts").toString())
                InfoRow("IP", a.str("ip_address", "—"))
                if (!a.bool("acknowledged")) {
                    OutlinedButton(onClick = {
                        scope.launch {
                            runCatching {
                                api.postObject("/api/v1/security-events/alerts/${java.net.URLEncoder.encode(a.str("fingerprint"), "UTF-8")}/acknowledge/", buildJsonObject { put("note", "Reviewed on mobile") })
                            }
                            state.reload()
                        }
                    }) { Text("Acknowledge Alert") }
                }
            }
        }
        SectionLabel("Recent Events")
        state.data?.second.orEmpty().forEach { e ->
            OshitechCard {
                Text("${e.str("kind")} · ${e.str("email")}", style = MaterialTheme.typography.titleSmall)
                Text("${FormatUtils.shortDate(e.str("created_at"))} · IP ${e.str("ip_address", "—")}", style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

@Composable
fun AdminLoginActivityScreen(api: ApiClient, isSuper: Boolean, darkTheme: Boolean, onBack: () -> Unit) {
    val state = rememberAsyncData {
        if (isSuper) api.getObject("/api/v1/auth/admin-logins/").arr("results")
        else api.getObject("/api/v1/auth/login-activity/").arr("recent")
    }
    DataScreenScaffold("Admin Sign-In Activity", "Device, browser & IP history", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No sign-in records found.")
        list.forEach { r ->
            OshitechCard {
                r.obj("user")?.let { Text("${it.str("name")} (${it.str("role")})", style = MaterialTheme.typography.titleSmall) }
                InfoRow("Device", "${r.str("device")} · ${r.str("os")}")
                InfoRow("Browser", r.str("browser"))
                InfoRow("IP", r.str("ip_address", "—"))
                InfoRow("Location", r.str("location", "—"))
                InfoRow("When", FormatUtils.shortDate(r.str("created_at")))
            }
        }
    }
}

@Composable
fun AdminAccountsStaffScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/schools/?page_size=200") }
    var schoolId by remember { mutableStateOf("") }
    var first by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var pass by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Accounts Staff", "Create school accountant accounts", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val schools = state.data.orEmpty()
        OshitechCard {
            FilterChipRow(schools.map { it.str("id") to it.str("name") }, schoolId, { schoolId = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("First Name *", first, { first = it })
            Spacer(Modifier.height(6.dp))
            LabeledTextField("Email *", email, { email = it })
            Spacer(Modifier.height(6.dp))
            PasswordTextField("Password *", pass, { pass = it }, placeholder = "Create password (min 8 chars)")
            msg?.let { Spacer(Modifier.height(6.dp)); SuccessBanner(it) }
            err?.let { Spacer(Modifier.height(6.dp)); ErrorBanner(it) }
            Spacer(Modifier.height(10.dp))
            PrimaryButton("Create Accountant", onClick = {
                scope.launch {
                    val form = MultipartBody.Builder().setType(MultipartBody.FORM)
                        .addFormDataPart("first_name", first.trim())
                        .addFormDataPart("email", email.trim())
                        .addFormDataPart("password", pass)
                        .build()
                    runCatching { api.postMultipart("/api/v1/schools/$schoolId/create-accountant/", form) }
                        .onSuccess { msg = "Accountant created!"; first = ""; email = ""; pass = "" }
                        .onFailure { err = it.message }
                }
            })
        }
    }
}

@Composable
fun AdminSubscriptionsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val state = rememberAsyncData {
        coroutineScope {
            val catalog = async { runCatching { api.getObject("/api/v1/subscriptions/catalog/").arr("plans") }.getOrDefault(emptyList()) }
            val usage = async { runCatching { api.getObject("/api/v1/subscriptions/usage/") }.getOrNull() }
            catalog.await() to usage.await()
        }
    }
    DataScreenScaffold("Subscription Plans", "Catalog & school usage", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        state.data?.second?.let { u ->
            TwoColumnGrid(
                listOf(
                    Triple(Icons.Filled.Business, "Total Schools", u.int("total_schools").toString()),
                    Triple(Icons.Filled.CheckCircle, "Active Schools", u.int("active_schools").toString()),
                )
            ) { (icon, label, value), mod -> StatTile(icon, label, value, modifier = mod) }
        }
        SectionLabel("Available Plans")
        state.data?.first.orEmpty().forEach { p ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(p.str("name"), style = MaterialTheme.typography.titleMedium)
                    StatusPill("${FormatUtils.formatInr(p.str("amount"))} / ${p.str("term")}")
                }
                Text(p.strList("modules").joinToString(", "), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        SectionLabel("School Usage")
        state.data?.second?.arr("schools").orEmpty().forEach { s ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(s.str("school"), style = MaterialTheme.typography.titleSmall)
                    StatusPill(s.str("status"), if (s.str("status") == "active") StatusTone.SUCCESS else StatusTone.WARNING)
                }
                InfoRow("Plan", s.str("plan"))
                InfoRow("Active Users", s.int("active_users").toString())
            }
        }
    }
}

/** Bonus FastAPI modules: Transport, Inventory & Payroll — nothing missed! */
@Composable
fun CampusGenericListScreen(
    title: String,
    subtitle: String,
    endpoint: String,
    api: ApiClient,
    darkTheme: Boolean,
    onBack: () -> Unit
) {
    val state = rememberAsyncData(endpoint) { api.getAllPages("$endpoint?page_size=100") }
    DataScreenScaffold(title, subtitle, onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No $title records yet.")
        list.forEach { item ->
            OshitechCard {
                val heading = item.str("name")
                    .ifBlank { item.str("title") }
                    .ifBlank { item.str("registration_number") }
                    .ifBlank { item.str("month") }
                    .ifBlank { item.str("id").take(8) }
                Text(heading, style = MaterialTheme.typography.titleSmall)
                item.entries.take(5).forEach { (k, v) ->
                    val valStr = v.toString().trim('"')
                    if (k != "id" && k != "school" && valStr.isNotBlank() && valStr != "null") {
                        InfoRow(k.replace('_', ' ').replaceFirstChar(Char::uppercase), valStr)
                    }
                }
            }
        }
    }
}
