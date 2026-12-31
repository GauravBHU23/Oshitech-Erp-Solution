package `in`.oshitech.erp.ui.screens.parent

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
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

@Composable
fun ParentDashboardScreen(
    user: AuthUser,
    api: ApiClient,
    darkTheme: Boolean,
    onToggleTheme: () -> Unit,
    onNavigate: (String) -> Unit,
    onOpenWebView: (title: String, url: String) -> Unit,
    onLogout: () -> Unit
) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getObject("/api/v1/parent-portal/") }
    val children = state.data?.arr("children").orEmpty()
    var selectedIdx by remember { mutableIntStateOf(0) }
    var payError by remember { mutableStateOf<String?>(null) }
    val active = children.getOrNull(selectedIdx.coerceAtMost((children.size - 1).coerceAtLeast(0)))

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        GradientHeroHeader(
            title = "Family Overview",
            subtitle = "Hi, ${user.firstName.ifBlank { "Parent" }} · Track children's progress",
            badgeIcon = Icons.Filled.People,
            darkTheme = darkTheme,
            actions = {
                HeaderIconButton(Icons.Filled.Notifications, "Notifications", { onNavigate("notifications") })
                ThemeToggleButton(darkTheme, onToggleTheme)
                HeaderIconButton(Icons.Filled.Person, "Profile", { onNavigate("profile") })
                HeaderIconButton(Icons.Filled.Logout, "Logout", onLogout)
            }
        )

        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item {
                val pPalette = listOf(
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalCyan,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalAmber,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalViolet,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalEmerald
                )
                TwoColumnGrid(
                    items = listOf(
                        Triple("parent/id-cards", "ID Cards", Icons.Filled.QrCode2),
                        Triple("parent/admit-cards", "Admit Cards", Icons.Filled.Badge),
                        Triple("parent/communication", "Communication", Icons.Filled.Forum),
                        Triple("parent/appointments", "Appointments", Icons.Filled.Event),
                    ).mapIndexed { idx, item -> idx to item }
                ) { (idx, entry), mod ->
                    val (route, label, icon) = entry
                    QuickActionTile(icon = icon, label = label, tintColor = pPalette[idx % pPalette.size], modifier = mod, onClick = { onNavigate(route) })
                }
            }

            if (state.loading) {
                item { Box(Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator() } }
            } else if (state.error != null) {
                item { ErrorBanner(state.error, onRetry = state.reload) }
            } else if (active == null) {
                item { EmptyState("No children are linked to this account yet. Contact your school admin.", Icons.Filled.FamilyRestroom) }
            } else {
                if (children.size > 1) {
                    item {
                        FilterChipRow(
                            options = children.mapIndexed { idx, c -> idx.toString() to c.str("name") },
                            selectedKey = selectedIdx.toString(),
                            onSelect = { selectedIdx = it.toIntOrNull() ?: 0 }
                        )
                    }
                }
                item {
                    val att = active.obj("attendance")
                    val fees = active.obj("fees")
                    OshitechCard {
                        Text(active.str("name"), style = MaterialTheme.typography.titleLarge)
                        Text(active.str("school_name"), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Spacer(Modifier.height(6.dp))
                        Text(
                            "Class ${active.str("class_level")} ${active.str("classroom")} · Roll ${active.str("roll_no", "—")} · Adm ${active.str("admission_no")}",
                            style = MaterialTheme.typography.labelMedium
                        )
                    }
                    Spacer(Modifier.height(10.dp))
                    TwoColumnGrid(
                        items = listOf(
                            Triple(Icons.Filled.CheckCircle, "Attendance (30d)", att?.let { if (it["percentage"] == null || it["percentage"] is kotlinx.serialization.json.JsonNull) "—" else "${it.dbl("percentage").toInt()}%" } ?: "—") to StatusTone.INFO,
                            Triple(Icons.Filled.Paid, "Fees Paid", FormatUtils.formatInr(fees?.str("paid"))) to StatusTone.SUCCESS,
                            Triple(Icons.Filled.PendingActions, "Fee Balance", FormatUtils.formatInr(fees?.str("balance"))) to StatusTone.WARNING,
                            Triple(Icons.Filled.MenuBook, "Homework", active.arr("homework").size.toString()) to StatusTone.INFO,
                        )
                    ) { (info, tone), mod ->
                        StatTile(icon = info.first, label = info.second, value = info.third, accent = tone, modifier = mod)
                    }
                }

                item {
                    SectionLabel("Recent Attendance")
                    OshitechCard {
                        val hist = active.arr("attendance_history").take(7)
                        if (hist.isEmpty()) Text("No attendance records yet.", style = MaterialTheme.typography.bodySmall)
                        hist.forEach { row ->
                            val code = row.str("status_code")
                            Row(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text(FormatUtils.shortDate(row.str("date")), style = MaterialTheme.typography.bodySmall)
                                StatusPill(row.str("status"), when (code) { "present" -> StatusTone.SUCCESS; "absent" -> StatusTone.DANGER; else -> StatusTone.WARNING })
                            }
                        }
                    }
                }

                item {
                    SectionLabel("Fees & Invoices")
                    payError?.let { ErrorBanner(it); Spacer(Modifier.height(6.dp)) }
                    val onlineEnabled = active.obj("fees")?.bool("online_payment_enabled") == true
                    val invs = active.obj("fees")?.arr("invoices").orEmpty()
                    if (invs.isEmpty()) EmptyState("No fee invoices yet.")
                    invs.forEach { inv ->
                        val invStatus = inv.str("status")
                        val balanceVal = inv.dbl("balance")
                        OshitechCard {
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text(inv.str("title"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                                StatusPill(invStatus, when (invStatus) { "paid" -> StatusTone.SUCCESS; "overdue" -> StatusTone.DANGER; else -> StatusTone.WARNING })
                            }
                            Text("${FormatUtils.formatInr(inv.str("paid"))} paid of ${FormatUtils.formatInr(inv.str("amount"))} · Due ${FormatUtils.shortDate(inv.str("due_date"))}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            if (onlineEnabled && balanceVal > 0 && invStatus != "paid") {
                                Spacer(Modifier.height(6.dp))
                                Button(onClick = {
                                    payError = null
                                    scope.launch {
                                        runCatching {
                                            api.postObject("/api/v1/fee-invoices/${inv.str("id")}/checkout/", buildJsonObject {})
                                        }.onSuccess { res ->
                                            val payUrl = res.str("redirect_url").ifBlank { res.str("payment_url") }.ifBlank { res.str("checkout_url") }
                                            if (payUrl.startsWith("https://")) {
                                                onOpenWebView("Fee Payment", payUrl)
                                            } else {
                                                payError = res.str("detail").ifBlank { "Checkout created (${res.str("status")})." }
                                            }
                                        }.onFailure { payError = it.message }
                                    }
                                }) { Text("Pay Online (${FormatUtils.formatInr(inv.str("balance"))})") }
                            }
                        }
                        Spacer(Modifier.height(8.dp))
                    }
                }

                item {
                    SectionLabel("Homework & Results")
                    val hwList = active.arr("homework").take(5)
                    val results = active.arr("results").take(8)
                    OshitechCard {
                        Text("Homework (${hwList.size})", style = MaterialTheme.typography.titleSmall)
                        Spacer(Modifier.height(4.dp))
                        if (hwList.isEmpty()) Text("No homework assigned.", style = MaterialTheme.typography.bodySmall)
                        hwList.forEach { hw ->
                            InfoRow(hw.str("subject"), "${hw.str("title")} (Due ${FormatUtils.shortDate(hw.str("due_date"))})")
                        }
                        HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))
                        Text("Recent Results (${results.size})", style = MaterialTheme.typography.titleSmall)
                        if (results.isEmpty()) Text("No results published yet.", style = MaterialTheme.typography.bodySmall)
                        results.forEach { r ->
                            InfoRow("${r.str("subject")} (${r.str("exam")})", if (r.bool("absent")) "ABSENT" else "${r.str("marks")}/${r.int("max_marks")}")
                        }
                    }
                }
            }
            item { Spacer(Modifier.navigationBarsPadding().height(16.dp)) }
        }
    }
}

@Composable
fun CommunicationHubScreen(api: ApiClient, darkTheme: Boolean, canSend: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getObject("/api/v1/communication/") }
    val items = state.data?.arr("items").orEmpty()

    var title by remember { mutableStateOf("") }
    var body by remember { mutableStateOf("") }
    var audience by remember { mutableStateOf("parents") }
    var sendEmail by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold(
        title = "Communication Hub",
        subtitle = "${state.data?.int("unread_count") ?: 0} unread messages",
        onBack = onBack,
        darkTheme = darkTheme,
        isLoading = state.loading,
        isRefreshing = state.refreshing,
        error = state.error,
        onRefresh = state.reload
    ) {
        if (canSend) {
            OshitechCard {
                Text("Send Message", style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(8.dp))
                FilterChipRow(
                    listOf("parents" to "Parents", "teachers" to "Teachers", "all" to "Everyone"),
                    audience,
                    { audience = it }
                )
                Spacer(Modifier.height(8.dp))
                LabeledTextField("Title", title, { title = it })
                Spacer(Modifier.height(8.dp))
                LabeledTextField("Message", body, { body = it }, singleLine = false)
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text("Also send email", style = MaterialTheme.typography.bodySmall)
                    Switch(checked = sendEmail, onCheckedChange = { sendEmail = it })
                }
                msg?.let { SuccessBanner(it) }
                err?.let { ErrorBanner(it) }
                Spacer(Modifier.height(8.dp))
                PrimaryButton("Send Message", loading = busy, onClick = {
                    busy = true; msg = null; err = null
                    scope.launch {
                        try {
                            api.postObject("/api/v1/communication/", buildJsonObject {
                                put("title", title.trim())
                                put("body", body.trim())
                                put("audience", audience)
                                put("send_email", sendEmail)
                            })
                            title = ""; body = ""
                            msg = "Message sent."
                            state.reload()
                        } catch (e: Exception) {
                            err = e.message
                        } finally {
                            busy = false
                        }
                    }
                })
            }
        }
        SectionLabel("Messages (${items.size})")
        if (items.isEmpty()) EmptyState("No messages yet.", Icons.Filled.Forum)
        items.forEach { m ->
            val unread = !m.bool("is_read")
            OshitechCard(onClick = {
                if (unread) {
                    scope.launch {
                        runCatching { api.postObject("/api/v1/communication/${m.str("id")}/read/", buildJsonObject {}) }
                        state.reload()
                    }
                }
            }) {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(m.str("title"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    if (unread) StatusPill("Unread", StatusTone.INFO) else StatusPill(m.str("audience"), StatusTone.NEUTRAL)
                }
                Spacer(Modifier.height(4.dp))
                Text(m.str("body"), style = MaterialTheme.typography.bodyMedium)
                Spacer(Modifier.height(4.dp))
                Text("From ${m.str("sender_name")} · ${FormatUtils.shortDate(m.str("publish_at"))}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
fun ParentAppointmentsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        val teachers = runCatching { api.getArray("/api/v1/teachers/my-children-teachers/").mapNotNull { it as? JsonObject } }.getOrDefault(emptyList())
        val appts = runCatching { api.getAllPages("/api/v1/parent-teacher-appointments/?page_size=100") }.getOrDefault(emptyList())
        teachers to appts
    }
    var selectedTeacherId by remember { mutableStateOf("") }
    var date by remember { mutableStateOf(FormatUtils.todayIso()) }
    var mode by remember { mutableStateOf("in_person") }
    var note by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Teacher Appointments", "Book & manage PTM requests", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val teachers = state.data?.first.orEmpty()
        val appts = state.data?.second.orEmpty()
        OshitechCard {
            Text("Request Appointment", style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(8.dp))
            if (teachers.isNotEmpty()) {
                FilterChipRow(teachers.map { it.str("id") to it.str("name") }, selectedTeacherId, { selectedTeacherId = it })
            }
            Spacer(Modifier.height(8.dp))
            FilterChipRow(listOf("in_person" to "In Person", "phone" to "Phone", "online" to "Online"), mode, { mode = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Date (YYYY-MM-DD)", date, { date = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Note", note, { note = it })
            msg?.let { Spacer(Modifier.height(8.dp)); SuccessBanner(it) }
            err?.let { Spacer(Modifier.height(8.dp)); ErrorBanner(it) }
            Spacer(Modifier.height(10.dp))
            PrimaryButton("Book Appointment", loading = busy, onClick = {
                if (selectedTeacherId.isBlank() || !FormatUtils.isValidIsoDate(date)) {
                    err = "Select a teacher and valid date."
                    return@PrimaryButton
                }
                busy = true; msg = null; err = null
                scope.launch {
                    try {
                        api.postObject("/api/v1/parent-teacher-appointments/", buildJsonObject {
                            put("teacher", selectedTeacherId)
                            put("starts_at", "${date.trim()}T10:00:00Z")
                            put("ends_at", "${date.trim()}T10:30:00Z")
                            put("mode", mode)
                            put("note", note.trim())
                        })
                        note = ""
                        msg = "Appointment requested."
                        state.reload()
                    } catch (e: Exception) {
                        err = e.message
                    } finally {
                        busy = false
                    }
                }
            })
        }
        SectionLabel("My Appointments (${appts.size})")
        if (appts.isEmpty()) EmptyState("No appointments booked yet.")
        appts.forEach { a ->
            val st = a.str("status")
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(a.str("teacher_name"), style = MaterialTheme.typography.titleSmall)
                    StatusPill(st, when (st) { "confirmed", "approved" -> StatusTone.SUCCESS; "cancelled", "rejected" -> StatusTone.DANGER; else -> StatusTone.WARNING })
                }
                InfoRow("When", FormatUtils.shortDate(a.str("starts_at")))
                InfoRow("Mode", a.str("mode"))
                if (a.str("note").isNotBlank()) InfoRow("Note", a.str("note"))
                if (st == "pending" || st == "requested") {
                    TextButton(onClick = {
                        scope.launch {
                            runCatching {
                                api.patchObject("/api/v1/parent-teacher-appointments/${a.str("id")}/", buildJsonObject { put("status", "cancelled") })
                                state.reload()
                            }
                        }
                    }) { Text("Cancel Request", color = MaterialTheme.colorScheme.error) }
                }
            }
        }
    }
}
