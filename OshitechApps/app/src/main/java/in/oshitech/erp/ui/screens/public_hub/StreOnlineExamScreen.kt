package `in`.oshitech.erp.ui.screens.public_hub

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.OfflineCache
import `in`.oshitech.erp.ui.components.*
import `in`.oshitech.erp.ui.theme.BrandColors
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

/**
 * 100% Native STRE Online Exam Taking Screen (/api/v1/stre/exam/ endpoints):
 * - Candidate verification & pattern summary before starting
 * - Server-synced total & section countdown timers
 * - Auto-save answer on tap + 30s heartbeat ping
 * - Lifecycle proctoring warnings (reports tab_switch on app backgrounding)
 * - Question palette, section advance, issue reporting, and auto-submit on time-out
 */
@Composable
fun StreOnlineExamScreen(
    token: String,
    api: ApiClient,
    darkTheme: Boolean,
    onOpenFeedback: (String) -> Unit,
    onBack: () -> Unit
) {
    val scope = rememberCoroutineScope()
    val lifecycleOwner = LocalLifecycleOwner.current

    var loading by remember { mutableStateOf(true) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var profile by remember { mutableStateOf<JsonObject?>(null) }
    var examState by remember { mutableStateOf<JsonObject?>(null) }
    var currentIndex by remember { mutableIntStateOf(0) }
    var remainingSecs by remember { mutableIntStateOf(0) }
    var sectionRemainingSecs by remember { mutableIntStateOf(0) }
    var savingAnswer by remember { mutableStateOf(false) }
    var consentChecked by remember { mutableStateOf(false) }

    var warningDialogMsg by remember { mutableStateOf<String?>(null) }
    var showIssueDialog by remember { mutableStateOf(false) }
    var issueNote by remember { mutableStateOf("") }
    var issueSentMsg by remember { mutableStateOf<String?>(null) }
    var autoSubmitAttempted by remember { mutableStateOf(false) }

    fun applyState(next: JsonObject) {
        examState = next
        remainingSecs = next.int("remaining_seconds", remainingSecs)
        sectionRemainingSecs = next.int("section_remaining_seconds", 0)
        val total = next.arr("questions").size
        if (total > 0 && currentIndex >= total) currentIndex = 0
    }

    // Load candidate profile + existing session state if already started
    LaunchedEffect(token) {
        loading = true
        error = null
        runCatching {
            api.postObject("/api/v1/stre/exam/candidate/", buildJsonObject { put("token", token) }, authenticated = false)
        }.onSuccess { profile = it }.onFailure { error = it.message ?: "Could not load exam details." }

        runCatching {
            api.postObject("/api/v1/stre/exam/state/", buildJsonObject { put("token", token) }, authenticated = false)
        }.onSuccess { st ->
            if (st.str("status") in listOf("in_progress", "submitted", "auto_submitted")) {
                applyState(st)
            }
        }
        loading = false
    }

    val status = examState?.str("status").orEmpty()
    val inProgress = status == "in_progress"
    val submitted = status == "submitted" || status == "auto_submitted"

    // Countdown tick synced from server ends_at
    LaunchedEffect(inProgress, examState?.str("ends_at")) {
        while (inProgress && remainingSecs > 0) {
            delay(1000)
            remainingSecs = (remainingSecs - 1).coerceAtLeast(0)
            if (sectionRemainingSecs > 0) sectionRemainingSecs--
            if (remainingSecs == 0 && !autoSubmitAttempted) {
                autoSubmitAttempted = true
                runCatching {
                    api.postObject("/api/v1/stre/exam/submit/", buildJsonObject { put("token", token) }, authenticated = false)
                }.onSuccess(::applyState)
            }
        }
    }

    // Heartbeat ping every 30s while exam is running
    LaunchedEffect(inProgress) {
        while (inProgress) {
            delay(30_000)
            runCatching {
                api.postObject("/api/v1/stre/exam/ping/", buildJsonObject { put("token", token) }, authenticated = false)
            }
        }
    }

    // Proctoring: report tab_switch warning when candidate leaves the app during exam
    DisposableEffect(lifecycleOwner, inProgress) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_STOP && inProgress) {
                scope.launch {
                    runCatching {
                        api.postObject(
                            "/api/v1/stre/exam/warning/",
                            buildJsonObject {
                                put("token", token)
                                put("kind", "tab_switch")
                            },
                            authenticated = false
                        )
                    }.onSuccess { resp ->
                        val count = resp.int("warning_count")
                        val msg = resp.str("message", "You left the exam window.")
                        warningDialogMsg = "$msg Warning count: $count."
                        applyState(resp)
                    }
                }
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
    }

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        GradientHeroHeader(
            title = if (inProgress) "Online Exam" else profile?.str("exam_title").orEmpty().ifBlank { "STRE Online Exam" },
            subtitle = when {
                inProgress -> "Time left: ${OfflineCache.formatTimer(remainingSecs)}"
                submitted -> "Exam submitted"
                else -> "Student Talent Recognition Exam"
            },
            onBack = if (inProgress) null else onBack,
            darkTheme = darkTheme,
            actions = {
                if (inProgress) {
                    HeaderIconButton(Icons.Filled.ReportProblem, "Report Issue", onClick = { showIssueDialog = true })
                }
            }
        )

        if (loading) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
            return@Column
        }

        // -------------------- SUBMITTED STATE
        if (submitted) {
            LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                item {
                    OshitechCard(contentPadding = PaddingValues(20.dp)) {
                        SuccessBanner(
                            if (status == "auto_submitted") "Time is up! Your exam was submitted automatically."
                            else "Your exam has been submitted successfully."
                        )
                        Spacer(Modifier.height(10.dp))
                        InfoRow("Candidate", profile?.str("full_name").orEmpty())
                        InfoRow("Roll No", profile?.str("roll_no").orEmpty())
                        InfoRow("Warnings Recorded", examState?.int("warning_count").toString())
                        Spacer(Modifier.height(14.dp))
                        PrimaryButton("Submit Exam Feedback", leadingIcon = Icons.Filled.RateReview, onClick = { onOpenFeedback(token) })
                        Spacer(Modifier.height(8.dp))
                        OutlinedButton(modifier = Modifier.fillMaxWidth(), onClick = onBack) { Text("Back") }
                    }
                }
            }
            return@Column
        }

        // -------------------- PRE-EXAM VERIFICATION STATE
        if (!inProgress) {
            val notReady = profile?.str("not_ready_reason").orEmpty()
            val pattern = profile?.obj("pattern")
            LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                item {
                    error?.let { ErrorBanner(it) }
                    profile?.let { p ->
                        OshitechCard(contentPadding = PaddingValues(18.dp)) {
                            SectionLabel("Candidate Details")
                            InfoRow("Name", p.str("full_name"))
                            InfoRow("Registration No", p.str("registration_no"))
                            if (p.str("roll_no").isNotBlank()) InfoRow("Roll No", p.str("roll_no"))
                            if (pattern != null) {
                                HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))
                                InfoRow("Questions", pattern.int("question_count").toString())
                                InfoRow("Total Marks", pattern.str("total_marks"))
                                InfoRow("Negative Marking", pattern.str("negative_marking", "0"))
                            }
                        }
                    }
                }
                if (notReady.isNotBlank()) {
                    item { ErrorBanner(notReady) }
                } else {
                    item {
                        OshitechCard(contentPadding = PaddingValues(18.dp)) {
                            SectionLabel("Exam Rules")
                            Text("• Do not switch apps or minimize the screen during the exam.", style = MaterialTheme.typography.bodySmall)
                            Spacer(Modifier.height(4.dp))
                            Text("• Answers save automatically when you select an option.", style = MaterialTheme.typography.bodySmall)
                            Spacer(Modifier.height(4.dp))
                            Text("• The exam submits automatically when the server timer ends.", style = MaterialTheme.typography.bodySmall)
                            Spacer(Modifier.height(10.dp))
                            Row(
                                modifier = Modifier.fillMaxWidth().clickable { consentChecked = !consentChecked },
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Checkbox(checked = consentChecked, onCheckedChange = { consentChecked = it })
                                Text("I understand and agree to follow all exam rules.", style = MaterialTheme.typography.bodySmall)
                            }
                            Spacer(Modifier.height(12.dp))
                            PrimaryButton(
                                text = "Start Online Exam",
                                loading = busy,
                                enabled = consentChecked,
                                onClick = {
                                    busy = true; error = null
                                    scope.launch {
                                        try {
                                            runCatching {
                                                api.postObject("/api/v1/stre/exam/system-check/", buildJsonObject { put("token", token) }, authenticated = false)
                                            }
                                            val st = api.postObject("/api/v1/stre/exam/start/", buildJsonObject { put("token", token) }, authenticated = false)
                                            applyState(st)
                                        } catch (e: Exception) {
                                            error = e.message ?: "Could not start the exam."
                                        } finally {
                                            busy = false
                                        }
                                    }
                                }
                            )
                        }
                    }
                }
            }
            return@Column
        }

        // -------------------- LIVE MCQ EXAM STATE
        val questions = examState?.arr("questions").orEmpty()
        val activeSectionKey = examState?.str("active_section_key").orEmpty()
        val visibleQuestions = remember(questions, activeSectionKey) {
            if (activeSectionKey.isBlank()) questions
            else questions.filter { it.str("section_key") == activeSectionKey }.ifEmpty { questions }
        }
        val safeIdx = currentIndex.coerceIn(0, (visibleQuestions.size - 1).coerceAtLeast(0))
        val q = visibleQuestions.getOrNull(safeIdx)
        val answeredCount = visibleQuestions.count { it.str("selected_option_id").isNotBlank() }

        LazyColumn(
            modifier = Modifier.fillMaxSize().navigationBarsPadding(),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            // Status strip
            item {
                OshitechCard(contentPadding = PaddingValues(14.dp)) {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Column {
                            val secLabel = examState?.str("active_section_label").orEmpty()
                            if (secLabel.isNotBlank()) Text("Section: $secLabel", style = MaterialTheme.typography.labelLarge)
                            Text("Answered: $answeredCount / ${visibleQuestions.size}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        StatusPill(
                            text = OfflineCache.formatTimer(if (sectionRemainingSecs > 0) sectionRemainingSecs else remainingSecs),
                            tone = if (remainingSecs < 300) StatusTone.DANGER else StatusTone.INFO
                        )
                    }
                    if (examState?.int("warning_count", 0) ?: 0 > 0) {
                        Spacer(Modifier.height(6.dp))
                        Text("Warnings: ${examState?.int("warning_count")}", style = MaterialTheme.typography.bodySmall, color = BrandColors.Danger)
                    }
                    Spacer(Modifier.height(10.dp))
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        itemsIndexed(visibleQuestions) { idx, item ->
                            val isAns = item.str("selected_option_id").isNotBlank()
                            val isCur = idx == safeIdx
                            Box(
                                modifier = Modifier
                                    .size(34.dp)
                                    .clip(CircleShape)
                                    .background(
                                        when {
                                            isCur -> MaterialTheme.colorScheme.primary
                                            isAns -> BrandColors.Success
                                            else -> MaterialTheme.colorScheme.surfaceVariant
                                        }
                                    )
                                    .clickable { currentIndex = idx },
                                contentAlignment = Alignment.Center
                            ) {
                                Text(
                                    "${idx + 1}",
                                    style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.Bold),
                                    color = if (isCur || isAns) Color.White else MaterialTheme.colorScheme.onSurface
                                )
                            }
                        }
                    }
                }
            }

            // Question card
            if (q != null) {
                item {
                    val selectedOpt = q.str("selected_option_id")
                    OshitechCard(contentPadding = PaddingValues(18.dp)) {
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text("Question ${safeIdx + 1} of ${visibleQuestions.size}", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                            Text("${q.str("marks")} mark(s)", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        Spacer(Modifier.height(10.dp))
                        Text(q.str("text"), style = MaterialTheme.typography.titleMedium)
                        Spacer(Modifier.height(14.dp))
                        q.arr("options").forEachIndexed { optIdx, opt ->
                            val optId = opt.str("id")
                            val picked = selectedOpt == optId
                            val letter = ('A' + optIdx).toString()
                            Surface(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(vertical = 4.dp)
                                    .clickable(enabled = !savingAnswer) {
                                        savingAnswer = true
                                        scope.launch {
                                            runCatching {
                                                api.postObject(
                                                    "/api/v1/stre/exam/answer/",
                                                    buildJsonObject {
                                                        put("token", token)
                                                        put("question_id", q.str("id"))
                                                        put("selected_option_id", optId)
                                                    },
                                                    authenticated = false
                                                )
                                            }.onSuccess(::applyState).onFailure { error = it.message }
                                            savingAnswer = false
                                        }
                                    },
                                shape = RoundedCornerShape(12.dp),
                                color = if (picked) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.background,
                                border = BorderStroke(
                                    width = if (picked) 1.5.dp else 1.dp,
                                    color = if (picked) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline
                                )
                            ) {
                                Row(
                                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                                ) {
                                    Text(letter, style = MaterialTheme.typography.titleSmall.copy(fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold), color = MaterialTheme.colorScheme.primary)
                                    Text(opt.str("text"), style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
                                    if (picked) Icon(Icons.Filled.CheckCircle, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(18.dp))
                                }
                            }
                        }
                        if (savingAnswer) {
                            Spacer(Modifier.height(6.dp))
                            Text("Saving answer...", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        error?.let { Spacer(Modifier.height(8.dp)); ErrorBanner(it) }
                        issueSentMsg?.let { Spacer(Modifier.height(8.dp)); SuccessBanner(it) }
                    }
                }
            }

            // Navigation controls
            item {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    OutlinedButton(
                        modifier = Modifier.weight(1f).height(48.dp),
                        enabled = safeIdx > 0,
                        onClick = { currentIndex = (safeIdx - 1).coerceAtLeast(0) }
                    ) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Previous")
                    }
                    Button(
                        modifier = Modifier.weight(1f).height(48.dp),
                        enabled = safeIdx < visibleQuestions.lastIndex,
                        onClick = { currentIndex = (safeIdx + 1).coerceAtMost(visibleQuestions.lastIndex) }
                    ) {
                        Text("Next")
                        Spacer(Modifier.width(6.dp))
                        Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(16.dp))
                    }
                }

                val secNum = examState?.int("section_number", 0) ?: 0
                val secCount = examState?.int("section_count", 0) ?: 0
                if (secCount > 1 && secNum in 1 until secCount) {
                    Spacer(Modifier.height(10.dp))
                    OutlinedButton(
                        modifier = Modifier.fillMaxWidth(),
                        onClick = {
                            scope.launch {
                                runCatching {
                                    api.postObject("/api/v1/stre/exam/advance-section/", buildJsonObject { put("token", token) }, authenticated = false)
                                }.onSuccess {
                                    applyState(it)
                                    currentIndex = 0
                                }.onFailure { error = it.message }
                            }
                        }
                    ) { Text("Move to Next Section ($secNum/$secCount)") }
                }

                if (remainingSecs <= 3) {
                    Spacer(Modifier.height(10.dp))
                    PrimaryButton("Submit Exam", loading = busy, onClick = {
                        busy = true; error = null
                        scope.launch {
                            runCatching {
                                api.postObject("/api/v1/stre/exam/submit/", buildJsonObject { put("token", token) }, authenticated = false)
                            }.onSuccess(::applyState).onFailure { error = it.message }
                            busy = false
                        }
                    })
                } else {
                    Spacer(Modifier.height(8.dp))
                    Text(
                        "Exam submits automatically when the countdown reaches 00:00.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
    }

    warningDialogMsg?.let { msg ->
        AlertDialog(
            onDismissRequest = { warningDialogMsg = null },
            title = { Text("Proctoring Warning") },
            text = { Text(msg) },
            confirmButton = { Button(onClick = { warningDialogMsg = null }) { Text("Return to Exam") } }
        )
    }

    if (showIssueDialog) {
        AlertDialog(
            onDismissRequest = { showIssueDialog = false },
            title = { Text("Report Technical Issue") },
            text = {
                LabeledTextField("Describe the issue", issueNote, { issueNote = it }, placeholder = "e.g. Question image not loading", singleLine = false)
            },
            confirmButton = {
                Button(enabled = issueNote.trim().length >= 3, onClick = {
                    val note = issueNote.trim()
                    showIssueDialog = false
                    scope.launch {
                        runCatching {
                            api.postObject("/api/v1/stre/exam/report-issue/", buildJsonObject {
                                put("token", token)
                                put("note", note)
                            }, authenticated = false)
                        }.onSuccess {
                            issueSentMsg = it.str("detail", "Issue sent to the exam cell.")
                            issueNote = ""
                        }.onFailure { error = it.message }
                    }
                }) { Text("Send") }
            },
            dismissButton = { TextButton(onClick = { showIssueDialog = false }) { Text("Cancel") } }
        )
    }
}
