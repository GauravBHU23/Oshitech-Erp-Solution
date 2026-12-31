package `in`.oshitech.erp.ui.screens.public_hub

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import `in`.oshitech.erp.BuildConfig
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

/** Normalized notice item matching PublicNoticeBoard.tsx on oshitech.in. */
data class BoardNoticeItem(
    val id: String,
    val title: String,
    val body: String,
    val category: String,
    val school: String,
    val publishOn: String,
    val eventDate: String = "",
    val endDate: String = "",
    val isPinned: Boolean = false,
    val attachmentUrl: String = "",
    val ctaKind: String = "", // "stre-register" | "student-register" | ""
    val ctaLabel: String = ""
)

/**
 * Parses GET /api/v1/public-notices/ response shape:
 * { "notices": [...], "stre": {...}|null, "stre_result": "..."|null, "stre_notices": [...] }
 * Matches frontend/src/components/PublicNoticeBoard.tsx 1:1.
 */
fun parsePublicNoticesBoard(payload: JsonObject?): List<BoardNoticeItem> {
    if (payload == null) return emptyList()
    val items = mutableListOf<BoardNoticeItem>()
    val today = FormatUtils.todayIso()

    payload.obj("stre")?.let { stre ->
        val examDate = FormatUtils.shortDate(stre.str("exam_date"))
        val note = stre.str("exam_date_note")
        val dateText = if (note.isNotBlank()) "$examDate ($note)" else examDate
        val lastDate = FormatUtils.shortDate(stre.str("last_date"))
        val feeVal = stre.str("fee").toDoubleOrNull() ?: 0.0
        val feeText = if (feeVal > 0.0) "Fee ${FormatUtils.formatInr(stre.str("fee"))}" else "Free"
        items += BoardNoticeItem(
            id = "stre-${stre.str("code")}",
            title = "STRE registration open",
            body = listOfNotNull(
                if (examDate.isNotBlank()) "Exam $dateText" else null,
                if (lastDate.isNotBlank()) "Last date $lastDate" else null,
                feeText
            ).joinToString(" · "),
            category = "stre",
            school = "STRE exam cell",
            publishOn = today,
            isPinned = true,
            ctaKind = "stre-register",
            ctaLabel = "Register now"
        )
    }

    payload.str("stre_result").takeIf { it.isNotBlank() }?.let { resultTitle ->
        items += BoardNoticeItem(
            id = "stre-result-$resultTitle",
            title = "STRE Result Declared: $resultTitle",
            body = "Results have been published. Verify your roll number in the STRE section.",
            category = "stre",
            school = "STRE exam cell",
            publishOn = today,
            isPinned = true,
            ctaKind = "stre-hub",
            ctaLabel = "Open STRE"
        )
    }

    payload.arr("stre_notices").forEach { n ->
        items += BoardNoticeItem(
            id = "stre-n-${n.str("id")}",
            title = n.str("title"),
            body = n.str("body"),
            category = "stre",
            school = "STRE exam cell",
            publishOn = n.str("publish_on"),
            isPinned = n.bool("is_pinned"),
            attachmentUrl = n.str("attachment_url")
        )
    }

    items += BoardNoticeItem(
        id = "applications-open",
        title = "Student & teacher applications are open",
        body = "Schools on Oshitech ERP are accepting applications. Search your school by name and apply; the school approves it.",
        category = "admission",
        school = "Oshitech ERP",
        publishOn = today,
        isPinned = false,
        ctaKind = "student-register",
        ctaLabel = "Apply now"
    )

    payload.arr("notices").forEach { n ->
        items += BoardNoticeItem(
            id = "school-${n.str("id")}",
            title = n.str("title"),
            body = n.str("body"),
            category = n.str("category", "notice"),
            school = n.str("school", "School"),
            publishOn = n.str("publish_on"),
            eventDate = n.str("event_date"),
            endDate = n.str("end_date"),
            isPinned = n.bool("is_pinned"),
            attachmentUrl = n.str("attachment_url")
        )
    }

    return items
}

private fun noticeTone(category: String): StatusTone = when (category.lowercase()) {
    "admission", "holiday" -> StatusTone.SUCCESS
    "stre", "exam" -> StatusTone.WARNING
    "circular" -> StatusTone.NEUTRAL
    else -> StatusTone.INFO
}

/** Pure native Public Notice Board + live platform overview, mentors & team. */
@Composable
fun PublicHubScreen(
    api: ApiClient,
    darkTheme: Boolean,
    onOpenStreRegister: () -> Unit = {},
    onOpenStreHub: () -> Unit = {},
    onOpenStudentRegister: () -> Unit = {},
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val state = rememberAsyncData {
        val overview = runCatching { api.getObject("/api/v1/public-overview/", authenticated = false) }.getOrNull()
        val noticesPayload = api.getObject("/api/v1/public-notices/", authenticated = false)
        val mentors = runCatching { api.getAllPages("/api/v1/mentors/", authenticated = false) }.getOrDefault(emptyList())
        val webTeam = runCatching { api.getAllPages("/api/v1/web-team/", authenticated = false) }.getOrDefault(emptyList())
        listOf(overview, noticesPayload, mentors, webTeam)
    }
    var selectedCategory by remember { mutableStateOf("all") }

    DataScreenScaffold(
        title = "Notice Board",
        subtitle = "School & STRE public notices",
        onBack = onBack,
        darkTheme = darkTheme,
        isLoading = state.loading,
        isRefreshing = state.refreshing,
        error = state.error,
        onRefresh = state.reload
    ) {
        val overview = state.data?.getOrNull(0) as? JsonObject
        val noticesPayload = state.data?.getOrNull(1) as? JsonObject
        val allNotices = remember(noticesPayload) { parsePublicNoticesBoard(noticesPayload) }
        val filteredNotices = remember(allNotices, selectedCategory) {
            when (selectedCategory) {
                "all" -> allNotices
                "school" -> allNotices.filter { it.category != "stre" && it.category != "admission" }
                else -> allNotices.filter { it.category.equals(selectedCategory, ignoreCase = true) }
            }
        }
        @Suppress("UNCHECKED_CAST")
        val mentors = (state.data?.getOrNull(2) as? List<JsonObject>).orEmpty()
        @Suppress("UNCHECKED_CAST")
        val webTeam = (state.data?.getOrNull(3) as? List<JsonObject>).orEmpty()

        val streCount = allNotices.count { it.category == "stre" }
        val schoolCount = allNotices.count { it.category != "stre" && it.category != "admission" }

        SectionLabel("All Notices (${allNotices.size})")
        FilterChipRow(
            options = listOf(
                "all" to "All (${allNotices.size})",
                "stre" to "STRE ($streCount)",
                "school" to "School ($schoolCount)",
                "admission" to "Admission",
                "holiday" to "Holiday",
                "exam" to "Exam",
                "event" to "Event",
                "circular" to "Circular"
            ),
            selectedKey = selectedCategory,
            onSelect = { selectedCategory = it }
        )

        if (filteredNotices.isEmpty()) {
            EmptyState("No notices found in this category.", Icons.Filled.Campaign)
        } else {
            filteredNotices.forEach { n ->
                OshitechCard {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.Top
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = if (n.isPinned) "Pinned · ${n.title}" else n.title,
                                style = MaterialTheme.typography.titleMedium
                            )
                        }
                        Spacer(Modifier.width(8.dp))
                        StatusPill(
                            text = if (n.category.equals("stre", true)) "STRE" else n.category.replaceFirstChar { it.uppercase() },
                            tone = noticeTone(n.category)
                        )
                    }
                    Spacer(Modifier.height(4.dp))
                    val meta = buildList {
                        if (n.school.isNotBlank()) add(n.school)
                        if (n.eventDate.isNotBlank()) {
                            val range = if (n.endDate.isNotBlank() && n.endDate != n.eventDate) {
                                "${FormatUtils.shortDate(n.eventDate)} – ${FormatUtils.shortDate(n.endDate)}"
                            } else FormatUtils.shortDate(n.eventDate)
                            add("On $range")
                        }
                        if (n.publishOn.isNotBlank()) add("Posted ${FormatUtils.shortDate(n.publishOn)}")
                    }.joinToString(" · ")
                    Text(meta, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    if (n.body.isNotBlank()) {
                        Spacer(Modifier.height(6.dp))
                        Text(n.body, style = MaterialTheme.typography.bodyMedium)
                    }
                    if (n.attachmentUrl.isNotBlank() || n.ctaKind.isNotBlank()) {
                        Spacer(Modifier.height(10.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            if (n.attachmentUrl.isNotBlank()) {
                                OutlinedButton(
                                    onClick = {
                                        val url = api.absoluteUrl(n.attachmentUrl)
                                        runCatching {
                                            context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                                        }
                                    }
                                ) {
                                    Icon(Icons.Filled.PictureAsPdf, contentDescription = null, modifier = Modifier.size(16.dp))
                                    Spacer(Modifier.width(6.dp))
                                    Text("View PDF")
                                }
                            }
                            if (n.ctaKind.isNotBlank()) {
                                Button(
                                    onClick = {
                                        when (n.ctaKind) {
                                            "stre-register" -> onOpenStreRegister()
                                            "stre-hub" -> onOpenStreHub()
                                            "student-register" -> onOpenStudentRegister()
                                        }
                                    }
                                ) {
                                    Text(n.ctaLabel.ifBlank { "Open" })
                                }
                            }
                        }
                    }
                }
            }
        }

        if (overview != null) {
            SectionLabel("Live Platform Overview")
            TwoColumnGrid(
                items = listOf(
                    Triple(Icons.Filled.Business, "Schools", overview.int("schools").toString()),
                    Triple(Icons.Filled.School, "Students", overview.int("students").toString()),
                    Triple(Icons.Filled.CastForEducation, "Teachers", overview.int("teachers").toString()),
                    Triple(Icons.Filled.EmojiEvents, "STRE Entries", overview.int("stre_registrations").toString()),
                )
            ) { (icon, label, value), mod ->
                StatTile(icon = icon, label = label, value = value, modifier = mod)
            }
        }

        if (mentors.isNotEmpty()) {
            SectionLabel("Mentors (${mentors.size})")
            mentors.forEach { m ->
                OshitechCard {
                    Text(m.str("name"), style = MaterialTheme.typography.titleSmall)
                    Text(m.str("role").ifBlank { m.str("designation") }, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }

        if (webTeam.isNotEmpty()) {
            SectionLabel("Team (${webTeam.size})")
            webTeam.forEach { w ->
                OshitechCard {
                    Text(w.str("name"), style = MaterialTheme.typography.titleSmall)
                    Text(w.str("role").ifBlank { w.str("designation") }, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

/** Pure native STRE Exam Hub: live info, registration CTA, check status, roll/QR verify & notices. */
@Composable
fun StrePublicPortalScreen(
    api: ApiClient,
    darkTheme: Boolean,
    onOpenStreRegister: () -> Unit = {},
    onOpenCheckStatus: () -> Unit = {},
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        val info = runCatching { api.getObject("/api/v1/stre/public/", authenticated = false) }.getOrNull()
        val notices = api.getAllPages("/api/v1/stre/notices/", authenticated = false)
        info to notices
    }

    var rollInput by remember { mutableStateOf("") }
    var verifyResult by remember { mutableStateOf<JsonObject?>(null) }
    var verifyError by remember { mutableStateOf<String?>(null) }
    var verifying by remember { mutableStateOf(false) }

    fun verifyRoll(raw: String) {
        val cleaned = raw.substringAfterLast("/").trim().uppercase()
        if (cleaned.isBlank()) return
        rollInput = cleaned
        verifying = true; verifyError = null; verifyResult = null
        scope.launch {
            try {
                verifyResult = api.getObject("/api/v1/stre/verify/${java.net.URLEncoder.encode(cleaned, "UTF-8")}/", authenticated = false)
            } catch (e: Exception) {
                verifyError = e.message ?: "Roll number not found."
            } finally {
                verifying = false
            }
        }
    }

    val qrLauncher = androidx.activity.compose.rememberLauncherForActivityResult(
        com.journeyapps.barcodescanner.ScanContract()
    ) { scanResult ->
        scanResult.contents?.takeIf { it.isNotBlank() }?.let(::verifyRoll)
    }

    DataScreenScaffold(
        title = "STRE Exam",
        subtitle = "Student Talent Recognition Exam",
        onBack = onBack,
        darkTheme = darkTheme,
        isLoading = state.loading,
        isRefreshing = state.refreshing,
        error = state.error,
        onRefresh = state.reload
    ) {
        val info = state.data?.first
        val exam = info?.obj("exam")
        if (exam != null) {
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(exam.str("title", "STRE Exam"), style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                    Spacer(Modifier.width(8.dp))
                    StatusPill("Open", StatusTone.SUCCESS)
                }
                Spacer(Modifier.height(8.dp))
                InfoRow("Exam Code", exam.str("code"))
                val dateNote = exam.str("exam_date_note")
                val dateDisplay = FormatUtils.shortDate(exam.str("exam_date")) + if (dateNote.isNotBlank()) " ($dateNote)" else ""
                InfoRow("Exam Date", dateDisplay)
                if (exam.str("exam_time").isNotBlank()) InfoRow("Exam Time", exam.str("exam_time"))
                InfoRow("Last Date", FormatUtils.shortDate(exam.str("last_date")))
                val feeVal = exam.str("fee").toDoubleOrNull() ?: 0.0
                InfoRow("Fee", if (feeVal > 0.0) FormatUtils.formatInr(exam.str("fee")) else "Free")
                if (exam.str("venue").isNotBlank()) InfoRow("Venue", exam.str("venue"))
                if (exam.str("instructions").isNotBlank()) {
                    Spacer(Modifier.height(8.dp))
                    Text(exam.str("instructions"), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Spacer(Modifier.height(12.dp))
                PrimaryButton("Register for STRE Exam", onClick = onOpenStreRegister)
            }
        } else {
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("STRE Registration", style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                    StatusPill("Closed", StatusTone.WARNING)
                }
                Spacer(Modifier.height(6.dp))
                Text("Registration is closed right now. Check the notices below for upcoming exam updates.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }

        OutlinedButton(modifier = Modifier.fillMaxWidth(), onClick = onOpenCheckStatus) {
            Icon(Icons.Filled.TrackChanges, contentDescription = null, modifier = Modifier.size(18.dp))
            Spacer(Modifier.width(8.dp))
            Text("Check Registration Status & Pay Fee")
        }

        val notices = state.data?.second.orEmpty()
        SectionLabel("STRE Notices (${notices.size})")
        if (notices.isEmpty()) {
            EmptyState("No STRE notices available right now.", Icons.Filled.Campaign)
        } else {
            notices.forEach { n ->
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(
                            text = if (n.bool("is_pinned")) "Pinned · ${n.str("title")}" else n.str("title"),
                            style = MaterialTheme.typography.titleMedium,
                            modifier = Modifier.weight(1f)
                        )
                        Spacer(Modifier.width(8.dp))
                        StatusPill("STRE", StatusTone.WARNING)
                    }
                    if (n.str("publish_on").isNotBlank()) {
                        Spacer(Modifier.height(4.dp))
                        Text("Posted ${FormatUtils.shortDate(n.str("publish_on"))}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    if (n.str("body").isNotBlank()) {
                        Spacer(Modifier.height(6.dp))
                        Text(n.str("body"), style = MaterialTheme.typography.bodyMedium)
                    }
                    val attach = n.str("attachment_url")
                    if (attach.isNotBlank()) {
                        Spacer(Modifier.height(8.dp))
                        OutlinedButton(onClick = {
                            runCatching {
                                context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(api.absoluteUrl(attach))))
                            }
                        }) {
                            Icon(Icons.Filled.PictureAsPdf, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text(n.str("attachment_name").ifBlank { "View Notice PDF" })
                        }
                    }
                }
            }
        }

        SectionLabel("Verify Roll Number / QR")
        OshitechCard {
            OutlinedButton(
                modifier = Modifier.fillMaxWidth(),
                onClick = {
                    val options = com.journeyapps.barcodescanner.ScanOptions().apply {
                        setDesiredBarcodeFormats(com.journeyapps.barcodescanner.ScanOptions.QR_CODE)
                        setPrompt("Scan STRE Admit Card or Certificate QR")
                        setBeepEnabled(false)
                        setOrientationLocked(true)
                    }
                    qrLauncher.launch(options)
                }
            ) {
                Icon(Icons.Filled.QrCodeScanner, contentDescription = null)
                Spacer(Modifier.width(8.dp))
                Text("Scan QR with Camera")
            }
            Spacer(Modifier.height(10.dp))
            LabeledTextField("Roll Number", rollInput, { rollInput = it.uppercase() }, placeholder = "e.g. 26000001", supportingText = "8-digit roll number printed on your STRE admit card.")
            Spacer(Modifier.height(10.dp))
            PrimaryButton("Verify Roll Number", loading = verifying, onClick = { verifyRoll(rollInput) })
            verifyError?.let { Spacer(Modifier.height(8.dp)); ErrorBanner(it) }
            verifyResult?.let { res ->
                Spacer(Modifier.height(10.dp))
                SuccessBanner("Verified STRE Candidate")
                Spacer(Modifier.height(6.dp))
                InfoRow("Name", res.str("full_name").ifBlank { res.str("name") })
                InfoRow("Roll No", res.str("roll_no"))
                InfoRow("Class", res.str("class_level"))
                InfoRow("School", res.str("school_name"))
                InfoRow("Exam", res.str("exam_title"))
                InfoRow("Status", res.str("status"))
            }
        }
    }
}

/** Verify School ID Card by code or live Camera QR Scan (no login required). */
@Composable
fun VerifyIdCardScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var code by remember { mutableStateOf("") }
    var result by remember { mutableStateOf<JsonObject?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }

    fun verify(rawCode: String) {
        val cleaned = rawCode.substringAfterLast("/").trim()
        if (cleaned.isBlank()) return
        code = cleaned
        busy = true; error = null; result = null
        scope.launch {
            try {
                result = api.getObject("/api/v1/verify-id/${java.net.URLEncoder.encode(cleaned, "UTF-8")}/", authenticated = false)
            } catch (e: Exception) {
                error = e.message ?: "ID card not found or invalid."
            } finally {
                busy = false
            }
        }
    }

    val qrLauncher = androidx.activity.compose.rememberLauncherForActivityResult(
        com.journeyapps.barcodescanner.ScanContract()
    ) { scanResult ->
        val contents = scanResult.contents
        if (!contents.isNullOrBlank()) verify(contents)
    }

    DataScreenScaffold(
        title = "Verify ID Card",
        subtitle = "Scan QR with camera or enter verification code",
        onBack = onBack,
        darkTheme = darkTheme
    ) {
        OshitechCard {
            OutlinedButton(
                modifier = Modifier.fillMaxWidth(),
                onClick = {
                    val options = com.journeyapps.barcodescanner.ScanOptions().apply {
                        setDesiredBarcodeFormats(com.journeyapps.barcodescanner.ScanOptions.QR_CODE)
                        setPrompt("Align the ID card QR code inside the frame")
                        setBeepEnabled(false)
                        setOrientationLocked(true)
                    }
                    qrLauncher.launch(options)
                }
            ) {
                Icon(Icons.Filled.QrCodeScanner, contentDescription = null)
                Spacer(Modifier.width(8.dp))
                Text("Scan QR Code with Camera")
            }
            Spacer(Modifier.height(12.dp))
            LabeledTextField("ID Card Verification Code", code, { code = it.trim() }, placeholder = "Enter code from ID card QR")
            Spacer(Modifier.height(12.dp))
            PrimaryButton("Verify ID Card", loading = busy, onClick = { verify(code) })
        }
        error?.let { ErrorBanner(it) }
        result?.let { card ->
            OshitechCard {
                val valid = card.bool("is_valid", true) && !card.bool("is_revoked")
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(card.str("holder_name", "ID Holder"), style = MaterialTheme.typography.titleLarge)
                    StatusPill(if (valid) "Valid" else "Revoked", if (valid) StatusTone.SUCCESS else StatusTone.DANGER)
                }
                Spacer(Modifier.height(10.dp))
                InfoRow("School", card.str("school_name"))
                InfoRow("Type", card.str("holder_type"))
                InfoRow("Reference", card.str("reference_no"))
                InfoRow("Issued On", FormatUtils.shortDate(card.str("issued_on")))
                InfoRow("Valid Until", FormatUtils.shortDate(card.str("valid_until")))
                Spacer(Modifier.height(12.dp))
                QrCodeImage(data = "${BuildConfig.WEB_BASE_URL}/verify-id/${card.str("code", code)}", size = 120.dp)
            }
        }
    }
}

/** Public Support / Contact / Demo request screen with ticket tracking. */
@Composable
fun PublicSupportScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var tab by remember { mutableStateOf("new") }
    var name by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var phone by remember { mutableStateOf("") }
    var schoolCode by remember { mutableStateOf("") }
    var category by remember { mutableStateOf("contact") }
    var subject by remember { mutableStateOf("") }
    var message by remember { mutableStateOf("") }
    var captchaId by remember { mutableStateOf("") }
    var captchaSvg by remember { mutableStateOf<String?>(null) }
    var captchaAnswer by remember { mutableStateOf("") }
    var captchaLoading by remember { mutableStateOf(true) }
    var turnstileToken by remember { mutableStateOf("") }
    var turnstileKey by remember { mutableIntStateOf(0) }
    var busy by remember { mutableStateOf(false) }
    var success by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf<String?>(null) }

    var trackId by remember { mutableStateOf("") }
    var trackResult by remember { mutableStateOf<JsonObject?>(null) }

    fun loadCaptcha() {
        captchaLoading = true
        scope.launch {
            runCatching { api.fetchCaptcha() }.onSuccess { (id, svg) -> captchaId = id; captchaSvg = svg }
            captchaLoading = false
        }
    }

    LaunchedEffect(Unit) { loadCaptcha() }

    DataScreenScaffold(
        title = "Contact & Support",
        subtitle = "Send an enquiry or track an existing ticket",
        onBack = onBack,
        darkTheme = darkTheme
    ) {
        FilterChipRow(
            options = listOf("new" to "New Request", "track" to "Track Ticket"),
            selectedKey = tab,
            onSelect = { tab = it; error = null; success = null }
        )

        error?.let { ErrorBanner(it) }
        success?.let { SuccessBanner(it) }

        if (tab == "new") {
            OshitechCard {
                FilterChipRow(
                    options = listOf("contact" to "General", "admission" to "Admission", "fees" to "Fees", "demo" to "Book Demo", "bug" to "Issue"),
                    selectedKey = category,
                    onSelect = { category = it }
                )
                Spacer(Modifier.height(10.dp))
                LabeledTextField("Full Name *", name, { name = it }, placeholder = "e.g. Aarav Sharma")
                Spacer(Modifier.height(10.dp))
                LabeledTextField("Email *", email, { email = it }, placeholder = "e.g. aarav.sharma@gmail.com")
                Spacer(Modifier.height(10.dp))
                LabeledTextField("Phone", phone, { phone = it }, placeholder = "10-digit mobile number (optional)")
                Spacer(Modifier.height(10.dp))
                LabeledTextField("School Code (optional)", schoolCode, { schoolCode = it.uppercase() }, placeholder = "e.g. SCH001 (if applicable)")
                Spacer(Modifier.height(10.dp))
                LabeledTextField("Subject *", subject, { subject = it }, placeholder = "Short summary, e.g. Admission help")
                Spacer(Modifier.height(10.dp))
                LabeledTextField("Message *", message, { message = it }, placeholder = "Describe your question or issue clearly", singleLine = false)
                Spacer(Modifier.height(10.dp))
                HorizontalDivider(
                    modifier = Modifier.padding(vertical = 12.dp),
                    color = MaterialTheme.colorScheme.outline.copy(alpha = 0.55f)
                )
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    modifier = Modifier.padding(bottom = 8.dp)
                ) {
                    Icon(Icons.Filled.VerifiedUser, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(16.dp))
                    Text("Security Verification", style = MaterialTheme.typography.labelLarge.copy(fontWeight = FontWeight.Bold))
                }
                CaptchaRow(captchaSvg, captchaLoading, captchaAnswer, { captchaAnswer = it }, ::loadCaptcha, !busy, showLabel = false, showHint = false)
                Spacer(Modifier.height(8.dp))
                TurnstileWidget(apiBaseUrl = api.baseUrl, attemptKey = turnstileKey, onTokenChange = { turnstileToken = it }, showLabel = false)
                Spacer(Modifier.height(12.dp))
                PrimaryButton("Submit Enquiry", loading = busy, onClick = {
                    busy = true; error = null; success = null
                    scope.launch {
                        try {
                            val res = api.postObject("/api/v1/support-requests/", buildJsonObject {
                                put("name", name.trim())
                                put("email", email.trim())
                                put("phone", phone.trim())
                                put("school_code", schoolCode.trim())
                                put("category", category)
                                put("subject", subject.trim())
                                put("message", message.trim())
                                put("captcha_id", captchaId)
                                put("captcha", captchaAnswer.trim())
                                put("turnstile_token", turnstileToken)
                            }, authenticated = false)
                            success = "Submitted! Tracking ID: ${res.str("id").ifBlank { res.str("tracking_id") }}"
                            name = ""; email = ""; phone = ""; subject = ""; message = ""; captchaAnswer = ""
                            turnstileKey++; turnstileToken = ""
                            loadCaptcha()
                        } catch (e: Exception) {
                            error = e.message
                            turnstileKey++; turnstileToken = ""
                            loadCaptcha()
                        } finally {
                            busy = false
                        }
                    }
                })
            }
        } else {
            OshitechCard {
                LabeledTextField("Ticket Tracking ID", trackId, { trackId = it.trim() }, placeholder = "Paste tracking ID received after submitting")
                Spacer(Modifier.height(12.dp))
                PrimaryButton("Check Status", loading = busy, onClick = {
                    if (trackId.isBlank()) return@PrimaryButton
                    busy = true; error = null; trackResult = null
                    scope.launch {
                        try {
                            trackResult = api.getObject("/api/v1/support-requests/track/${java.net.URLEncoder.encode(trackId, "UTF-8")}/", authenticated = false)
                        } catch (e: Exception) {
                            error = e.message
                        } finally {
                            busy = false
                        }
                    }
                })
            }
            trackResult?.let { t ->
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(t.str("subject", "Ticket"), style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                        StatusPill(t.str("status"))
                    }
                    Spacer(Modifier.height(6.dp))
                    Text(t.str("message"), style = MaterialTheme.typography.bodySmall)
                }
            }
        }
    }
}
