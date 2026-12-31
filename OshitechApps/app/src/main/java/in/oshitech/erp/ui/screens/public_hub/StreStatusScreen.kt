package `in`.oshitech.erp.ui.screens.public_hub

import android.content.Intent
import android.net.Uri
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
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.net.URLEncoder

/**
 * 100% Native match of oshitech.in/stre/status (frontend/src/app/stre/status/page.tsx).
 * Lets students check STRE registration status, payment confirmation, pay pending fee
 * (online checkout / payment link / UPI + UTR), and download Registration PDF, Admit Card,
 * and offline Question Paper study copy.
 */
@Composable
fun StreStatusScreen(
    api: ApiClient,
    darkTheme: Boolean,
    onOpenStreRegister: () -> Unit,
    onOpenOnlineExam: (String) -> Unit = {},
    onOpenPaymentCheckout: (title: String, url: String) -> Unit,
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var regNo by remember { mutableStateOf("") }
    var dob by remember { mutableStateOf("") }
    var captchaId by remember { mutableStateOf("") }
    var captchaSvg by remember { mutableStateOf<String?>(null) }
    var captchaAnswer by remember { mutableStateOf("") }
    var captchaLoading by remember { mutableStateOf(true) }
    var turnstileToken by remember { mutableStateOf("") }
    var turnstileKey by remember { mutableIntStateOf(0) }

    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var reg by remember { mutableStateOf<JsonObject?>(null) }
    var paymentInfo by remember { mutableStateOf<JsonObject?>(null) }

    // Pending fee payment
    var utr by remember { mutableStateOf("") }
    var payBusy by remember { mutableStateOf(false) }
    var payMsg by remember { mutableStateOf<String?>(null) }
    var payError by remember { mutableStateOf<String?>(null) }

    fun loadCaptcha() {
        captchaLoading = true
        captchaAnswer = ""
        scope.launch {
            runCatching { api.getObject("/api/v1/stre/captcha/", authenticated = false) }
                .onSuccess { obj ->
                    captchaId = obj.str("id")
                    captchaSvg = obj.str("svg")
                }
                .onFailure {
                    runCatching { api.fetchCaptcha() }.onSuccess { (id, svg) ->
                        captchaId = id; captchaSvg = svg
                    }
                }
            captchaLoading = false
        }
    }

    LaunchedEffect(Unit) {
        loadCaptcha()
        runCatching { api.getObject("/api/v1/stre/public/", authenticated = false) }
            .onSuccess { paymentInfo = it.obj("payment") }
    }

    fun openStrePdf(endpoint: String, token: String) {
        val url = api.absoluteUrl("$endpoint?token=${URLEncoder.encode(token, "UTF-8")}")
        runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) }
    }

    DataScreenScaffold(
        title = "Check STRE Status",
        subtitle = "Track form, fee payment & admit card",
        onBack = onBack,
        darkTheme = darkTheme
    ) {
        val current = reg
        if (current == null) {
            // Single clean, airy English lookup card — zero clutter!
            OshitechCard(contentPadding = PaddingValues(18.dp)) {
                LabeledTextField(
                    label = "Registration Number *",
                    value = regNo,
                    onValueChange = { regNo = it.uppercase().trim() },
                    placeholder = "e.g. STRE2027-000123",
                    supportingText = "Check status, fee payment & admit card downloads.",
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
                    text = "Check Status",
                    loading = busy,
                    leadingIcon = Icons.Filled.Search,
                    onClick = {
                        val cleanedReg = regNo.trim().uppercase()
                        val dobIso = FormatUtils.dobDisplayToIso(dob)
                        error = when {
                            !Regex("^[A-Z0-9]+-\\d{6}$").matches(cleanedReg) ->
                                "Enter valid registration number, e.g. STRE2027-000123."
                            dobIso == null ->
                                "Enter valid Date of Birth as DD/MM/YYYY (e.g. 14/05/2012)."
                            captchaId.isBlank() || captchaAnswer.trim().length != 5 ->
                                "Type the 5 characters shown in the security image."
                            BuildConfig.TURNSTILE_SITE_KEY.isNotBlank() && turnstileToken.isBlank() ->
                                "Please complete the verification check."
                            else -> null
                        }
                        if (error != null || dobIso == null) return@PrimaryButton
                        busy = true
                        scope.launch {
                            try {
                                reg = api.postObject(
                                    "/api/v1/stre/status/",
                                    buildJsonObject {
                                        put("registration_no", cleanedReg)
                                        put("date_of_birth", dobIso)
                                        put("captcha_id", captchaId)
                                        put("captcha", captchaAnswer.trim())
                                        put("turnstile_token", turnstileToken)
                                    },
                                    authenticated = false
                                )
                            } catch (e: Exception) {
                                error = e.message ?: "No registration found with those details."
                                turnstileToken = ""
                                turnstileKey++
                                loadCaptcha()
                            } finally {
                                busy = false
                            }
                        }
                    }
                )
                TextButton(modifier = Modifier.fillMaxWidth().padding(top = 4.dp), onClick = onOpenStreRegister) {
                    Text("Not registered yet? Register for STRE")
                }
            }
        } else {
            val status = current.str("status")
            val isConfirmed = status == "paid" || status == "admit_card_issued"
            val feeAmt = current.str("amount")
            val feeNum = feeAmt.toDoubleOrNull() ?: 0.0
            val accessToken = current.str("access_token")
            val examMode = current.str("exam_mode", "offline")

            OshitechCard {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Top
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(current.str("full_name", "Candidate"), style = MaterialTheme.typography.titleLarge)
                        Text(
                            current.str("registration_no"),
                            style = MaterialTheme.typography.bodyMedium.copy(fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold),
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                    StatusPill(
                        text = current.str("status_label", status),
                        tone = when {
                            isConfirmed -> StatusTone.SUCCESS
                            status == "cancelled" -> StatusTone.DANGER
                            else -> StatusTone.WARNING
                        }
                    )
                }
                Spacer(Modifier.height(10.dp))
                if (current.str("date_of_birth").isNotBlank()) {
                    InfoRow("Date of Birth", FormatUtils.isoToDobDisplay(current.str("date_of_birth")))
                }
                InfoRow("Exam Mode", if (examMode == "online") "Online (website)" else "Offline (exam centre)")
                InfoRow("Fee Amount", if (feeNum > 0.0) FormatUtils.formatInr(feeAmt) else "No fee due (Free)")
                if (current.str("payment_reference").isNotBlank()) {
                    InfoRow("Payment Ref", current.str("payment_reference"))
                }
                if (isConfirmed) {
                    Spacer(Modifier.height(8.dp))
                    SuccessBanner(
                        if (status == "admit_card_issued") "Confirmed! Your admit card is ready to download below."
                        else "Registration confirmed! Admit card will appear here once issued by the exam cell."
                    )
                }
            }

            // Pending fee payment options
            if (status == "payment_pending" || status == "payment_submitted") {
                val onlinePay = paymentInfo?.bool("online") == true
                val upiId = paymentInfo?.str("upi_id").orEmpty()
                val formUrl = paymentInfo?.str("form_url").orEmpty()
                val payeeName = paymentInfo?.str("payee_name").orEmpty()
                OshitechCard {
                    SectionLabel("Complete Fee Payment")
                    Text("Amount payable: ${FormatUtils.formatInr(feeAmt)}", style = MaterialTheme.typography.titleMedium)
                    payMsg?.let { Spacer(Modifier.height(8.dp)); SuccessBanner(it) }
                    payError?.let { Spacer(Modifier.height(8.dp)); ErrorBanner(it) }
                    if (onlinePay) {
                        Spacer(Modifier.height(10.dp))
                        PrimaryButton("Pay ${FormatUtils.formatInr(feeAmt)} Online", loading = payBusy, onClick = {
                            payBusy = true; payError = null; payMsg = null
                            scope.launch {
                                try {
                                    val order = api.postObject(
                                        "/api/v1/stre/pay/order/",
                                        buildJsonObject { put("token", accessToken) },
                                        authenticated = false
                                    )
                                    val redirectUrl = order.str("redirect_url")
                                    if (redirectUrl.startsWith("https://")) {
                                        onOpenPaymentCheckout("STRE Fee Payment", redirectUrl)
                                        payMsg = "After completing payment, tap Refresh Status below."
                                    } else {
                                        payError = "Use the payment link / UPI option below or pay via oshitech.in/stre/status."
                                    }
                                } catch (e: Exception) {
                                    payError = e.message ?: "Could not start online payment."
                                } finally {
                                    payBusy = false
                                }
                            }
                        })
                    }
                    if (formUrl.startsWith("https://")) {
                        Spacer(Modifier.height(8.dp))
                        OutlinedButton(modifier = Modifier.fillMaxWidth(), onClick = {
                            runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(formUrl))) }
                        }) {
                            Icon(Icons.Filled.OpenInNew, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Open Payment Link")
                        }
                    }
                    if (upiId.isNotBlank()) {
                        Spacer(Modifier.height(8.dp))
                        Text(
                            "Or pay by UPI to $upiId${if (payeeName.isNotBlank()) " ($payeeName)" else ""}. Write ${current.str("registration_no")} in the payment note.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    if (upiId.isNotBlank() || formUrl.isNotBlank()) {
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField(
                            label = "Already paid? Enter Payment ID / UTR",
                            value = utr,
                            onValueChange = { utr = it.uppercase() },
                            placeholder = "e.g. 412345678901",
                            supportingText = "6–30 letters or numbers shown after UPI/link payment."
                        )
                        Spacer(Modifier.height(8.dp))
                        PrimaryButton("Submit UTR for Verification", loading = payBusy, onClick = {
                            val clean = utr.replace("\\s".toRegex(), "").uppercase()
                            if (!Regex("^[A-Z0-9]{6,30}$").matches(clean)) {
                                payError = "Enter a valid Payment ID / UTR (6–30 letters or numbers)."
                                return@PrimaryButton
                            }
                            payBusy = true; payError = null; payMsg = null
                            scope.launch {
                                try {
                                    reg = api.postObject(
                                        "/api/v1/stre/pay/manual/",
                                        buildJsonObject {
                                            put("token", accessToken)
                                            put("reference", clean)
                                        },
                                        authenticated = false
                                    )
                                    payMsg = "Payment ID submitted! The exam cell will verify it and email you."
                                } catch (e: Exception) {
                                    payError = e.message ?: "Could not submit UTR."
                                } finally {
                                    payBusy = false
                                }
                            }
                        })
                    }
                }
            }

            // Downloads card
            if (status != "cancelled" && accessToken.isNotBlank()) {
                OshitechCard {
                    SectionLabel("Exam & Downloads")
                    if (isConfirmed && examMode == "online") {
                        PrimaryButton(
                            text = "Start Online Exam",
                            leadingIcon = Icons.Filled.Quiz,
                            onClick = { onOpenOnlineExam(accessToken) }
                        )
                        Spacer(Modifier.height(8.dp))
                    }
                    OutlinedButton(
                        modifier = Modifier.fillMaxWidth(),
                        onClick = { openStrePdf("/api/v1/stre/registration/download/", accessToken) }
                    ) {
                        Icon(Icons.Filled.PictureAsPdf, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Download Registration PDF")
                    }
                    if (status == "admit_card_issued") {
                        Spacer(Modifier.height(8.dp))
                        OutlinedButton(
                            modifier = Modifier.fillMaxWidth(),
                            onClick = { openStrePdf("/api/v1/stre/admit-card/download/", accessToken) }
                        ) {
                            Icon(Icons.Filled.Badge, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Download Admit Card PDF")
                        }
                    }
                    if (isConfirmed && examMode != "online") {
                        Spacer(Modifier.height(8.dp))
                        OutlinedButton(
                            modifier = Modifier.fillMaxWidth(),
                            onClick = { openStrePdf("/api/v1/stre/question-paper/download/", accessToken) }
                        ) {
                            Icon(Icons.Filled.Description, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Download Question Paper (Study Copy)")
                        }
                    }
                    Spacer(Modifier.height(8.dp))
                    OutlinedButton(
                        modifier = Modifier.fillMaxWidth(),
                        onClick = {
                            scope.launch {
                                runCatching {
                                    api.postObject(
                                        "/api/v1/stre/status/",
                                        buildJsonObject { put("token", accessToken) },
                                        authenticated = false
                                    )
                                }.onSuccess {
                                    reg = it
                                    payMsg = "Status refreshed."
                                }.onFailure {
                                    payError = it.message ?: "Could not refresh status."
                                }
                            }
                        }
                    ) {
                        Icon(Icons.Filled.Refresh, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Refresh Status")
                    }
                }
            }

            TextButton(
                modifier = Modifier.fillMaxWidth(),
                onClick = {
                    reg = null
                    payMsg = null
                    payError = null
                    turnstileToken = ""
                    turnstileKey++
                    loadCaptcha()
                }
            ) { Text("Check another registration") }
        }
    }
}
