package `in`.oshitech.erp.ui.screens.public_hub

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import `in`.oshitech.erp.BuildConfig
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.core.util.PrintHelper
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.net.URLEncoder

/**
 * STRE Public Result Lookup (/api/v1/stre/result/) + Answer-Key Objection
 * (/api/v1/stre/result/objection/) — 100% pure English, clean single-card layout.
 */
@Composable
fun StreResultScreen(
    api: ApiClient,
    darkTheme: Boolean,
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var rollNo by remember { mutableStateOf("") }
    var dob by remember { mutableStateOf("") }
    var captchaId by remember { mutableStateOf("") }
    var captchaSvg by remember { mutableStateOf<String?>(null) }
    var captchaAnswer by remember { mutableStateOf("") }
    var captchaLoading by remember { mutableStateOf(true) }
    var turnstileToken by remember { mutableStateOf("") }
    var turnstileKey by remember { mutableIntStateOf(0) }

    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var result by remember { mutableStateOf<JsonObject?>(null) }

    // Objection form state (online exam only)
    var qNumber by remember { mutableStateOf("") }
    var reason by remember { mutableStateOf("") }
    var objBusy by remember { mutableStateOf(false) }
    var objMsg by remember { mutableStateOf<String?>(null) }
    var objErr by remember { mutableStateOf<String?>(null) }

    fun loadCaptcha() {
        captchaLoading = true
        captchaAnswer = ""
        scope.launch {
            runCatching { api.getObject("/api/v1/stre/captcha/", authenticated = false) }
                .onSuccess { obj -> captchaId = obj.str("id"); captchaSvg = obj.str("svg") }
                .onFailure {
                    runCatching { api.fetchCaptcha() }.onSuccess { (id, svg) -> captchaId = id; captchaSvg = svg }
                }
            captchaLoading = false
        }
    }

    LaunchedEffect(Unit) { loadCaptcha() }

    DataScreenScaffold(
        title = "STRE Result",
        subtitle = "Check scores, rank & certificate details",
        onBack = onBack,
        darkTheme = darkTheme
    ) {
        val res = result
        if (res == null) {
            OshitechCard(contentPadding = PaddingValues(18.dp)) {
                LabeledTextField(
                    label = "Roll Number *",
                    value = rollNo,
                    onValueChange = { rollNo = it.uppercase().trim() },
                    placeholder = "e.g. 26000001",
                    leadingIcon = { Icon(Icons.Filled.Badge, contentDescription = null, modifier = Modifier.size(20.dp)) }
                )
                Spacer(Modifier.height(12.dp))
                DobInputField(
                    label = "Date of Birth *",
                    value = dob,
                    onValueChange = { dob = it },
                    placeholder = "DD/MM/YYYY",
                    supportingText = "Same date used during registration."
                )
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
                error?.let { Spacer(Modifier.height(8.dp)); ErrorBanner(it) }
                Spacer(Modifier.height(14.dp))
                PrimaryButton(
                    text = "Check Result",
                    loading = busy,
                    leadingIcon = Icons.Filled.EmojiEvents,
                    onClick = {
                        val dobIso = FormatUtils.dobDisplayToIso(dob)
                        error = when {
                            rollNo.isBlank() -> "Enter your roll number."
                            dobIso == null -> "Enter a valid Date of Birth as DD/MM/YYYY."
                            captchaId.isBlank() || captchaAnswer.trim().length != 5 -> "Enter the 5-character security code."
                            BuildConfig.TURNSTILE_SITE_KEY.isNotBlank() && turnstileToken.isBlank() -> "Complete the verification check."
                            else -> null
                        }
                        if (error != null || dobIso == null) return@PrimaryButton
                        busy = true
                        scope.launch {
                            try {
                                result = api.postObject(
                                    "/api/v1/stre/result/",
                                    buildJsonObject {
                                        put("roll_no", rollNo.trim().uppercase())
                                        put("date_of_birth", dobIso)
                                        put("captcha_id", captchaId)
                                        put("captcha", captchaAnswer.trim())
                                        put("turnstile_token", turnstileToken)
                                    },
                                    authenticated = false
                                )
                            } catch (e: Exception) {
                                error = e.message ?: "Result not available yet."
                                turnstileToken = ""; turnstileKey++; loadCaptcha()
                            } finally {
                                busy = false
                            }
                        }
                    }
                )
            }
        } else {
            val isAbsent = res.bool("is_absent")
            val award = res.str("award")
            val certCode = res.str("certificate_code")
            val marksStr = if (isAbsent) "ABSENT" else "${res.str("marks", "0")} / ${res.int("total_marks")}"

            OshitechCard(contentPadding = PaddingValues(18.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Top
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(res.str("full_name", "Candidate"), style = MaterialTheme.typography.titleLarge)
                        Text(
                            "Roll No: ${res.str("roll_no")}",
                            style = MaterialTheme.typography.bodyMedium.copy(fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold),
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                    StatusPill(
                        text = if (isAbsent) "Absent" else if (award.isNotBlank()) award else "Published",
                        tone = if (isAbsent) StatusTone.DANGER else StatusTone.SUCCESS
                    )
                }
                Spacer(Modifier.height(10.dp))
                InfoRow("Exam", res.str("exam_title"))
                if (res.str("class_band").isNotBlank()) InfoRow("Group", res.str("class_band"))
                InfoRow("Marks", marksStr)
                if (!isAbsent) {
                    InfoRow("Percentage", "${res.str("percentage", "0")}%")
                    if (res.int("rank") > 0) InfoRow("Rank", "#${res.int("rank")} / ${res.int("candidates")}")
                    if (res.str("percentile").isNotBlank()) InfoRow("Percentile", "${res.str("percentile")}%")
                }
                if (certCode.isNotBlank()) InfoRow("Certificate Code", certCode)
                if (res.int("correct_answers") > 0 || res.int("wrong_answers") > 0) {
                    HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))
                    InfoRow("Correct / Wrong", "${res.int("correct_answers")} / ${res.int("wrong_answers")}")
                    InfoRow("Unanswered", res.int("unanswered_answers").toString())
                    if (res.str("accuracy").isNotBlank()) InfoRow("Accuracy", "${res.str("accuracy")}%")
                }
                Spacer(Modifier.height(12.dp))
                OutlinedButton(
                    modifier = Modifier.fillMaxWidth(),
                    onClick = {
                        val rows = listOf(
                            Triple("Marks", marksStr, if (isAbsent) "ABSENT" else "SCORED"),
                            Triple("Percentage", "${res.str("percentage", "0")}%", if (award.isNotBlank()) award else "—"),
                            Triple("Rank", if (res.int("rank") > 0) "#${res.int("rank")}" else "—", res.str("class_band"))
                        )
                        val html = PrintHelper.reportCardHtml(
                            examName = "${res.str("exam_title")} — ${res.str("full_name")} (${res.str("roll_no")})",
                            rows = rows,
                            totalGot = if (isAbsent) "AB" else res.str("marks", "0"),
                            totalMax = res.int("total_marks").toString(),
                            percentage = res.str("percentage", "0"),
                            grade = award.ifBlank { "—" },
                            status = if (isAbsent) "ABSENT" else "PUBLISHED"
                        )
                        PrintHelper.printHtml(context, "STRE_Result_${res.str("roll_no")}", html)
                    }
                ) {
                    Icon(Icons.Filled.Print, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text("Print / Save Result PDF")
                }
            }

            if (res.obj("review") != null) {
                OshitechCard(contentPadding = PaddingValues(18.dp)) {
                    SectionLabel("Answer-Key Objection")
                    Text(
                        "Found a wrong answer key? Submit an objection for exam cell review.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Spacer(Modifier.height(8.dp))
                    LabeledTextField(
                        label = "Question Number *",
                        value = qNumber,
                        onValueChange = { qNumber = it.filter(Char::isDigit).take(3) },
                        placeholder = "e.g. 12",
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number)
                    )
                    Spacer(Modifier.height(8.dp))
                    LabeledTextField(
                        label = "Reason * (min 10 characters)",
                        value = reason,
                        onValueChange = { reason = it },
                        placeholder = "Explain why the answer key appears incorrect",
                        singleLine = false
                    )
                    objMsg?.let { Spacer(Modifier.height(8.dp)); SuccessBanner(it) }
                    objErr?.let { Spacer(Modifier.height(8.dp)); ErrorBanner(it) }
                    Spacer(Modifier.height(10.dp))
                    PrimaryButton("Submit Objection", loading = objBusy, onClick = {
                        val dobIso = FormatUtils.dobDisplayToIso(dob)
                        val qn = qNumber.toIntOrNull()
                        if (qn == null || qn < 1 || reason.trim().length < 10 || dobIso == null) {
                            objErr = "Enter a valid question number and at least 10 characters."
                            return@PrimaryButton
                        }
                        objBusy = true; objErr = null; objMsg = null
                        scope.launch {
                            try {
                                val r = api.postObject(
                                    "/api/v1/stre/result/objection/",
                                    buildJsonObject {
                                        put("roll_no", res.str("roll_no"))
                                        put("date_of_birth", dobIso)
                                        put("question_number", qn)
                                        put("reason", reason.trim())
                                    },
                                    authenticated = false
                                )
                                objMsg = r.str("detail", "Objection submitted.")
                                qNumber = ""; reason = ""
                            } catch (e: Exception) {
                                objErr = e.message ?: "Could not submit objection."
                            } finally {
                                objBusy = false
                            }
                        }
                    })
                }
            }

            TextButton(modifier = Modifier.fillMaxWidth(), onClick = {
                result = null; error = null; objMsg = null; objErr = null
                turnstileToken = ""; turnstileKey++; loadCaptcha()
            }) { Text("Check another result") }
        }
    }
}

/** STRE Certificate QR / Code Verification (/api/v1/stre/certificate/verify/<code>/). */
@Composable
fun StreCertificateVerifyScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var code by remember { mutableStateOf("") }
    var result by remember { mutableStateOf<JsonObject?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }

    fun verify(raw: String) {
        val cleaned = raw.substringAfterLast("/").trim().uppercase()
        if (cleaned.isBlank()) return
        code = cleaned
        busy = true; error = null; result = null
        scope.launch {
            try {
                result = api.getObject("/api/v1/stre/certificate/verify/${URLEncoder.encode(cleaned, "UTF-8")}/", authenticated = false)
            } catch (e: Exception) {
                error = e.message ?: "Certificate not found or invalid."
            } finally {
                busy = false
            }
        }
    }

    val qrLauncher = androidx.activity.compose.rememberLauncherForActivityResult(
        com.journeyapps.barcodescanner.ScanContract()
    ) { scan -> scan.contents?.takeIf { it.isNotBlank() }?.let(::verify) }

    DataScreenScaffold(
        title = "Verify Certificate",
        subtitle = "Scan QR or enter certificate code",
        onBack = onBack,
        darkTheme = darkTheme
    ) {
        OshitechCard(contentPadding = PaddingValues(18.dp)) {
            OutlinedButton(
                modifier = Modifier.fillMaxWidth(),
                onClick = {
                    val options = com.journeyapps.barcodescanner.ScanOptions().apply {
                        setDesiredBarcodeFormats(com.journeyapps.barcodescanner.ScanOptions.QR_CODE)
                        setPrompt("Scan the STRE certificate QR code")
                        setBeepEnabled(false)
                        setOrientationLocked(true)
                    }
                    qrLauncher.launch(options)
                }
            ) {
                Icon(Icons.Filled.QrCodeScanner, contentDescription = null)
                Spacer(Modifier.width(8.dp))
                Text("Scan Certificate QR")
            }
            Spacer(Modifier.height(12.dp))
            LabeledTextField(
                label = "Certificate Code *",
                value = code,
                onValueChange = { code = it.uppercase().trim() },
                placeholder = "Enter code printed on certificate"
            )
            Spacer(Modifier.height(12.dp))
            PrimaryButton("Verify Certificate", loading = busy, onClick = { verify(code) })
        }
        error?.let { ErrorBanner(it) }
        result?.let { cert ->
            OshitechCard(contentPadding = PaddingValues(18.dp)) {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(cert.str("full_name", "Candidate"), style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                    StatusPill("Verified", StatusTone.SUCCESS)
                }
                Spacer(Modifier.height(8.dp))
                InfoRow("Certificate Code", cert.str("certificate_code"))
                InfoRow("Exam", cert.str("exam_title"))
                InfoRow("Roll No", cert.str("roll_no"))
                InfoRow("Award", cert.str("award"))
                if (cert.int("rank") > 0) InfoRow("Rank", "#${cert.int("rank")}")
            }
        }
    }
}

/** Recover forgotten STRE Registration Number via Email OTP. */
@Composable
fun StreForgotRegNoScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var email by remember { mutableStateOf("") }
    var otpCode by remember { mutableStateOf("") }
    var otpSent by remember { mutableStateOf(false) }
    var resendSeconds by remember { mutableIntStateOf(0) }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(resendSeconds) {
        if (resendSeconds > 0) {
            delay(1000)
            resendSeconds--
        }
    }

    DataScreenScaffold(
        title = "Forgot Registration No.",
        subtitle = "Recover via registered email OTP",
        onBack = onBack,
        darkTheme = darkTheme
    ) {
        OshitechCard(contentPadding = PaddingValues(18.dp)) {
            LabeledTextField(
                label = "Registered Email *",
                value = email,
                onValueChange = { email = it; otpSent = false; msg = null; err = null },
                placeholder = "e.g. student.name@gmail.com",
                leadingIcon = { Icon(Icons.Filled.Email, contentDescription = null, modifier = Modifier.size(20.dp)) },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email)
            )
            Spacer(Modifier.height(10.dp))
            OutlinedButton(
                modifier = Modifier.fillMaxWidth().height(48.dp),
                enabled = !busy && email.contains("@") && resendSeconds == 0,
                onClick = {
                    busy = true; err = null; msg = null
                    scope.launch {
                        try {
                            val res = api.postObject(
                                "/api/v1/stre/candidate/recovery-otp/",
                                buildJsonObject { put("email", email.trim().lowercase()) },
                                authenticated = false
                            )
                            msg = res.str("detail", "Recovery OTP sent if email is registered.")
                            otpSent = res.bool("otp_sent", true)
                            resendSeconds = res.int("resend_after", 60).coerceAtLeast(30)
                        } catch (e: Exception) {
                            err = e.message ?: "Could not send recovery OTP."
                        } finally {
                            busy = false
                        }
                    }
                }
            ) {
                Text(if (resendSeconds > 0) "Resend OTP in ${resendSeconds}s" else if (otpSent) "Resend OTP" else "Send Recovery OTP")
            }

            if (otpSent) {
                Spacer(Modifier.height(12.dp))
                LabeledTextField(
                    label = "6-digit OTP *",
                    value = otpCode,
                    onValueChange = { otpCode = it.filter(Char::isDigit).take(6) },
                    placeholder = "Enter OTP from email",
                    leadingIcon = { Icon(Icons.Filled.Pin, contentDescription = null, modifier = Modifier.size(20.dp)) },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number)
                )
                Spacer(Modifier.height(12.dp))
                PrimaryButton("Send My Registration No.", loading = busy, enabled = otpCode.length == 6, onClick = {
                    busy = true; err = null
                    scope.launch {
                        try {
                            val res = api.postObject(
                                "/api/v1/stre/candidate/forgot-registration-no/",
                                buildJsonObject {
                                    put("email", email.trim().lowercase())
                                    put("code", otpCode)
                                },
                                authenticated = false
                            )
                            msg = res.str("detail", "Registration number emailed.")
                            otpCode = ""
                        } catch (e: Exception) {
                            err = e.message ?: "Invalid or expired OTP."
                        } finally {
                            busy = false
                        }
                    }
                })
            }

            msg?.let { Spacer(Modifier.height(10.dp)); SuccessBanner(it) }
            err?.let { Spacer(Modifier.height(10.dp)); ErrorBanner(it) }
        }
    }
}

/** Candidate post-exam feedback form (/api/v1/stre/exam/feedback/). */
@Composable
fun StreExamFeedbackScreen(token: String, api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        api.getObject("/api/v1/stre/exam/feedback/?token=${URLEncoder.encode(token, "UTF-8")}", authenticated = false)
    }
    var rating by remember { mutableIntStateOf(5) }
    var designRating by remember { mutableIntStateOf(5) }
    var comment by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var done by remember { mutableStateOf(false) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold(
        title = "Exam Feedback",
        subtitle = "Rate your STRE exam experience",
        onBack = onBack,
        darkTheme = darkTheme,
        isLoading = state.loading,
        error = state.error,
        onRefresh = state.reload
    ) {
        if (done || state.data?.bool("already_submitted") == true) {
            OshitechCard(contentPadding = PaddingValues(18.dp)) {
                SuccessBanner("Thank you! Your feedback has been submitted.")
            }
        } else {
            OshitechCard(contentPadding = PaddingValues(18.dp)) {
                Text("Overall Experience (1–5)", style = MaterialTheme.typography.labelLarge)
                Spacer(Modifier.height(6.dp))
                FilterChipRow((1..5).map { it.toString() to "$it ★" }, rating.toString(), { rating = it.toIntOrNull() ?: 5 })
                Spacer(Modifier.height(12.dp))
                Text("Interface & Design (1–5)", style = MaterialTheme.typography.labelLarge)
                Spacer(Modifier.height(6.dp))
                FilterChipRow((1..5).map { it.toString() to "$it ★" }, designRating.toString(), { designRating = it.toIntOrNull() ?: 5 })
                Spacer(Modifier.height(12.dp))
                LabeledTextField(
                    label = "Comments (optional)",
                    value = comment,
                    onValueChange = { comment = it },
                    placeholder = "Share suggestions to improve future exams",
                    singleLine = false
                )
                err?.let { Spacer(Modifier.height(8.dp)); ErrorBanner(it) }
                Spacer(Modifier.height(14.dp))
                PrimaryButton("Submit Feedback", loading = busy, onClick = {
                    busy = true; err = null
                    scope.launch {
                        try {
                            api.postObject(
                                "/api/v1/stre/exam/feedback/",
                                buildJsonObject {
                                    put("token", token)
                                    put("rating", rating)
                                    put("design_rating", designRating)
                                    put("comment", comment.trim())
                                },
                                authenticated = false
                            )
                            done = true
                        } catch (e: Exception) {
                            err = e.message ?: "Could not submit feedback."
                        } finally {
                            busy = false
                        }
                    }
                })
            }
        }
    }
}
