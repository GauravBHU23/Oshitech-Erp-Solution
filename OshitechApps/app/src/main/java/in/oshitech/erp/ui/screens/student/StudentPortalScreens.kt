package `in`.oshitech.erp.ui.screens.student

import android.content.Intent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Assignment
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material.icons.automirrored.filled.MenuBook
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import `in`.oshitech.erp.BuildConfig
import `in`.oshitech.erp.core.auth.AuthUser
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.core.util.PrintHelper
import `in`.oshitech.erp.ui.components.*
import `in`.oshitech.erp.ui.theme.BrandColors
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

@Composable
fun StudentHomeScreen(
    user: AuthUser,
    api: ApiClient,
    darkTheme: Boolean,
    onToggleTheme: () -> Unit,
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit
) {
    val state = rememberAsyncData {
        coroutineScope {
            val idCards = async { runCatching { api.getAllPages("/api/v1/id-cards/?page_size=10") }.getOrDefault(emptyList()) }
            val homework = async { runCatching { api.getAllPages("/api/v1/homework/?page_size=100") }.getOrDefault(emptyList()) }
            val exams = async { runCatching { api.getAllPages("/api/v1/exams/exams/?page_size=50") }.getOrDefault(emptyList()) }
            val admits = async { runCatching { api.getAllPages("/api/v1/exams/admit-cards/?page_size=50") }.getOrDefault(emptyList()) }
            val results = async { runCatching { api.getAllPages("/api/v1/exams/results/?page_size=200") }.getOrDefault(emptyList()) }
            val notif = async { runCatching { api.getObject("/api/v1/notifications/") }.getOrNull() }
            listOf(
                idCards.await().size,
                homework.await().size,
                exams.await().count { it.str("status") != "completed" },
                admits.await().size,
                results.await().size,
                notif.await()?.int("unread_count") ?: 0
            )
        }
    }
    val counts = state.data ?: List(6) { -1 }
    val showVal: (Int) -> String = { if (it < 0) "—" else it.toString() }

    val quickLinks = listOf(
        Triple("student/attendance", "My Attendance", Icons.Filled.CheckCircle),
        Triple("student/timetable", "Timetable", Icons.Filled.CalendarMonth),
        Triple("student/homework", "Homework", Icons.AutoMirrored.Filled.MenuBook),
        Triple("student/fees", "My Fees", Icons.Filled.Payments),
        Triple("student/exams", "Exams", Icons.AutoMirrored.Filled.Assignment),
        Triple("student/admit-cards", "Admit Cards", Icons.Filled.Badge),
        Triple("student/results", "My Results", Icons.Filled.EmojiEvents),
        Triple("student/report-card", "Report Card", Icons.Filled.Assessment),
        Triple("student/id-card", "My ID Card", Icons.Filled.QrCode2),
        Triple("student/leave", "Leave Apply", Icons.Filled.EventBusy),
        Triple("student/notices", "Notice Board", Icons.Filled.Campaign),
        Triple("student/library", "Library", Icons.Filled.LocalLibrary),
        Triple("student/rate-teachers", "Rate Teachers", Icons.Filled.StarRate),
        Triple("notifications", "Notifications", Icons.Filled.Notifications),
    )

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        GradientHeroHeader(
            title = "Hi, ${user.firstName.ifBlank { "Student" }}",
            subtitle = "Student Dashboard",
            badgeIcon = Icons.Filled.School,
            darkTheme = darkTheme,
            actions = {
                HeaderIconButton(Icons.Filled.Notifications, "Notifications", { onNavigate("notifications") }, badgeCount = counts[5].coerceAtLeast(0))
                ThemeToggleButton(darkTheme, onToggleTheme)
                HeaderIconButton(Icons.Filled.Person, "Profile", { onNavigate("profile") })
                HeaderIconButton(Icons.AutoMirrored.Filled.Logout, "Logout", onLogout)
            }
        )
        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item {
                TwoColumnGrid(
                    items = listOf(
                        Triple(Icons.Filled.QrCode2, "My ID Card", showVal(counts[0])) to StatusTone.INFO,
                        Triple(Icons.AutoMirrored.Filled.MenuBook, "Homework", showVal(counts[1])) to StatusTone.INFO,
                        Triple(Icons.Filled.HourglassBottom, "Upcoming Exams", showVal(counts[2])) to StatusTone.WARNING,
                        Triple(Icons.Filled.EmojiEvents, "My Results", showVal(counts[4])) to StatusTone.SUCCESS,
                    )
                ) { (info, tone), mod ->
                    StatTile(icon = info.first, label = info.second, value = info.third, accent = tone, modifier = mod)
                }
            }
            item {
                SectionLabel("Quick Access")
                val palette = listOf(
                    BrandColors.PortalEmerald, BrandColors.PortalBlue, BrandColors.PortalViolet,
                    BrandColors.PortalAmber, BrandColors.PortalRose, BrandColors.PortalTeal,
                    BrandColors.PortalIndigo, BrandColors.PortalCyan
                )
                TwoColumnGrid(items = quickLinks.mapIndexed { idx, item -> idx to item }) { (idx, entry), mod ->
                    val (route, label, icon) = entry
                    QuickActionTile(
                        icon = icon,
                        label = label,
                        tintColor = palette[idx % palette.size],
                        modifier = mod,
                        onClick = { onNavigate(route) }
                    )
                }
            }
            item { Spacer(Modifier.navigationBarsPadding().height(16.dp)) }
        }
    }
}

@Composable
fun StudentAttendanceScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val state = rememberAsyncData {
        coroutineScope {
            val summary = async { runCatching { api.getArray("/api/v1/attendance/summary/") }.getOrDefault(kotlinx.serialization.json.JsonArray(emptyList())) }
            val rows = async { api.getAllPages("/api/v1/attendance/?page_size=200") }
            summary.await().mapNotNull { it as? JsonObject }.firstOrNull() to rows.await()
        }
    }
    DataScreenScaffold("My Attendance", "Daily records & summary", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val summary = state.data?.first
        val rows = state.data?.second.orEmpty()
        if (summary != null) {
            val pct = if (summary["percentage"] == null || summary["percentage"] is kotlinx.serialization.json.JsonNull) "—" else "${summary.dbl("percentage").toInt()}%"
            TwoColumnGrid(
                items = listOf(
                    Triple(Icons.Filled.PieChart, "Attendance %", pct) to StatusTone.INFO,
                    Triple(Icons.Filled.CheckCircle, "Present", summary.int("present").toString()) to StatusTone.SUCCESS,
                    Triple(Icons.Filled.Cancel, "Absent", summary.int("absent").toString()) to StatusTone.DANGER,
                    Triple(Icons.Filled.Schedule, "Late / Leave", "${summary.int("late")} / ${summary.int("leave")}") to StatusTone.WARNING,
                )
            ) { (info, tone), mod ->
                StatTile(icon = info.first, label = info.second, value = info.third, accent = tone, modifier = mod)
            }
        }
        SectionLabel("Daily History (${rows.size})")
        if (rows.isEmpty()) EmptyState("No attendance records yet.")
        rows.forEach { r ->
            val st = r.str("status")
            val tone = when (st) {
                "present" -> StatusTone.SUCCESS
                "absent" -> StatusTone.DANGER
                "late", "leave" -> StatusTone.WARNING
                else -> StatusTone.NEUTRAL
            }
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Column {
                        Text(FormatUtils.shortDate(r.str("date")), style = MaterialTheme.typography.titleSmall)
                        if (r.str("remarks").isNotBlank()) Text(r.str("remarks"), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    StatusPill(st, tone)
                }
            }
        }
    }
}

@Composable
fun StudentHomeworkScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val state = rememberAsyncData { api.getAllPages("/api/v1/homework/?page_size=100") }
    DataScreenScaffold("Homework", "Assigned class work & due dates", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No homework assigned yet.", Icons.AutoMirrored.Filled.MenuBook)
        list.forEach { hw ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(hw.str("title"), style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                    StatusPill(hw.str("subject_name").ifBlank { hw.str("subject") })
                }
                Spacer(Modifier.height(4.dp))
                Text("Assigned: ${FormatUtils.shortDate(hw.str("assigned_on"))} · Due: ${FormatUtils.shortDate(hw.str("due_date"))}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (hw.str("description").isNotBlank()) {
                    Spacer(Modifier.height(6.dp))
                    Text(hw.str("description"), style = MaterialTheme.typography.bodyMedium)
                }
            }
        }
    }
}

@Composable
fun TimetableScreen(api: ApiClient, darkTheme: Boolean, isTeacher: Boolean = false, onBack: () -> Unit) {
    val state = rememberAsyncData { api.getAllPages("/api/v1/timetable/?page_size=100") }
    val grouped = state.data.orEmpty().groupBy { it.str("day_name").ifBlank { "Day ${it.int("day")}" } }
    DataScreenScaffold(
        title = if (isTeacher) "Teaching Schedule" else "My Timetable",
        subtitle = "Weekly period-wise schedule",
        onBack = onBack,
        darkTheme = darkTheme,
        isLoading = state.loading,
        isRefreshing = state.refreshing,
        error = state.error,
        onRefresh = state.reload
    ) {
        if (grouped.isEmpty()) EmptyState("No timetable entries published yet.", Icons.Filled.CalendarMonth)
        grouped.forEach { (day, periods) ->
            SectionLabel(day)
            periods.sortedBy { it.int("period") }.forEach { p ->
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text("Period ${p.int("period")} · ${p.str("subject_name")}", style = MaterialTheme.typography.titleSmall)
                            Text(
                                if (isTeacher) p.str("classroom_name").ifBlank { "Room ${p.str("room")}" }
                                else p.str("teacher_name").ifBlank { "Teacher" },
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        Column(horizontalAlignment = Alignment.End) {
                            StatusPill("${p.str("start_time").take(5)}–${p.str("end_time").take(5)}")
                            if (p.str("room").isNotBlank()) Text("Rm ${p.str("room")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun StudentFeesScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val state = rememberAsyncData { api.getAllPages("/api/v1/fee-invoices/?page_size=100") }
    DataScreenScaffold("My Fees", "Invoices, dues & status", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data.orEmpty()
        val totalBalance = list.sumOf { it.dbl("balance") }
        OshitechCard {
            InfoRow("Total Invoices", list.size.toString())
            InfoRow("Total Pending Balance", FormatUtils.formatInr(totalBalance.toString()))
        }
        if (list.isEmpty()) EmptyState("No fee invoices generated yet.", Icons.Filled.Payments)
        list.forEach { inv ->
            val st = inv.str("status")
            val tone = when (st) {
                "paid" -> StatusTone.SUCCESS
                "overdue" -> StatusTone.DANGER
                "partial" -> StatusTone.WARNING
                else -> StatusTone.INFO
            }
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(inv.str("title"), style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                    StatusPill(st, tone)
                }
                Spacer(Modifier.height(6.dp))
                InfoRow("Invoice No", inv.str("invoice_no"))
                InfoRow("Amount", FormatUtils.formatInr(inv.str("amount")))
                if (inv.dbl("discount") > 0) InfoRow("Discount", FormatUtils.formatInr(inv.str("discount")))
                if (inv.dbl("fine") > 0) InfoRow("Fine", FormatUtils.formatInr(inv.str("fine")))
                InfoRow("Balance Due", FormatUtils.formatInr(inv.str("balance")))
                InfoRow("Due Date", FormatUtils.shortDate(inv.str("due_date")))
            }
        }
    }
}

@Composable
fun StudentExamsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val state = rememberAsyncData {
        coroutineScope {
            val exams = async { api.getAllPages("/api/v1/exams/exams/?page_size=50") }
            val schedules = async { api.getAllPages("/api/v1/exams/schedules/?page_size=100") }
            exams.await() to schedules.await()
        }
    }
    DataScreenScaffold("Exams & Schedule", "Upcoming & completed exams", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val exams = state.data?.first.orEmpty()
        val schedules = state.data?.second.orEmpty()
        if (exams.isEmpty()) EmptyState("No exams scheduled yet.")
        exams.forEach { ex ->
            val examId = ex.str("id")
            val examSched = schedules.filter { it.str("exam") == examId }
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(ex.str("name"), style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                    StatusPill(ex.str("status"), if (ex.bool("results_published")) StatusTone.SUCCESS else StatusTone.INFO)
                }
                Text("${FormatUtils.shortDate(ex.str("start_date"))} to ${FormatUtils.shortDate(ex.str("end_date"))}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (examSched.isNotEmpty()) {
                    HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))
                    examSched.forEach { sc ->
                        InfoRow("${FormatUtils.shortDate(sc.str("date"))} ${sc.str("start_time").take(5)}", "${sc.str("subject_name").ifBlank { "Subject" }} (${sc.str("venue")})")
                    }
                }
            }
        }
    }
}

@Composable
fun AdmitCardsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val context = LocalContext.current
    val state = rememberAsyncData { api.getAllPages("/api/v1/exams/admit-cards/?page_size=50") }
    DataScreenScaffold("Admit Cards", "Show QR code at exam center or print PDF", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No admit cards issued yet.", Icons.Filled.Badge)
        list.forEach { card ->
            val revoked = card.bool("is_revoked")
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(card.str("exam_name"), style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                    StatusPill(if (revoked) "Revoked" else "Active", if (revoked) StatusTone.DANGER else StatusTone.SUCCESS)
                }
                Spacer(Modifier.height(6.dp))
                InfoRow("Student", card.str("student_name"))
                InfoRow("Roll No", card.str("roll_no"))
                InfoRow("Dates", "${FormatUtils.shortDate(card.str("exam_start_date"))} – ${FormatUtils.shortDate(card.str("exam_end_date"))}")
                InfoRow("Verify Code", card.str("code"))
                if (!revoked && card.str("code").isNotBlank()) {
                    Spacer(Modifier.height(12.dp))
                    Box(modifier = Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                        QrCodeImage("${BuildConfig.WEB_BASE_URL}/verify/${card.str("code")}", size = 140.dp)
                    }
                    Spacer(Modifier.height(8.dp))
                    OutlinedButton(
                        modifier = Modifier.fillMaxWidth(),
                        onClick = {
                            val html = PrintHelper.admitCardHtml(
                                examName = card.str("exam_name"),
                                studentName = card.str("student_name"),
                                rollNo = card.str("roll_no"),
                                dates = "${FormatUtils.shortDate(card.str("exam_start_date"))} – ${FormatUtils.shortDate(card.str("exam_end_date"))}",
                                verifyCode = card.str("code")
                            )
                            PrintHelper.printHtml(context, "AdmitCard_${card.str("roll_no")}", html)
                        }
                    ) {
                        Icon(Icons.Filled.Print, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Print / Save PDF")
                    }
                }
            }
        }
    }
}

@Composable
fun StudentResultsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val state = rememberAsyncData { api.getAllPages("/api/v1/exams/results/?page_size=200") }
    val grouped = state.data.orEmpty().groupBy { it.str("exam_name").ifBlank { "Exam" } }
    DataScreenScaffold("My Results", "Published subject-wise marks", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        if (grouped.isEmpty()) EmptyState("No published results yet.", Icons.Filled.EmojiEvents)
        grouped.forEach { (examName, rows) ->
            OshitechCard {
                Text(examName, style = MaterialTheme.typography.titleMedium)
                HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))
                rows.forEach { r ->
                    val score = if (r.bool("is_absent")) "ABSENT" else "${r.str("marks_obtained", "—")} / ${r.int("max_marks")}"
                    InfoRow(r.str("subject_name"), score)
                }
            }
        }
    }
}

@Composable
fun StudentReportCardScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val context = LocalContext.current
    val state = rememberAsyncData { api.getAllPages("/api/v1/exams/results/?page_size=200") }
    val grouped = state.data.orEmpty().groupBy { it.str("exam_name").ifBlank { "Exam" } }

    DataScreenScaffold("My Report Card", "Totals, percentage, grade & share", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        if (grouped.isEmpty()) EmptyState("No report cards available yet.", Icons.Filled.Assessment)
        grouped.forEach { (examName, rows) ->
            val maxTotal = rows.sumOf { it.dbl("max_marks") }
            val gotTotal = rows.sumOf { if (it.bool("is_absent")) 0.0 else it.dbl("marks_obtained") }
            val pct = if (maxTotal > 0) (gotTotal / maxTotal) * 100.0 else 0.0
            val grade = FormatUtils.gradeFor(pct)
            val passed = rows.none { it.bool("is_absent") || it.dbl("marks_obtained") < it.dbl("pass_marks") }

            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(examName, style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                    StatusPill(if (passed) "PASS · $grade" else "NEEDS IMPROVEMENT", if (passed) StatusTone.SUCCESS else StatusTone.DANGER)
                }
                Spacer(Modifier.height(8.dp))
                InfoRow("Total Marks", "${"%.1f".format(gotTotal)} / ${"%.0f".format(maxTotal)}")
                InfoRow("Percentage", "${"%.2f".format(pct)}%")
                InfoRow("Grade", grade)
                HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))
                rows.forEach { r ->
                    InfoRow(
                        r.str("subject_name"),
                        if (r.bool("is_absent")) "ABSENT" else "${r.str("marks_obtained")} / ${r.int("max_marks")}"
                    )
                }
                Spacer(Modifier.height(10.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(
                        onClick = {
                            val summary = buildString {
                                appendLine("Oshitech ERP Report Card — $examName")
                                appendLine("Total: ${"%.1f".format(gotTotal)}/${"%.0f".format(maxTotal)} (${"%.2f".format(pct)}%) · Grade $grade")
                                rows.forEach { r ->
                                    appendLine("• ${r.str("subject_name")}: ${if (r.bool("is_absent")) "ABSENT" else "${r.str("marks_obtained")}/${r.int("max_marks")}"}")
                                }
                            }
                            context.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).apply {
                                type = "text/plain"
                                putExtra(Intent.EXTRA_TEXT, summary)
                            }, "Share Report Card"))
                        },
                        modifier = Modifier.weight(1f)
                    ) {
                        Icon(Icons.Filled.Share, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Share")
                    }
                    Button(
                        onClick = {
                            val htmlRows = rows.map { r ->
                                val score = if (r.bool("is_absent")) "ABSENT" else "${r.str("marks_obtained")} / ${r.int("max_marks")}"
                                val ok = !r.bool("is_absent") && r.dbl("marks_obtained") >= r.dbl("pass_marks")
                                Triple(r.str("subject_name"), score, if (ok) "PASS" else "FAIL")
                            }
                            val html = PrintHelper.reportCardHtml(
                                examName = examName,
                                rows = htmlRows,
                                totalGot = "%.1f".format(gotTotal),
                                totalMax = "%.0f".format(maxTotal),
                                percentage = "%.2f".format(pct),
                                grade = grade,
                                status = if (passed) "PASS" else "FAIL"
                            )
                            PrintHelper.printHtml(context, "ReportCard_${examName.replace(" ", "_")}", html)
                        },
                        modifier = Modifier.weight(1f)
                    ) {
                        Icon(Icons.Filled.Print, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("PDF / Print")
                    }
                }
            }
        }
    }
}

@Composable
fun IdCardsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val context = LocalContext.current
    val state = rememberAsyncData { api.getAllPages("/api/v1/id-cards/?page_size=20") }
    DataScreenScaffold("My ID Card", "Digital identity with QR verification", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No ID card issued yet.", Icons.Filled.QrCode2)
        list.forEach { card ->
            val valid = card.bool("is_valid") && !card.bool("is_revoked")
            OshitechCard {
                Column(modifier = Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(card.str("school_name", "Oshitech ERP"), style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
                    Spacer(Modifier.height(10.dp))
                    val photo = card.str("holder_photo").takeIf { it.isNotBlank() }?.let { api.absoluteUrl(it) }
                    if (photo != null) {
                        AsyncImage(
                            model = photo,
                            contentDescription = "Holder photo",
                            contentScale = ContentScale.Crop,
                            modifier = Modifier.size(84.dp).clip(CircleShape)
                        )
                    } else {
                        Box(modifier = Modifier.size(84.dp).clip(CircleShape).background(MaterialTheme.colorScheme.primaryContainer), contentAlignment = Alignment.Center) {
                            Icon(Icons.Filled.Person, contentDescription = null, modifier = Modifier.size(44.dp), tint = MaterialTheme.colorScheme.primary)
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                    Text(card.str("holder_name"), style = MaterialTheme.typography.titleLarge)
                    Spacer(Modifier.height(4.dp))
                    StatusPill(if (valid) "Valid ID Card" else "Revoked", if (valid) StatusTone.SUCCESS else StatusTone.DANGER)
                    Spacer(Modifier.height(10.dp))
                    InfoRow("Reference No", card.str("reference_no"))
                    InfoRow("Issued On", FormatUtils.shortDate(card.str("issued_on")))
                    InfoRow("Valid Until", FormatUtils.shortDate(card.str("valid_until")))
                    InfoRow("Verification Code", card.str("code"))
                    if (valid && card.str("code").isNotBlank()) {
                        Spacer(Modifier.height(12.dp))
                        QrCodeImage("${BuildConfig.WEB_BASE_URL}/verify-id/${card.str("code")}", size = 150.dp)
                        Spacer(Modifier.height(10.dp))
                        OutlinedButton(
                            modifier = Modifier.fillMaxWidth(),
                            onClick = {
                                val html = PrintHelper.idCardHtml(
                                    schoolName = card.str("school_name", "Oshitech ERP"),
                                    holderName = card.str("holder_name"),
                                    referenceNo = card.str("reference_no"),
                                    issuedOn = FormatUtils.shortDate(card.str("issued_on")),
                                    validUntil = FormatUtils.shortDate(card.str("valid_until")),
                                    verifyCode = card.str("code")
                                )
                                PrintHelper.printHtml(context, "IDCard_${card.str("reference_no")}", html)
                            }
                        ) {
                            Icon(Icons.Filled.Print, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Print / Save PDF")
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun LeaveRequestsScreen(api: ApiClient, darkTheme: Boolean, canReview: Boolean = false, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/leave-requests/?page_size=50") }
    var fromDate by remember { mutableStateOf(FormatUtils.todayIso()) }
    var toDate by remember { mutableStateOf(FormatUtils.todayIso()) }
    var reason by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Leave Applications", "Apply & track approval status", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        OshitechCard {
            Text("Apply for Leave", style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(10.dp))
            LabeledTextField("From Date (YYYY-MM-DD)", fromDate, { fromDate = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("To Date (YYYY-MM-DD)", toDate, { toDate = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Reason", reason, { reason = it }, singleLine = false)
            msg?.let { Spacer(Modifier.height(8.dp)); SuccessBanner(it) }
            err?.let { Spacer(Modifier.height(8.dp)); ErrorBanner(it) }
            Spacer(Modifier.height(10.dp))
            PrimaryButton("Submit Leave Request", loading = busy, onClick = {
                if (!FormatUtils.isValidIsoDate(fromDate) || !FormatUtils.isValidIsoDate(toDate)) {
                    err = "Enter valid dates in YYYY-MM-DD format."
                    return@PrimaryButton
                }
                busy = true; err = null; msg = null
                scope.launch {
                    try {
                        api.postObject("/api/v1/leave-requests/", buildJsonObject {
                            put("from_date", fromDate.trim())
                            put("to_date", toDate.trim())
                            put("reason", reason.trim())
                        })
                        reason = ""
                        msg = "Leave request submitted."
                        state.reload()
                    } catch (e: Exception) {
                        err = e.message
                    } finally {
                        busy = false
                    }
                }
            })
        }
        SectionLabel("My Requests")
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No leave requests yet.")
        list.forEach { lr ->
            val st = lr.str("status")
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("${FormatUtils.shortDate(lr.str("from_date"))} → ${FormatUtils.shortDate(lr.str("to_date"))}", style = MaterialTheme.typography.titleSmall)
                    StatusPill(st, when (st) { "approved" -> StatusTone.SUCCESS; "rejected" -> StatusTone.DANGER; else -> StatusTone.WARNING })
                }
                if (lr.str("reason").isNotBlank()) {
                    Spacer(Modifier.height(4.dp))
                    Text(lr.str("reason"), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                if (canReview && st == "pending") {
                    Spacer(Modifier.height(6.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(onClick = {
                            scope.launch {
                                runCatching {
                                    api.postObject("/api/v1/leave-requests/${lr.str("id")}/approve/", buildJsonObject { put("review_note", "Approved") })
                                }.onSuccess { msg = "Leave approved."; state.reload() }.onFailure { err = it.message }
                            }
                        }) { Text("Approve") }
                        OutlinedButton(onClick = {
                            scope.launch {
                                runCatching {
                                    api.postObject("/api/v1/leave-requests/${lr.str("id")}/reject/", buildJsonObject { put("review_note", "Rejected") })
                                }.onSuccess { msg = "Leave rejected."; state.reload() }.onFailure { err = it.message }
                            }
                        }) { Text("Reject", color = MaterialTheme.colorScheme.error) }
                    }
                }
            }
        }
    }
}

@Composable
fun NoticesScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val state = rememberAsyncData { api.getAllPages("/api/v1/notices/?page_size=50") }
    DataScreenScaffold("Notice Board", "Announcements, events & holidays", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val list = state.data.orEmpty()
        if (list.isEmpty()) EmptyState("No notices published right now.", Icons.Filled.Campaign)
        list.forEach { n ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(n.str("title"), style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                    Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        if (n.bool("is_pinned")) StatusPill("Pinned", StatusTone.WARNING)
                        StatusPill(n.str("category", "notice"))
                    }
                }
                Spacer(Modifier.height(4.dp))
                Text(FormatUtils.shortDate(n.str("publish_on")), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(6.dp))
                Text(n.str("body"), style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}

@Composable
fun LibraryBrowseScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val state = rememberAsyncData {
        coroutineScope {
            val books = async { api.getAllPages("/api/v1/library-books/?page_size=200") }
            val loans = async { api.getAllPages("/api/v1/library-loans/?page_size=200") }
            books.await() to loans.await()
        }
    }
    var tab by remember { mutableStateOf("loans") }
    DataScreenScaffold("Library", "Issued books & catalog", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        FilterChipRow(listOf("loans" to "My Loans", "books" to "Catalog"), tab, { tab = it })
        if (tab == "loans") {
            val loans = state.data?.second.orEmpty()
            if (loans.isEmpty()) EmptyState("No library loans found.")
            loans.forEach { l ->
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(l.str("book_title"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                        StatusPill(if (l.bool("is_open")) "Issued" else "Returned", if (l.bool("is_open")) StatusTone.WARNING else StatusTone.SUCCESS)
                    }
                    InfoRow("Issued", FormatUtils.shortDate(l.str("issued_on")))
                    InfoRow("Due", FormatUtils.shortDate(l.str("due_on")))
                    if (l.dbl("fine_amount") > 0) InfoRow("Fine", FormatUtils.formatInr(l.str("fine_amount")))
                }
            }
        } else {
            val books = state.data?.first.orEmpty()
            if (books.isEmpty()) EmptyState("No books in library catalog.")
            books.forEach { b ->
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(b.str("title"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                        StatusPill("${b.int("available_copies")}/${b.int("total_copies")} avail", if (b.int("available_copies") > 0) StatusTone.SUCCESS else StatusTone.DANGER)
                    }
                    Text("${b.str("author")} · ${b.str("category")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

@Composable
fun StudentRateTeachersScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        api.getArray("/api/v1/teachers/my-ratings/").mapNotNull { it as? JsonObject }
    }
    var selectedTeacher by remember { mutableStateOf<JsonObject?>(null) }
    var rating by remember { mutableIntStateOf(5) }
    var feedback by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Rate Teachers", "Share constructive feedback", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        message?.let { SuccessBanner(it) }
        val teachers = state.data.orEmpty()
        if (teachers.isEmpty()) EmptyState("No assigned teachers found to rate.")
        teachers.forEach { t ->
            OshitechCard(onClick = {
                selectedTeacher = t
                rating = t.int("rating", 5).coerceIn(1, 5)
                feedback = t.str("feedback")
            }) {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(t.str("name"), style = MaterialTheme.typography.titleMedium)
                        val subs = t.arr("subjects").joinToString(", ") { it.str("subject") }
                        if (subs.isNotBlank()) Text(subs, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    val cur = t.int("rating")
                    StatusPill(if (cur > 0) "★ $cur/5" else "Rate now", if (cur > 0) StatusTone.SUCCESS else StatusTone.INFO)
                }
            }
        }
    }

    selectedTeacher?.let { t ->
        AlertDialog(
            onDismissRequest = { selectedTeacher = null },
            title = { Text("Rate ${t.str("name")}") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Row(horizontalArrangement = Arrangement.Center, modifier = Modifier.fillMaxWidth()) {
                        (1..5).forEach { star ->
                            Icon(
                                if (star <= rating) Icons.Filled.Star else Icons.Filled.StarOutline,
                                contentDescription = "$star star",
                                tint = BrandColors.Gold,
                                modifier = Modifier.size(36.dp).clickable { rating = star }
                            )
                        }
                    }
                    LabeledTextField("Feedback (optional)", feedback, { feedback = it }, singleLine = false)
                }
            },
            confirmButton = {
                Button(enabled = !busy, onClick = {
                    busy = true
                    scope.launch {
                        runCatching {
                            api.postObject("/api/v1/teachers/my-ratings/", buildJsonObject {
                                put("teacher_id", t.str("id"))
                                put("rating", rating)
                                put("feedback", feedback.trim())
                            })
                        }.onSuccess {
                            message = "Rating saved for ${t.str("name")}."
                            selectedTeacher = null
                            state.reload()
                        }
                        busy = false
                    }
                }) { Text("Submit") }
            },
            dismissButton = { TextButton(onClick = { selectedTeacher = null }) { Text("Cancel") } }
        )
    }
}
