package `in`.oshitech.erp.ui.screens.admin

import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MultipartBody

/** Account Directory (/api/v1/auth/users/) — mirrors manage/users & manage/accounts. */
@Composable
fun AdminUsersDirectoryScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/auth/users/?page_size=100") }
    var search by remember { mutableStateOf("") }
    var roleFilter by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    val list = state.data.orEmpty().filter { u ->
        val q = search.trim().lowercase()
        val matchRole = roleFilter.isBlank() || u.str("role") == roleFilter
        val matchText = q.isEmpty() || u.str("email").lowercase().contains(q) || u.str("first_name").lowercase().contains(q) || u.str("last_name").lowercase().contains(q)
        matchRole && matchText
    }

    DataScreenScaffold("Users & Accounts", "${list.size} accounts", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        FilterChipRow(
            listOf("" to "All", "student" to "Students", "teacher" to "Teachers", "parent" to "Parents", "accountant" to "Accountant", "exam_controller" to "Controller", "school_admin" to "Admin"),
            roleFilter, { roleFilter = it }
        )
        LabeledTextField("Search user", search, { search = it }, placeholder = "Name or email")
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }
        list.forEach { u ->
            val id = u.str("id")
            val active = u.bool("is_active", true)
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("${u.str("first_name")} ${u.str("last_name")}".trim().ifBlank { u.str("email") }, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(if (active) "Active" else "Inactive", if (active) StatusTone.SUCCESS else StatusTone.DANGER)
                }
                InfoRow("Role", u.str("role").replace('_', ' '))
                InfoRow("Email", u.str("email"))
                if (u.str("school_name").isNotBlank()) InfoRow("School", u.str("school_name"))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TextButton(onClick = {
                        scope.launch {
                            runCatching { api.patchObject("/api/v1/auth/users/$id/", buildJsonObject { put("is_active", !active) }) }
                                .onSuccess { msg = "Updated account status."; state.reload() }
                                .onFailure { err = it.message }
                        }
                    }) { Text(if (active) "Disable" else "Enable") }
                }
            }
        }
    }
}

/** Schools & Staff Provisioning (School Admin, Exam Controller, Accountant) — mirrors manage/exam-controllers & accounts-staff. */
@Composable
fun AdminSchoolsProvisionScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/schools/?page_size=200") }
    var selectedSchool by remember { mutableStateOf("") }
    var staffRole by remember { mutableStateOf("exam-controller") }
    var first by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var phone by remember { mutableStateOf("") }
    var pass by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Schools & Staff", "Create Admin, Controller & Accountant", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val schools = state.data.orEmpty()
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }
        OshitechCard {
            Text("Provision School Staff", style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(6.dp))
            FilterChipRow(schools.map { it.str("id") to it.str("name") }, selectedSchool, { selectedSchool = it })
            Spacer(Modifier.height(6.dp))
            FilterChipRow(
                listOf("admin" to "School Admin", "exam-controller" to "Exam Controller", "accountant" to "Accountant"),
                staffRole, { staffRole = it }
            )
            Spacer(Modifier.height(8.dp))
            LabeledTextField("First Name *", first, { first = it })
            Spacer(Modifier.height(6.dp))
            LabeledTextField("Email *", email, { email = it })
            Spacer(Modifier.height(6.dp))
            LabeledTextField("Phone", phone, { phone = it })
            Spacer(Modifier.height(6.dp))
            PasswordTextField("Temp Password *", pass, { pass = it }, placeholder = "Create temporary password")
            Spacer(Modifier.height(10.dp))
            PrimaryButton("Create Staff Account", onClick = {
                if (selectedSchool.isBlank() || email.isBlank() || pass.isBlank()) {
                    err = "Select school, email, and password."
                    return@PrimaryButton
                }
                scope.launch {
                    val form = MultipartBody.Builder().setType(MultipartBody.FORM)
                        .addFormDataPart("first_name", first.trim())
                        .addFormDataPart("email", email.trim())
                        .addFormDataPart("phone", phone.trim())
                        .addFormDataPart("password", pass)
                        .build()
                    runCatching { api.postMultipart("/api/v1/schools/$selectedSchool/create-$staffRole/", form) }
                        .onSuccess {
                            msg = "Created $staffRole account: ${it.str("email")}"
                            first = ""; email = ""; phone = ""; pass = ""
                        }
                        .onFailure { err = it.message }
                }
            })
        }
        SectionLabel("Registered Schools (${schools.size})")
        schools.forEach { s ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(s.str("name"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(s.str("code"))
                }
                InfoRow("City / State", "${s.str("city")}, ${s.str("state")}")
                InfoRow("Plan", s.str("plan"))
            }
        }
    }
}

/** Admin Direct Email Sender (/api/v1/admin-email/) — mirrors manage/emails. */
@Composable
fun AdminDirectEmailScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var recipient by remember { mutableStateOf("") }
    var subject by remember { mutableStateOf("") }
    var body by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Send Admin Email", "Official email via Oshitech SMTP", onBack, darkTheme) {
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }
        OshitechCard {
            LabeledTextField("Recipient Email *", recipient, { recipient = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Subject *", subject, { subject = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Message *", body, { body = it }, singleLine = false)
            Spacer(Modifier.height(12.dp))
            PrimaryButton("Send Email", loading = busy, onClick = {
                busy = true; msg = null; err = null
                scope.launch {
                    try {
                        val res = api.postObject("/api/v1/admin-email/", buildJsonObject {
                            put("recipient_email", recipient.trim())
                            put("subject", subject.trim())
                            put("message", body.trim())
                        })
                        msg = res.str("detail").ifBlank { "Email sent successfully." }
                        recipient = ""; subject = ""; body = ""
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

/** Public Mentors & Web Team CRUD (/api/v1/manage/mentors/ & /api/v1/manage/web-team/). */
@Composable
fun AdminTeamCrudScreen(
    title: String,
    endpoint: String,
    api: ApiClient,
    darkTheme: Boolean,
    onBack: () -> Unit
) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData(endpoint) { api.getAllPages("$endpoint?page_size=100") }
    var name by remember { mutableStateOf("") }
    var roleTitle by remember { mutableStateOf("") }
    var bio by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold(title, "Manage public website showcase", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }
        OshitechCard {
            Text("Add Member", style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(6.dp))
            LabeledTextField("Name *", name, { name = it })
            Spacer(Modifier.height(6.dp))
            LabeledTextField("Role / Designation", roleTitle, { roleTitle = it })
            Spacer(Modifier.height(6.dp))
            LabeledTextField("Bio / Note", bio, { bio = it }, singleLine = false)
            Spacer(Modifier.height(8.dp))
            PrimaryButton("Save", onClick = {
                scope.launch {
                    val form = MultipartBody.Builder().setType(MultipartBody.FORM)
                        .addFormDataPart("name", name.trim())
                        .addFormDataPart("role", roleTitle.trim())
                        .addFormDataPart("bio", bio.trim())
                        .addFormDataPart("is_active", "true")
                        .build()
                    runCatching { api.postMultipart(endpoint, form) }
                        .onSuccess { name = ""; roleTitle = ""; bio = ""; msg = "Added!"; state.reload() }
                        .onFailure { err = it.message }
                }
            })
        }
        state.data.orEmpty().forEach { item ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(item.str("name"), style = MaterialTheme.typography.titleSmall)
                        Text(item.str("role").ifBlank { item.str("designation") }, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    IconButton(onClick = {
                        scope.launch {
                            runCatching { api.delete("$endpoint${item.str("id")}/") }
                            state.reload()
                        }
                    }) { Icon(Icons.Filled.DeleteOutline, contentDescription = "Delete", tint = MaterialTheme.colorScheme.error) }
                }
            }
        }
    }
}

/** Website Feedback Moderation (/api/v1/manage/website-feedback/). */
@Composable
fun AdminWebsiteFeedbackScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/manage/website-feedback/?page_size=100") }
    DataScreenScaffold("Website Feedback", "Moderate public reviews", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No website feedback yet.")
        list.forEach { f ->
            val id = f.str("id")
            val approved = f.bool("is_approved", f.bool("is_public", false))
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(f.str("name", "Visitor"), style = MaterialTheme.typography.titleSmall)
                    StatusPill(if (approved) "Approved" else "Hidden", if (approved) StatusTone.SUCCESS else StatusTone.WARNING)
                }
                Text(f.str("message").ifBlank { f.str("comments") }, style = MaterialTheme.typography.bodySmall)
                Row {
                    TextButton(onClick = {
                        scope.launch {
                            runCatching { api.patchObject("/api/v1/manage/website-feedback/$id/", buildJsonObject { put("is_approved", !approved) }) }
                            state.reload()
                        }
                    }) { Text(if (approved) "Hide" else "Approve") }
                    TextButton(onClick = {
                        scope.launch {
                            runCatching { api.delete("/api/v1/manage/website-feedback/$id/") }
                            state.reload()
                        }
                    }) { Text("Delete", color = MaterialTheme.colorScheme.error) }
                }
            }
        }
    }
}

/** Admin MFA (TOTP) Status & Setup (/api/v1/auth/admin-mfa/) + Alert Preferences. */
@Composable
fun AdminMfaSecurityScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getObject("/api/v1/auth/admin-mfa/") }
    val prefsState = rememberAsyncData { runCatching { api.getObject("/api/v1/auth/notification-preferences/") }.getOrNull() }
    var code by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Admin 2FA / MFA", "Authenticator app & alert channel", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val mfa = state.data
        val enabled = mfa?.bool("enabled") == true
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }
        if (mfa != null) {
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("Authenticator 2FA", style = MaterialTheme.typography.titleMedium)
                    StatusPill(if (enabled) "Enabled" else "Not Set", if (enabled) StatusTone.SUCCESS else StatusTone.WARNING)
                }
                Spacer(Modifier.height(6.dp))
                mfa.str("secret").takeIf { it.isNotBlank() }?.let { InfoRow("Secret Key", it) }
                mfa.str("otpauth_url").takeIf { it.isNotBlank() }?.let {
                    Spacer(Modifier.height(8.dp))
                    QrCodeImage(it, size = 150.dp)
                }
                Spacer(Modifier.height(8.dp))
                LabeledTextField("6-digit Authenticator Code", code, { code = it.filter(Char::isDigit).take(6) })
                Spacer(Modifier.height(8.dp))
                PrimaryButton(if (enabled) "Verify / Refresh MFA" else "Enable MFA", onClick = {
                    scope.launch {
                        runCatching { api.postObject("/api/v1/auth/admin-mfa/", buildJsonObject { put("code", code.trim()) }) }
                            .onSuccess { msg = "MFA updated!"; code = ""; state.reload() }
                            .onFailure { err = it.message }
                    }
                })
                if (enabled) {
                    TextButton(onClick = {
                        scope.launch {
                            runCatching { api.delete("/api/v1/auth/admin-mfa/") }
                                .onSuccess { msg = "MFA disabled."; state.reload() }
                                .onFailure { err = it.message }
                        }
                    }) { Text("Disable MFA", color = MaterialTheme.colorScheme.error) }
                }
            }
        }
        prefsState.data?.let { p ->
            val currentChannel = p.str("family_alert_channel", "email")
            OshitechCard {
                Text("Family Alert Channel", style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(6.dp))
                FilterChipRow(
                    listOf("email" to "Email", "sms" to "SMS", "both" to "Both"),
                    currentChannel,
                    { ch ->
                        scope.launch {
                            runCatching { api.patchObject("/api/v1/auth/notification-preferences/", buildJsonObject { put("family_alert_channel", ch) }) }
                                .onSuccess { msg = "Alert preference saved: $ch"; prefsState.reload() }
                        }
                    }
                )
            }
        }
    }
}
