package `in`.oshitech.erp.ui.screens.public_hub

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
import `in`.oshitech.erp.core.network.ApiClient
import `in`.oshitech.erp.core.network.str
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.core.util.PrintHelper
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

/**
 * 100% Native STRE Candidate Portal Login + Dashboard (/api/v1/stre/candidate/login/ & /me/).
 * Zero website pages opened — shows native QR Admit Card & PDF print right in the app!
 */
@Composable
fun StreCandidatePortalScreen(
    api: ApiClient,
    darkTheme: Boolean,
    onForgotRegNo: () -> Unit = {},
    onOpenOnlineExam: (String) -> Unit = {},
    onOpenResult: () -> Unit = {},
    onOpenFeedback: (String) -> Unit = {},
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var regNo by remember { mutableStateOf("") }
    var dobPassword by remember { mutableStateOf("") }
    var captchaId by remember { mutableStateOf("") }
    var captchaSvg by remember { mutableStateOf<String?>(null) }
    var captchaAnswer by remember { mutableStateOf("") }
    var captchaLoading by remember { mutableStateOf(true) }
    var turnstileToken by remember { mutableStateOf("") }
    var turnstileKey by remember { mutableIntStateOf(0) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var candidate by remember { mutableStateOf<JsonObject?>(null) }

    fun loadCaptcha() {
        captchaLoading = true
        scope.launch {
            runCatching { api.fetchCaptcha() }.onSuccess { (id, svg) ->
                captchaId = id; captchaSvg = svg
            }
            captchaLoading = false
        }
    }

    LaunchedEffect(Unit) {
        runCatching { api.getObject("/api/v1/stre/candidate/me/", authenticated = false) }
            .onSuccess { candidate = it }
            .onFailure { loadCaptcha() }
    }

    DataScreenScaffold(
        title = "STRE Candidate",
        subtitle = "Login with Reg No & DOB (DDMMYYYY)",
        onBack = onBack,
        darkTheme = darkTheme
    ) {
        error?.let { ErrorBanner(it) }

        val me = candidate
        if (me == null) {
            OshitechCard(contentPadding = PaddingValues(18.dp)) {
                LabeledTextField(
                    label = "Registration Number *",
                    value = regNo,
                    onValueChange = { regNo = it.uppercase().trim() },
                    placeholder = "e.g. STRE2027-000123",
                    supportingText = "Found in your STRE confirmation email.",
                    leadingIcon = { Icon(Icons.Filled.Badge, contentDescription = null, modifier = Modifier.size(20.dp)) }
                )
                Spacer(Modifier.height(12.dp))
                PasswordTextField(
                    label = "Password (DOB as DDMMYYYY) *",
                    value = dobPassword,
                    onValueChange = { dobPassword = it.filter(Char::isDigit).take(8) },
                    placeholder = "e.g. 15082008",
                    supportingText = "Example: 15 Aug 2008 → 15082008",
                    keyboardOptions = androidx.compose.foundation.text.KeyboardOptions(keyboardType = androidx.compose.ui.text.input.KeyboardType.Number)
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
                Spacer(Modifier.height(14.dp))
                PrimaryButton("Sign In", loading = busy, onClick = {
                    busy = true; error = null
                    scope.launch {
                        try {
                            api.postObject("/api/v1/stre/candidate/login/", buildJsonObject {
                                put("registration_no", regNo.trim())
                                put("password", dobPassword.trim())
                                put("captcha_id", captchaId)
                                put("captcha", captchaAnswer.trim())
                                put("turnstile_token", turnstileToken)
                            }, authenticated = false)
                            candidate = api.getObject("/api/v1/stre/candidate/me/", authenticated = false)
                        } catch (e: Exception) {
                            error = e.message
                            turnstileKey++; turnstileToken = ""
                            loadCaptcha()
                        } finally {
                            busy = false
                        }
                    }
                })
                TextButton(modifier = Modifier.fillMaxWidth().padding(top = 4.dp), onClick = onForgotRegNo) {
                    Text("Forgot Registration Number?")
                }
            }
        } else {
            val rollNo = me.str("roll_no", "Pending")
            val examTitle = me.str("exam_title")
            val examDate = FormatUtils.shortDate(me.str("exam_date"))
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(me.str("full_name"), style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                    StatusPill(me.str("status_label").ifBlank { me.str("status") }, StatusTone.SUCCESS)
                }
                Spacer(Modifier.height(8.dp))
                InfoRow("Registration No", me.str("registration_no"))
                InfoRow("Roll No", rollNo)
                InfoRow("Exam", examTitle)
                InfoRow("Exam Date", examDate)
                InfoRow("Exam Mode", me.str("exam_mode").uppercase())
                if (rollNo.isNotBlank() && rollNo != "Pending") {
                    Spacer(Modifier.height(12.dp))
                    Box(modifier = Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                        QrCodeImage("${BuildConfig.WEB_BASE_URL}/stre/verify/$rollNo", size = 140.dp)
                    }
                    Spacer(Modifier.height(10.dp))
                    OutlinedButton(
                        modifier = Modifier.fillMaxWidth(),
                        onClick = {
                            val html = PrintHelper.admitCardHtml(
                                examName = examTitle,
                                studentName = me.str("full_name"),
                                rollNo = rollNo,
                                dates = examDate,
                                verifyCode = me.str("registration_no")
                            )
                            PrintHelper.printHtml(context, "STRE_AdmitCard_$rollNo", html)
                        }
                    ) {
                        Icon(Icons.Filled.Print, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Print / Save Admit Card PDF")
                    }
                }
                val accessToken = me.str("access_token")
                if (accessToken.isNotBlank() && me.str("exam_mode") == "online" &&
                    me.str("exam_session_status") !in listOf("submitted", "auto_submitted")
                ) {
                    Spacer(Modifier.height(10.dp))
                    PrimaryButton("Start Online Exam", leadingIcon = Icons.Filled.Quiz, onClick = { onOpenOnlineExam(accessToken) })
                }
                Spacer(Modifier.height(10.dp))
                OutlinedButton(modifier = Modifier.fillMaxWidth(), onClick = onOpenResult) {
                    Icon(Icons.Filled.EmojiEvents, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text("Check Published Result")
                }
                if (accessToken.isNotBlank() && me.str("exam_session_status") in listOf("submitted", "auto_submitted")) {
                    Spacer(Modifier.height(8.dp))
                    OutlinedButton(modifier = Modifier.fillMaxWidth(), onClick = { onOpenFeedback(accessToken) }) {
                        Icon(Icons.Filled.RateReview, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Submit Exam Feedback")
                    }
                }
            }

            OutlinedButton(
                modifier = Modifier.fillMaxWidth(),
                onClick = {
                    scope.launch {
                        runCatching { api.postObject("/api/v1/stre/candidate/logout/", buildJsonObject {}, authenticated = false) }
                        candidate = null
                        loadCaptcha()
                    }
                }
            ) { Text("Candidate Sign Out") }
        }
    }
}
