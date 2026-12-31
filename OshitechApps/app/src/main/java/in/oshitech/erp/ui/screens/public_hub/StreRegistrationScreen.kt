package `in`.oshitech.erp.ui.screens.public_hub

import android.content.Intent
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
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
import `in`.oshitech.erp.core.util.OshitechConstants
import `in`.oshitech.erp.core.util.PrintHelper
import `in`.oshitech.erp.ui.components.*
import `in`.oshitech.erp.ui.screens.auth.AppDropdownField
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody

/**
 * Exact 1:1 native mobile match of oshitech.in/stre (frontend/src/app/stre/page.tsx).
 * Zero invented fields, zero dropped fields:
 *  - Exam banner from GET /api/v1/stre/public/
 *  - 01 Student Details (incl. Email OTP, DOB, Gender, Caste, State, Qualification, Slot, Mode, School/College, Address, Subject)
 *  - 02 Interests & Goals (Subject Interest optional, Hobbies & Interests multi-select + custom skill, Aim of Life)
 *  - 03 Documents (ID proof type & number, Photo required, Signature optional)
 *  - Captcha (/api/v1/stre/captcha/) + Cloudflare Turnstile
 *  - Multipart submit to POST /api/v1/stre/register/
 *  - Confirmation card + Online payment / Payment Link / UPI + UTR submission + A4 Print/PDF slip
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun StreRegistrationScreen(
    api: ApiClient,
    darkTheme: Boolean,
    onOpenCheckStatus: () -> Unit = {},
    onOpenCandidatePortal: () -> Unit,
    onOpenPaymentCheckout: (title: String, url: String) -> Unit,
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    val infoState = rememberAsyncData { api.getObject("/api/v1/stre/public/", authenticated = false) }
    val info = infoState.data
    val exam = info?.obj("exam")
    val slots = info?.arr("slots").orEmpty()
    val payment = info?.obj("payment")
    val interestOptions = info?.strList("interest_options")?.takeIf { it.isNotEmpty() }
        ?: OshitechConstants.STRE_DEFAULT_INTERESTS

    // 01 · Student Details
    var firstName by remember { mutableStateOf("") }
    var lastName by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var otpSent by remember { mutableStateOf(false) }
    var otpCode by remember { mutableStateOf("") }
    var emailToken by remember { mutableStateOf("") }
    var otpBusy by remember { mutableStateOf(false) }
    var otpStatus by remember { mutableStateOf<String?>(null) }
    var mobile by remember { mutableStateOf("") }
    var dob by remember { mutableStateOf("") }
    var fatherName by remember { mutableStateOf("") }
    var gender by remember { mutableStateOf("") }
    var casteCategory by remember { mutableStateOf("") }
    var stateCode by remember { mutableStateOf("") }
    var classLevel by remember { mutableStateOf("") }
    var slotId by remember { mutableStateOf("") }
    var examMode by remember { mutableStateOf("offline") }
    var schoolName by remember { mutableStateOf("") }
    var address by remember { mutableStateOf("") }
    var subject by remember { mutableStateOf("") }

    // 02 · Interests & Goals
    var subjectInterest by remember { mutableStateOf("") }
    var selectedInterests by remember { mutableStateOf<List<String>>(emptyList()) }
    var customSkill by remember { mutableStateOf("") }
    var showCustomSkill by remember { mutableStateOf(false) }
    var aimOfLife by remember { mutableStateOf("") }

    // 03 · Documents
    var idProofType by remember { mutableStateOf("aadhaar") }
    var idProofNumber by remember { mutableStateOf("") }
    var photoUri by remember { mutableStateOf<Uri?>(null) }
    var signatureUri by remember { mutableStateOf<Uri?>(null) }

    // Security
    var captchaId by remember { mutableStateOf("") }
    var captchaSvg by remember { mutableStateOf<String?>(null) }
    var captchaAnswer by remember { mutableStateOf("") }
    var captchaLoading by remember { mutableStateOf(true) }
    var turnstileToken by remember { mutableStateOf("") }
    var turnstileKey by remember { mutableIntStateOf(0) }

    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var submittedReg by remember { mutableStateOf<JsonObject?>(null) }

    // Post-registration payment state
    var utr by remember { mutableStateOf("") }
    var payBusy by remember { mutableStateOf(false) }
    var payMsg by remember { mutableStateOf<String?>(null) }
    var payError by remember { mutableStateOf<String?>(null) }

    val photoPicker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) photoUri = uri
    }
    val signaturePicker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) signatureUri = uri
    }

    fun loadCaptcha() {
        captchaLoading = true
        scope.launch {
            runCatching { api.getObject("/api/v1/stre/captcha/", authenticated = false) }
                .onSuccess { obj ->
                    captchaId = obj.str("id")
                    captchaSvg = obj.str("svg")
                }
                .onFailure {
                    runCatching { api.fetchCaptcha() }.onSuccess { (id, svg) ->
                        captchaId = id
                        captchaSvg = svg
                    }
                }
            captchaLoading = false
        }
    }

    LaunchedEffect(Unit) { loadCaptcha() }

    // -------------------- Confirmation View (matches oshitech.in/stre done state)
    val done = submittedReg
    if (done != null) {
        val status = done.str("status")
        val isPaidOrIssued = status == "paid" || status == "admit_card_issued"
        val feeAmt = done.str("amount")
        val feeNum = feeAmt.toDoubleOrNull() ?: 0.0
        val accessToken = done.str("access_token")
        val regNo = done.str("registration_no")
        val onlinePayEnabled = payment?.bool("online") == true
        val upiId = payment?.str("upi_id").orEmpty()
        val formUrl = payment?.str("form_url").orEmpty()
        val payeeName = payment?.str("payee_name").orEmpty()

        Scaffold(containerColor = MaterialTheme.colorScheme.background) { pad ->
            Column(modifier = Modifier.fillMaxSize().padding(bottom = pad.calculateBottomPadding())) {
                GradientHeroHeader(
                    title = if (isPaidOrIssued) "Registration Confirmed" else "One Step Left — Pay Fee",
                    subtitle = if (isPaidOrIssued) "STRE Registration #$regNo" else "Pay the fee to confirm #$regNo",
                    darkTheme = darkTheme,
                    onBack = onBack
                )
                LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                item {
                    OshitechCard {
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                            Column {
                                Text("Registration Number", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                Text(regNo, style = MaterialTheme.typography.titleLarge.copy(fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold))
                            }
                            StatusPill(
                                text = done.str("status_label", status),
                                tone = if (isPaidOrIssued) StatusTone.SUCCESS else StatusTone.WARNING
                            )
                        }
                        Spacer(Modifier.height(10.dp))
                        InfoRow("Candidate", done.str("full_name"))
                        InfoRow("Exam", done.str("exam_title"))
                        InfoRow("Subject", done.str("subject"))
                        if (done.str("slot_label").isNotBlank()) InfoRow("Exam Slot", done.str("slot_label"))
                        if (done.str("roll_no").isNotBlank()) InfoRow("Roll No", done.str("roll_no"))
                        InfoRow("Amount", if (feeNum > 0.0) FormatUtils.formatInr(feeAmt) else "Free")
                    }
                }

                // Fee Payment Card (when pending/submitted)
                if (status == "payment_pending" || status == "payment_submitted") {
                    item {
                        OshitechCard {
                            SectionLabel("Fee Payment")
                            Text(
                                if (feeNum > 0.0) "Fee payable: ${FormatUtils.formatInr(feeAmt)}" else "Pending verification",
                                style = MaterialTheme.typography.titleMedium
                            )
                            payMsg?.let { Spacer(Modifier.height(8.dp)); SuccessBanner(it) }
                            payError?.let { Spacer(Modifier.height(8.dp)); ErrorBanner(it) }

                            if (onlinePayEnabled) {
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
                                                payMsg = "Complete payment in the checkout window, then refresh your status in Candidate Portal."
                                            } else {
                                                payError = "Online checkout requires browser SDK. Use the payment link / UPI option below or open Candidate Status on oshitech.in."
                                            }
                                        } catch (e: Exception) {
                                            payError = e.message ?: "Could not start payment."
                                        } finally {
                                            payBusy = false
                                        }
                                    }
                                })
                            }

                            if (formUrl.startsWith("https://")) {
                                Spacer(Modifier.height(10.dp))
                                OutlinedButton(
                                    modifier = Modifier.fillMaxWidth(),
                                    onClick = {
                                        runCatching {
                                            context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(formUrl)))
                                        }
                                    }
                                ) {
                                    Icon(Icons.Filled.OpenInNew, contentDescription = null, modifier = Modifier.size(16.dp))
                                    Spacer(Modifier.width(6.dp))
                                    Text("Open Payment Link")
                                }
                            }

                            if (upiId.isNotBlank()) {
                                Spacer(Modifier.height(10.dp))
                                Text(
                                    "Or pay by UPI to $upiId${if (payeeName.isNotBlank()) " ($payeeName)" else ""}. Put $regNo in the payment note.",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }

                            if (upiId.isNotBlank() || formUrl.isNotBlank()) {
                                Spacer(Modifier.height(12.dp))
                                LabeledTextField(
                                    label = "Already paid? Enter Payment ID / UTR",
                                    value = utr,
                                    onValueChange = { utr = it.uppercase() },
                                    placeholder = "e.g. 412345678901"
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
                                            val updated = api.postObject(
                                                "/api/v1/stre/pay/manual/",
                                                buildJsonObject {
                                                    put("token", accessToken)
                                                    put("reference", clean)
                                                },
                                                authenticated = false
                                            )
                                            submittedReg = updated
                                            payMsg = "Payment ID submitted. The exam cell will verify it and email you."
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
                }

                item {
                    OshitechCard {
                        Text(
                            "Keep your registration number safe. Once the exam cell enables candidate portal login, sign in using your registration number and date of birth (DDMMYYYY).",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Spacer(Modifier.height(12.dp))
                        OutlinedButton(
                            modifier = Modifier.fillMaxWidth(),
                            onClick = {
                                val classLabel = OshitechConstants.STRE_REGISTRATION_LEVELS.firstOrNull { it.first == classLevel }?.second ?: classLevel
                                val html = PrintHelper.streAcknowledgementHtml(
                                    examTitle = exam?.str("title").orEmpty().ifBlank { done.str("exam_title") },
                                    examCode = exam?.str("code").orEmpty(),
                                    registrationNo = regNo,
                                    fullName = done.str("full_name"),
                                    fatherName = fatherName,
                                    dob = dob,
                                    mobile = done.str("mobile"),
                                    email = done.str("email"),
                                    subject = done.str("subject"),
                                    classLevel = classLabel,
                                    schoolName = schoolName,
                                    statusLabel = done.str("status_label", status),
                                    rollNo = done.str("roll_no"),
                                    amount = if (feeNum > 0.0) FormatUtils.formatInr(feeAmt) else "Free",
                                    examMode = done.str("exam_mode", examMode),
                                    slotLabel = done.str("slot_label")
                                )
                                PrintHelper.printHtml(context, "STRE_$regNo", html)
                            }
                        ) {
                            Icon(Icons.Filled.Print, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Download / Print PDF Slip")
                        }
                        Spacer(Modifier.height(8.dp))
                        PrimaryButton("Check Status & Downloads", onClick = onOpenCheckStatus)
                        Spacer(Modifier.height(8.dp))
                        OutlinedButton(modifier = Modifier.fillMaxWidth(), onClick = onOpenCandidatePortal) {
                            Text("Open Candidate Portal")
                        }
                    }
                }
                }
            }
        }
        return
    }

    // -------------------- Registration Form
    Scaffold(containerColor = MaterialTheme.colorScheme.background) { pad ->
        Column(modifier = Modifier.fillMaxSize().padding(bottom = pad.calculateBottomPadding())) {
            GradientHeroHeader(
                title = "STRE Registration",
                subtitle = "Student Talent Recognition Exam only",
                darkTheme = darkTheme,
                onBack = onBack
            )
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {

            if (infoState.loading) {
                item {
                    OshitechCard {
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            CircularProgressIndicator(modifier = Modifier.size(20.dp), strokeWidth = 2.dp)
                            Text("Loading exam details...", style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                }
            } else if (infoState.error != null) {
                item {
                    ErrorBanner(infoState.error ?: "Could not load exam details.")
                    Spacer(Modifier.height(8.dp))
                    OutlinedButton(onClick = infoState.reload, modifier = Modifier.fillMaxWidth()) { Text("Retry") }
                }
            } else if (exam == null) {
                item {
                    OshitechCard {
                        StatusPill("Registration Closed", StatusTone.WARNING)
                        Spacer(Modifier.height(8.dp))
                        Text(
                            "Registration is closed right now. Please check back later for the next STRE exam.",
                            style = MaterialTheme.typography.bodyMedium
                        )
                    }
                }
            } else {
                // Exam summary banner
                item {
                    OshitechCard {
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Top) {
                            Text(exam.str("title", "STRE Exam"), style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                            Spacer(Modifier.width(8.dp))
                            StatusPill("Open", StatusTone.SUCCESS)
                        }
                        Spacer(Modifier.height(8.dp))
                        val note = exam.str("exam_date_note")
                        val dateText = FormatUtils.shortDate(exam.str("exam_date")) + if (note.isNotBlank()) " ($note)" else ""
                        InfoRow("Exam Date", dateText)
                        InfoRow("Registration Closes", FormatUtils.shortDate(exam.str("last_date")))
                        val feeVal = exam.str("fee").toDoubleOrNull() ?: 0.0
                        InfoRow("Fee", if (feeVal > 0.0) FormatUtils.formatInr(exam.str("fee")) else "Free")
                        if (exam.str("exam_time").isNotBlank()) InfoRow("Time", exam.str("exam_time"))
                    }
                }

                // 01 · Student Details
                item {
                    OshitechCard {
                        SectionLabel("01 · Student Details")
                        LabeledTextField(
                            "First Name *",
                            firstName,
                            { firstName = it },
                            placeholder = "e.g. Aarav",
                            supportingText = "Enter name as printed on your school ID card."
                        )
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField(
                            "Last Name *",
                            lastName,
                            { lastName = it },
                            placeholder = "e.g. Sharma"
                        )
                        Spacer(Modifier.height(12.dp))

                        EmailOtpVerifySection(
                            email = email,
                            onEmailChange = { email = it },
                            emailToken = emailToken,
                            onEmailTokenChange = { emailToken = it },
                            placeholder = "e.g. student.name@gmail.com",
                            helperText = "Your Registration Number, payment receipt & admit card will be sent here.",
                            onSendOtp = { clean ->
                                val res = api.postObject(
                                    "/api/v1/stre/otp/send/",
                                    buildJsonObject { put("email", clean) },
                                    authenticated = false
                                )
                                res.str("detail").ifBlank { "OTP sent! Check your Inbox and Spam folder." } to res.int("resend_after", 60)
                            },
                            onVerifyOtp = { clean, code ->
                                val res = api.postObject(
                                    "/api/v1/stre/otp/verify/",
                                    buildJsonObject {
                                        put("email", clean)
                                        put("code", code)
                                    },
                                    authenticated = false
                                )
                                res.str("email_token")
                            }
                        )

                        Spacer(Modifier.height(12.dp))
                        LabeledTextField(
                            label = "Mobile Number *",
                            value = mobile,
                            onValueChange = { mobile = it.filter(Char::isDigit).take(10) },
                            placeholder = "10-digit number, e.g. 9876543210",
                            supportingText = "Exam updates & important alerts use this number.",
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone)
                        )
                        Spacer(Modifier.height(10.dp))
                        DobInputField(
                            label = "Date of Birth *",
                            value = dob,
                            onValueChange = { dob = it },
                            placeholder = "DD/MM/YYYY (e.g. 14/05/2012)",
                            supportingText = "Used to check status & as candidate password (DDMMYYYY)."
                        )
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Father's Name *", fatherName, { fatherName = it }, placeholder = "e.g. Rajesh Sharma")
                        Spacer(Modifier.height(10.dp))
                        AppDropdownField("Gender *", OshitechConstants.STRE_GENDERS, gender, "Select Gender") { gender = it }
                        Spacer(Modifier.height(10.dp))
                        AppDropdownField("Caste Category *", OshitechConstants.CASTE_CATEGORIES, casteCategory, "Select Category") { casteCategory = it }
                        Spacer(Modifier.height(10.dp))
                        AppDropdownField("State *", OshitechConstants.INDIAN_STATES, stateCode, "Select State") { stateCode = it }
                        Spacer(Modifier.height(10.dp))
                        AppDropdownField("Qualification * (Class 3+)", OshitechConstants.STRE_REGISTRATION_LEVELS, classLevel, "Select Qualification") { classLevel = it }

                        if (slots.isNotEmpty()) {
                            Spacer(Modifier.height(10.dp))
                            AppDropdownField(
                                label = "Exam Slot *",
                                options = slots.map { s ->
                                    val time = s.str("slot_time")
                                    s.str("id") to (s.str("label") + if (time.isNotBlank()) " — $time" else "")
                                },
                                selectedKey = slotId,
                                placeholder = "Select Slot"
                            ) { slotId = it }
                        }

                        if (exam.str("online_window_start").isNotBlank()) {
                            Spacer(Modifier.height(10.dp))
                            AppDropdownField("Exam Mode *", OshitechConstants.STRE_EXAM_MODES, examMode, "Select Exam Mode") { examMode = it }
                        }

                        Spacer(Modifier.height(10.dp))
                        LabeledTextField(
                            label = "${OshitechConstants.streSchoolFieldLabel(classLevel)} *",
                            value = schoolName,
                            onValueChange = { schoolName = it },
                            placeholder = if (classLevel in OshitechConstants.STRE_COLLEGE_LEVELS) "e.g. Banaras Hindu University" else "e.g. Kendriya Vidyalaya BHU"
                        )
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField(
                            label = "Address *",
                            value = address,
                            onValueChange = { address = it },
                            placeholder = "House No., Street, Area, City, District, PIN Code",
                            singleLine = false
                        )
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Subject *", subject, { subject = it }, placeholder = "e.g. Mathematics")
                    }
                }

                // 02 · Interests & Goals
                item {
                    OshitechCard {
                        SectionLabel("02 · Interests & Goals")
                        LabeledTextField("Subject Interest (Optional)", subjectInterest, { subjectInterest = it }, placeholder = "e.g. Algebra, Physics Experiments")
                        Spacer(Modifier.height(10.dp))
                        Text("Hobbies & Interests * (select one or more)", style = MaterialTheme.typography.labelMedium)
                        Spacer(Modifier.height(6.dp))
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            val allChoices = (interestOptions + selectedInterests).distinct()
                            allChoices.forEach { item ->
                                val selected = item in selectedInterests
                                FilterChip(
                                    selected = selected,
                                    onClick = {
                                        selectedInterests = if (selected) selectedInterests - item else selectedInterests + item
                                    },
                                    label = { Text(item) }
                                )
                            }
                            FilterChip(
                                selected = showCustomSkill,
                                onClick = { showCustomSkill = !showCustomSkill },
                                label = { Text("+ Add own skill") }
                            )
                        }
                        if (showCustomSkill) {
                            Spacer(Modifier.height(8.dp))
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                                OutlinedTextField(
                                    value = customSkill,
                                    onValueChange = { customSkill = it },
                                    placeholder = { Text("e.g. Chess") },
                                    singleLine = true,
                                    modifier = Modifier.weight(1f)
                                )
                                Button(
                                    enabled = customSkill.trim().length >= 2,
                                    onClick = {
                                        val skill = customSkill.trim().replace("\\s+".toRegex(), " ")
                                        if (selectedInterests.none { it.equals(skill, true) }) {
                                            selectedInterests = selectedInterests + skill
                                        }
                                        customSkill = ""
                                        showCustomSkill = false
                                    }
                                ) { Text("Add") }
                            }
                        }
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField(
                            label = "Aim Of Life *",
                            value = aimOfLife,
                            onValueChange = { aimOfLife = it },
                            placeholder = "What do you want to become, and why?",
                            singleLine = false
                        )
                    }
                }

                // 03 · Documents
                item {
                    OshitechCard {
                        SectionLabel("03 · Documents")
                        AppDropdownField("Identity Document Type *", OshitechConstants.STRE_ID_PROOF_TYPES, idProofType, "Select Document Type") {
                            idProofType = it
                            if (it == "aadhaar") idProofNumber = idProofNumber.filter(Char::isDigit).take(12)
                        }
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField(
                            label = "${OshitechConstants.streIdProofLabel(idProofType)} Number *",
                            value = idProofNumber,
                            onValueChange = {
                                idProofNumber = if (idProofType == "aadhaar") it.filter(Char::isDigit).take(12) else it.take(100)
                            },
                            placeholder = if (idProofType == "aadhaar") "12-digit Aadhaar number" else "Enter ID number",
                            keyboardOptions = KeyboardOptions(keyboardType = if (idProofType == "aadhaar") KeyboardType.Number else KeyboardType.Text)
                        )
                        Text(
                            "Stored encrypted. Only the last 4 characters appear on the admit card.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(top = 4.dp)
                        )
                        Spacer(Modifier.height(12.dp))
                        FileUploadPickerCard(
                            title = "Passport-Size Photo *",
                            hint = "Clear front-facing photo (JPG / PNG). Printed on your STRE admit card.",
                            selectedUri = photoUri,
                            isPdf = false,
                            required = true,
                            onPick = { photoPicker.launch("image/*") },
                            onClear = { photoUri = null }
                        )
                        Spacer(Modifier.height(10.dp))
                        FileUploadPickerCard(
                            title = "Candidate Signature",
                            hint = "Sign clearly on white paper and click a photo (optional).",
                            selectedUri = signatureUri,
                            isPdf = false,
                            required = false,
                            widePreview = true,
                            onPick = { signaturePicker.launch("image/*") },
                            onClear = { signatureUri = null }
                        )
                    }
                }

                // Security & Submit
                item {
                    OshitechCard(contentPadding = PaddingValues(18.dp)) {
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
                        error?.let { Spacer(Modifier.height(10.dp)); ErrorBanner(it) }
                        Spacer(Modifier.height(14.dp))
                        PrimaryButton(
                            text = "Register for STRE",
                            loading = busy,
                            onClick = {
                                error = when {
                                    firstName.trim().length < 2 -> "Enter your first name."
                                    lastName.trim().length < 2 -> "Enter your last name."
                                    emailToken.isBlank() -> "Please verify your email with the OTP first."
                                    mobile.length != 10 -> "Enter a valid 10-digit mobile number."
                                    !FormatUtils.isValidIsoDate(FormatUtils.dobDisplayToIso(dob).orEmpty()) -> "Enter a valid Date of Birth as DD/MM/YYYY (e.g. 14/05/2012)."
                                    fatherName.trim().length < 2 -> "Enter your father's name."
                                    gender.isBlank() -> "Select your gender."
                                    casteCategory.isBlank() -> "Select your caste category."
                                    stateCode.isBlank() -> "Select your state."
                                    classLevel.isBlank() -> "Select your class or qualification (Class 3+)."
                                    slots.isNotEmpty() && slotId.isBlank() -> "Select an exam slot."
                                    schoolName.trim().length < 3 -> "Enter your ${OshitechConstants.streSchoolFieldLabel(classLevel).lowercase()}."
                                    address.trim().length < 10 -> "Enter your full address (house, area, city, PIN code)."
                                    subject.trim().length < 2 -> "Enter your subject, e.g. Mathematics."
                                    selectedInterests.isEmpty() -> "Choose at least one interest or add your own skill."
                                    aimOfLife.trim().length < 5 -> "Write a few words about your aim in life."
                                    idProofNumber.trim().isEmpty() -> "Enter the identity document number."
                                    idProofType == "aadhaar" && !Regex("^\\d{12}$").matches(idProofNumber) -> "Aadhaar number must have exactly 12 digits."
                                    photoUri == null -> "Upload your passport-size photo."
                                    captchaId.isBlank() || captchaAnswer.trim().length != 5 -> "Enter the 5-character security code."
                                    BuildConfig.TURNSTILE_SITE_KEY.isNotBlank() && turnstileToken.isBlank() -> "Complete the verification check."
                                    else -> null
                                }
                                if (error != null) return@PrimaryButton

                                busy = true
                                scope.launch {
                                    val dobIso = FormatUtils.dobDisplayToIso(dob) ?: run {
                                        error = "Enter a valid Date of Birth as DD/MM/YYYY."
                                        busy = false
                                        return@launch
                                    }
                                    try {
                                        val form = MultipartBody.Builder().setType(MultipartBody.FORM)
                                            .addFormDataPart("first_name", firstName.trim())
                                            .addFormDataPart("last_name", lastName.trim())
                                            .addFormDataPart("email", email.trim().lowercase())
                                            .addFormDataPart("mobile", mobile.trim())
                                            .addFormDataPart("date_of_birth", dobIso)
                                            .addFormDataPart("father_name", fatherName.trim())
                                            .addFormDataPart("gender", gender)
                                            .addFormDataPart("caste_category", casteCategory)
                                            .addFormDataPart("state_code", stateCode)
                                            .addFormDataPart("class_level", classLevel)
                                            .addFormDataPart("school_name", schoolName.trim())
                                            .addFormDataPart("address", address.trim())
                                            .addFormDataPart("subject", subject.trim())
                                            .addFormDataPart("subject_interest", subjectInterest.trim())
                                            .addFormDataPart("aim_of_life", aimOfLife.trim())
                                            .addFormDataPart("id_proof_type", idProofType)
                                            .addFormDataPart("id_proof_number", idProofNumber.trim())
                                            .addFormDataPart("exam_mode", if (exam.str("online_window_start").isNotBlank()) examMode else "offline")
                                            .addFormDataPart("email_token", emailToken)
                                            .addFormDataPart("captcha_id", captchaId)
                                            .addFormDataPart("captcha", captchaAnswer.trim())
                                            .addFormDataPart("turnstile_token", turnstileToken)
                                        if (slotId.isNotBlank()) form.addFormDataPart("slot", slotId)
                                        selectedInterests.forEach { form.addFormDataPart("interests", it) }

                                        photoUri?.let { uri ->
                                            val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                                            val mime = context.contentResolver.getType(uri) ?: "image/jpeg"
                                            if (bytes != null) form.addFormDataPart("photo", "photo.jpg", bytes.toRequestBody(mime.toMediaTypeOrNull()))
                                        }
                                        signatureUri?.let { uri ->
                                            val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                                            val mime = context.contentResolver.getType(uri) ?: "image/jpeg"
                                            if (bytes != null) form.addFormDataPart("signature", "signature.jpg", bytes.toRequestBody(mime.toMediaTypeOrNull()))
                                        }

                                        submittedReg = api.postMultipart("/api/v1/stre/register/", form.build(), authenticated = false)
                                    } catch (e: Exception) {
                                        error = e.message ?: "Registration failed. Try again."
                                        if (error?.contains("email", ignoreCase = true) == true) emailToken = ""
                                        turnstileToken = ""
                                        turnstileKey++
                                        loadCaptcha()
                                    } finally {
                                        busy = false
                                    }
                                }
                            }
                        )
                    }
                    Spacer(Modifier.navigationBarsPadding())
                }
            }
            }
        }
    }
}
