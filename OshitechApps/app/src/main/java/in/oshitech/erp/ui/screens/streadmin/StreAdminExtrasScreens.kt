package `in`.oshitech.erp.ui.screens.streadmin

import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.launch
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

/** STRE Online Proctoring Monitor (/api/v1/stre/admin/online-monitor/). */
@Composable
fun StreOnlineMonitorScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getObject("/api/v1/stre/admin/online-monitor/") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("STRE Online Monitor", "Live sessions, issues & extensions", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }
        val sessions = state.data?.arr("results").orEmpty().ifEmpty { state.data?.arr("sessions").orEmpty() }
        if (sessions.isEmpty()) EmptyState("No active online exam sessions right now.", Icons.Filled.Monitor)
        sessions.forEach { s ->
            val regId = s.str("registration_id").ifBlank { s.str("id") }
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(s.str("full_name", s.str("roll_no")), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(s.str("status", "active"), if (s.int("warnings") > 0) StatusTone.DANGER else StatusTone.SUCCESS)
                }
                InfoRow("Roll No", s.str("roll_no"))
                InfoRow("Warnings", s.int("warnings").toString())
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = {
                        scope.launch {
                            runCatching { api.postObject("/api/v1/stre/admin/online-monitor/$regId/extend/", buildJsonObject { put("minutes", 10) }) }
                                .onSuccess { msg = "Extended by 10 minutes."; state.reload() }
                                .onFailure { err = it.message }
                        }
                    }) { Text("+10 Min") }
                    OutlinedButton(onClick = {
                        scope.launch {
                            runCatching { api.postObject("/api/v1/stre/admin/online-monitor/$regId/resolve/", buildJsonObject {}) }
                                .onSuccess { msg = "Issue resolved."; state.reload() }
                                .onFailure { err = it.message }
                        }
                    }) { Text("Resolve") }
                }
            }
        }
    }
}

/** STRE Exam-Day Attendance (/api/v1/stre/admin/registrations/attendance/). */
@Composable
fun StreAdminAttendanceScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/stre/admin/registrations/attendance/?page_size=100") }
    var search by remember { mutableStateOf("") }
    val list = state.data.orEmpty().filter {
        val q = search.trim().lowercase()
        q.isEmpty() || it.str("full_name").lowercase().contains(q) || it.str("roll_no").lowercase().contains(q)
    }

    DataScreenScaffold("STRE Attendance", "${list.size} candidates", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        LabeledTextField("Search roll no / name", search, { search = it })
        list.forEach { r ->
            val id = r.str("id")
            val present = r.bool("is_present") || r.str("attendance_status") == "present"
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(r.str("full_name"), style = MaterialTheme.typography.titleSmall)
                        Text("Roll ${r.str("roll_no", "—")}", style = MaterialTheme.typography.bodySmall)
                    }
                    StatusPill(if (present) "Present" else "Pending", if (present) StatusTone.SUCCESS else StatusTone.WARNING)
                }
                TextButton(onClick = {
                    scope.launch {
                        if (present) {
                            runCatching { api.delete("/api/v1/stre/admin/registrations/$id/attendance/") }
                        } else {
                            runCatching { api.postObject("/api/v1/stre/admin/registrations/$id/attendance/", buildJsonObject {}) }
                        }
                        state.reload()
                    }
                }) { Text(if (present) "Clear Attendance" else "Mark Present") }
            }
        }
    }
}

/** STRE Exam Centers / Slots & Subjects Management. */
@Composable
fun StreExamCenterScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        val slots = runCatching { api.getAllPages("/api/v1/stre/admin/exam-slots/?page_size=100") }.getOrDefault(emptyList())
        val subjects = runCatching { api.getAllPages("/api/v1/stre/admin/subjects/?page_size=100") }.getOrDefault(emptyList())
        slots to subjects
    }
    var tab by remember { mutableStateOf("slots") }
    var name by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("STRE Exam Center", "Slots & subjects setup", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        FilterChipRow(listOf("slots" to "Exam Slots", "subjects" to "Subjects"), tab, { tab = it })
        msg?.let { SuccessBanner(it) }
        if (tab == "slots") {
            state.data?.first.orEmpty().forEach { s ->
                OshitechCard {
                    Text(s.str("label").ifBlank { s.str("name") }, style = MaterialTheme.typography.titleSmall)
                    InfoRow("Date", FormatUtils.shortDate(s.str("exam_date")))
                    InfoRow("Capacity", s.int("capacity").toString())
                }
            }
        } else {
            OshitechCard {
                LabeledTextField("Subject Name", name, { name = it })
                Spacer(Modifier.height(8.dp))
                PrimaryButton("Add Subject", onClick = {
                    scope.launch {
                        runCatching { api.postObject("/api/v1/stre/admin/subjects/", buildJsonObject { put("name", name.trim()) }) }
                            .onSuccess { name = ""; msg = "Subject added."; state.reload() }
                    }
                })
            }
            state.data?.second.orEmpty().forEach { s ->
                OshitechCard { Text(s.str("name"), style = MaterialTheme.typography.titleSmall) }
            }
        }
    }
}

/** STRE Question Bank (/api/v1/stre/admin/questions/). */
@Composable
fun StreQuestionsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/stre/admin/questions/?page_size=100") }
    DataScreenScaffold("Question Bank", "${state.data?.size ?: 0} questions", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No questions uploaded yet.")
        list.forEach { q ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(q.str("text").ifBlank { q.str("question") }, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    IconButton(onClick = {
                        scope.launch {
                            runCatching { api.delete("/api/v1/stre/admin/questions/${q.str("id")}/") }
                            state.reload()
                        }
                    }) { Icon(Icons.Filled.DeleteOutline, contentDescription = "Delete", tint = MaterialTheme.colorScheme.error) }
                }
                Text("Marks: ${q.int("marks", 1)} · Class ${q.str("class_level")}", style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

/** STRE Payments Reconciliation & Email Logs Resend. */
@Composable
fun StrePaymentsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        val pay = runCatching { api.getObject("/api/v1/stre/admin/registrations/payments/") }.getOrNull()
        val emails = runCatching { api.getObject("/api/v1/stre/admin/email-logs/summary/") }.getOrNull()
        pay to emails
    }
    var msg by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("STRE Payments & Emails", "Sync payments & resend failed emails", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        msg?.let { SuccessBanner(it) }
        OshitechCard {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = {
                    scope.launch {
                        runCatching { api.postObject("/api/v1/stre/admin/registrations/sync-payments/", buildJsonObject {}) }
                            .onSuccess { msg = it.str("detail").ifBlank { "Payment sync triggered." }; state.reload() }
                    }
                }) { Text("Sync Payments") }
                OutlinedButton(onClick = {
                    scope.launch {
                        runCatching { api.postObject("/api/v1/stre/admin/email-logs/resend-failed/", buildJsonObject {}) }
                            .onSuccess { msg = it.str("detail").ifBlank { "Queued failed email resends." }; state.reload() }
                    }
                }) { Text("Resend Failed Emails") }
            }
        }
        state.data?.first?.let { pay ->
            OshitechCard {
                Text("Payments Summary", style = MaterialTheme.typography.titleMedium)
                InfoRow("Collected", FormatUtils.formatInr(pay.str("collected")))
                InfoRow("Transactions", pay.arr("results").size.toString())
            }
        }
        state.data?.second?.let { em ->
            OshitechCard {
                Text("Email Queue Summary", style = MaterialTheme.typography.titleMedium)
                em.entries.take(6).forEach { (k, v) ->
                    InfoRow(k.replace('_', ' ').replaceFirstChar(Char::uppercase), v.toString().trim('"'))
                }
            }
        }
    }
}

/** STRE Admin Candidate Feedback Viewer (/api/v1/stre/admin/feedback/). */
@Composable
fun StreAdminFeedbackScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/stre/admin/feedback/?page_size=100") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Candidate Feedback", "Ratings & comments from candidates", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No exam feedback submitted yet.", Icons.Filled.RateReview)
        list.forEach { fb ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(fb.str("full_name").ifBlank { fb.str("registration_no", "Candidate") }, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill("${fb.int("rating")}/5 ★", StatusTone.WARNING)
                }
                InfoRow("Design Rating", "${fb.int("design_rating")}/5 ★")
                if (fb.str("roll_no").isNotBlank()) InfoRow("Roll No", fb.str("roll_no"))
                if (fb.str("comment").isNotBlank()) {
                    Spacer(Modifier.height(6.dp))
                    Text(fb.str("comment"), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                TextButton(onClick = {
                    scope.launch {
                        runCatching { api.delete("/api/v1/stre/admin/feedback/${fb.str("id")}/") }
                            .onSuccess { msg = "Feedback deleted."; state.reload() }
                            .onFailure { err = it.message }
                    }
                }) { Text("Delete", color = MaterialTheme.colorScheme.error) }
            }
        }
    }
}
