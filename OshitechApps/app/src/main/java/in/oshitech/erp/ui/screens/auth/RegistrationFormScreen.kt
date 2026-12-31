package `in`.oshitech.erp.ui.screens.auth

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import `in`.oshitech.erp.BuildConfig
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.OshitechConstants
import `in`.oshitech.erp.core.util.PrintHelper
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.net.URLEncoder

/** Dropdown selector matching website <select> controls cleanly on mobile. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AppDropdownField(
    label: String,
    options: List<Pair<String, String>>,
    selectedKey: String,
    placeholder: String,
    onSelect: (String) -> Unit
) {
    var expanded by remember { mutableStateOf(false) }
    val selectedLabel = options.firstOrNull { it.first == selectedKey }?.second.orEmpty()

    Column(modifier = Modifier.fillMaxWidth()) {
        Text(label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.padding(bottom = 6.dp))
        ExposedDropdownMenuBox(expanded = expanded, onExpandedChange = { expanded = !expanded }) {
            OutlinedTextField(
                value = selectedLabel,
                onValueChange = {},
                readOnly = true,
                placeholder = { Text(placeholder, color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f)) },
                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
                modifier = Modifier.fillMaxWidth().menuAnchor(MenuAnchorType.PrimaryNotEditable),
                shape = RoundedCornerShape(14.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = MaterialTheme.colorScheme.primary,
                    unfocusedBorderColor = MaterialTheme.colorScheme.outline,
                    focusedContainerColor = MaterialTheme.colorScheme.surface,
                    unfocusedContainerColor = MaterialTheme.colorScheme.background
                )
            )
            ExposedDropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
                options.forEach { (key, text) ->
                    DropdownMenuItem(
                        text = { Text(text) },
                        onClick = {
                            onSelect(key)
                            expanded = false
                        }
                    )
                }
            }
        }
    }
}

/**
 * Exact 1:1 native mobile match of oshitech.in RegistrationForm.tsx!
 * Zero invented fields, zero missing fields — same 3 sections, school search,
 * email OTP, photo/PDF upload, captcha, Turnstile, and A4 approval slip.
 */
@Composable
fun FullRegistrationFormScreen(
    role: String,
    api: ApiClient,
    darkTheme: Boolean,
    onGoToLogin: (String) -> Unit,
    onBack: () -> Unit
) {
    val isStudent = role == "student"
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    // Section 01 — School search
    var schoolQuery by remember { mutableStateOf("") }
    var schoolsList by remember { mutableStateOf<List<JsonObject>>(emptyList()) }
    var selectedSchoolId by remember { mutableStateOf("") }
    var selectedSchoolName by remember { mutableStateOf("") }
    var courses by remember { mutableStateOf<List<JsonObject>>(emptyList()) }
    var academicYears by remember { mutableStateOf<List<JsonObject>>(emptyList()) }
    var loadingSchool by remember { mutableStateOf(false) }

    // Section 02 — Common profile & OTP
    var firstName by remember { mutableStateOf("") }
    var lastName by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var otpSent by remember { mutableStateOf(false) }
    var otpCode by remember { mutableStateOf("") }
    var emailToken by remember { mutableStateOf("") }
    var otpBusy by remember { mutableStateOf(false) }
    var otpStatus by remember { mutableStateOf<String?>(null) }
    var password by remember { mutableStateOf("") }
    var showPassword by remember { mutableStateOf(false) }
    var photoUri by remember { mutableStateOf<Uri?>(null) }
    var dob by remember { mutableStateOf("") }
    var gender by remember { mutableStateOf("") }
    var casteCategory by remember { mutableStateOf("") }
    var stateCode by remember { mutableStateOf("") }

    // Student fields
    var classLevel by remember { mutableStateOf("") }
    var fatherName by remember { mutableStateOf("") }
    var motherName by remember { mutableStateOf("") }
    var guardianPhone by remember { mutableStateOf("") }
    var studentPhone by remember { mutableStateOf("") }
    var aadhaar by remember { mutableStateOf("") }
    var address by remember { mutableStateOf("") }
    var courseId by remember { mutableStateOf("") }
    var academicYearId by remember { mutableStateOf("") }

    // Teacher fields
    var teacherPhone by remember { mutableStateOf("") }
    var qualification by remember { mutableStateOf("") }
    var experience by remember { mutableStateOf("") }
    var teachingSubjects by remember { mutableStateOf("") }
    var teachingMedium by remember { mutableStateOf("") }
    var previousSchool by remember { mutableStateOf("") }
    var permanentAddress by remember { mutableStateOf("") }
    var certificateUri by remember { mutableStateOf<Uri?>(null) }
    var selectedTeacherClasses by remember { mutableStateOf<Set<String>>(emptySet()) }
    var selectedSchoolCourses by remember { mutableStateOf<Set<String>>(emptySet()) }

    // Captcha & Turnstile
    var captchaId by remember { mutableStateOf("") }
    var captchaSvg by remember { mutableStateOf<String?>(null) }
    var captchaAnswer by remember { mutableStateOf("") }
    var captchaLoading by remember { mutableStateOf(true) }
    var turnstileToken by remember { mutableStateOf("") }
    var turnstileKey by remember { mutableIntStateOf(0) }

    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var submittedRef by remember { mutableStateOf<String?>(null) }
    var submittedMsg by remember { mutableStateOf<String?>(null) }

    val photoPicker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) photoUri = uri
    }
    val certPicker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) certificateUri = uri
    }

    fun loadCaptcha() {
        captchaLoading = true
        scope.launch {
            runCatching { api.fetchCaptcha() }.onSuccess { (id, svg) ->
                captchaId = id; captchaSvg = svg
            }
            captchaLoading = false
        }
    }

    LaunchedEffect(Unit) { loadCaptcha() }

    // Live school search matching RegistrationForm.tsx (2+ letters)
    LaunchedEffect(schoolQuery, selectedSchoolId) {
        if (selectedSchoolId.isNotBlank() || schoolQuery.trim().length < 2) {
            schoolsList = emptyList()
            return@LaunchedEffect
        }
        delay(300)
        runCatching {
            val q = URLEncoder.encode(schoolQuery.trim(), "UTF-8")
            api.getObject("/api/v1/auth/registration-options/?role=$role&q=$q", authenticated = false)
        }.onSuccess { res ->
            schoolsList = res.arr("schools").take(5)
        }
    }

    fun pickSchool(id: String, name: String) {
        selectedSchoolId = id
        selectedSchoolName = name
        schoolQuery = name
        schoolsList = emptyList()
        loadingSchool = true
        scope.launch {
            runCatching {
                api.getObject("/api/v1/auth/registration-options/?role=$role&school_id=${URLEncoder.encode(id, "UTF-8")}", authenticated = false)
            }.onSuccess { res ->
                courses = res.arr("courses")
                academicYears = res.arr("academic_years")
            }
            loadingSchool = false
        }
    }

    Column(modifier = Modifier.fillMaxSize()) {
        GradientHeroHeader(
            title = if (isStudent) "Student Registration" else "Teacher Application",
            subtitle = if (isStudent) "Register as a student" else "Apply to join your school",
            badgeIcon = if (isStudent) Icons.Filled.School else Icons.Filled.CastForEducation,
            onBack = onBack,
            darkTheme = darkTheme
        )

        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 16.dp, bottom = 36.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            if (submittedRef != null) {
                item {
                    OshitechCard(contentPadding = PaddingValues(20.dp)) {
                        SuccessBanner(submittedMsg.orEmpty())
                        Spacer(Modifier.height(10.dp))
                        InfoRow("Reference ID", submittedRef.orEmpty())
                        InfoRow("School", selectedSchoolName.ifBlank { schoolQuery.trim() })
                        InfoRow("Applicant", "$firstName $lastName".trim())
                        InfoRow("Email", email)
                        Spacer(Modifier.height(12.dp))
                        OutlinedButton(
                            modifier = Modifier.fillMaxWidth(),
                            onClick = {
                                val html = PrintHelper.idCardHtml(
                                    schoolName = selectedSchoolName.ifBlank { schoolQuery.trim() },
                                    holderName = "$firstName $lastName".trim(),
                                    referenceNo = submittedRef.orEmpty(),
                                    issuedOn = dob.ifBlank { "Pending" },
                                    validUntil = "Pending Approval",
                                    verifyCode = submittedRef.orEmpty()
                                )
                                PrintHelper.printHtml(context, "Application_$submittedRef", html)
                            }
                        ) {
                            Icon(Icons.Filled.Print, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Download / Print Approval Slip PDF")
                        }
                        Spacer(Modifier.height(8.dp))
                        PrimaryButton(
                            text = if (isStudent) "Go to Student Login" else "Go to Teacher Login",
                            onClick = { onGoToLogin(role) }
                        )
                    }
                    Spacer(Modifier.navigationBarsPadding())
                }
                return@LazyColumn
            }

            item {
                Text(
                    "Fields marked (*) are required. Your school admin reviews before sign-in.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            // -------------------- 01 SCHOOL
            item {
                OshitechCard {
                    SectionLabel("01 · School")
                    if (selectedSchoolId.isNotBlank()) {
                        SuccessBanner("Selected: $selectedSchoolName")
                        TextButton(onClick = {
                            selectedSchoolId = ""; selectedSchoolName = ""; schoolQuery = ""
                            courses = emptyList(); academicYears = emptyList()
                        }) { Text("Change School") }
                    } else {
                        LabeledTextField(
                            label = "Search school by name *",
                            value = schoolQuery,
                            onValueChange = { schoolQuery = it },
                            placeholder = "Type at least 2 letters of your school name"
                        )
                        if (loadingSchool) {
                            Spacer(Modifier.height(6.dp))
                            LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                        }
                        if (schoolsList.isNotEmpty()) {
                            Spacer(Modifier.height(6.dp))
                            schoolsList.forEach { s ->
                                val sid = s.str("id")
                                val sname = s.str("name")
                                val city = s.str("city")
                                TextButton(
                                    modifier = Modifier.fillMaxWidth(),
                                    onClick = { pickSchool(sid, sname) }
                                ) {
                                    Text(
                                        if (city.isNotBlank()) "$sname — $city" else sname,
                                        modifier = Modifier.fillMaxWidth()
                                    )
                                }
                            }
                        } else if (schoolQuery.trim().length >= 2) {
                            Spacer(Modifier.height(4.dp))
                            Text("New school — just continue with the form.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.primary)
                        }
                    }
                }
            }

            // -------------------- 02 PERSONAL / PROFILE DETAILS
            item {
                OshitechCard {
                    SectionLabel(if (isStudent) "02 · Student Details" else "02 · Your Profile")
                    LabeledTextField(
                        "First name *",
                        firstName,
                        { firstName = it },
                        placeholder = if (isStudent) "e.g. Aarav" else "e.g. Priya",
                        supportingText = "Enter name as per school/ID records."
                    )
                    Spacer(Modifier.height(10.dp))
                    LabeledTextField(
                        if (isStudent) "Last name / surname *" else "Last name",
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
                        placeholder = if (isStudent) "e.g. student.name@gmail.com" else "e.g. teacher.name@gmail.com",
                        helperText = "Used as your login ID & approval updates. Step 1: Enter email → Step 2: Send OTP → Step 3: Enter 6-digit code & Verify.",
                        onSendOtp = { clean ->
                            val res = api.postObject("/api/v1/auth/registration-otp/send/", buildJsonObject {
                                put("email", clean); put("role", role)
                            }, authenticated = false)
                            res.str("detail").ifBlank { "OTP sent! Check your Inbox and Spam folder." } to res.int("resend_after", 60)
                        },
                        onVerifyOtp = { clean, code ->
                            val res = api.postObject("/api/v1/auth/registration-otp/verify/", buildJsonObject {
                                put("email", clean); put("code", code)
                            }, authenticated = false)
                            res.str("email_token")
                        }
                    )

                    Spacer(Modifier.height(12.dp))
                    PasswordTextField(
                        label = "Create password * (min 10 chars)",
                        value = password,
                        onValueChange = { password = it },
                        placeholder = "e.g. MySchool@2026",
                        supportingText = "Minimum 10 characters. Tap the eye icon to check what you typed."
                    )
                    Spacer(Modifier.height(12.dp))
                    FileUploadPickerCard(
                        title = "Profile Photo",
                        hint = "Clear passport-size face photo (JPG / PNG). Used on your ID card & portal profile.",
                        selectedUri = photoUri,
                        isPdf = false,
                        required = false,
                        onPick = { photoPicker.launch("image/*") },
                        onClear = { photoUri = null }
                    )
                    Spacer(Modifier.height(12.dp))
                    DobInputField(
                        label = "Date of Birth *",
                        value = dob,
                        onValueChange = { dob = it },
                        placeholder = if (isStudent) "DD/MM/YYYY (e.g. 15/08/2012)" else "DD/MM/YYYY (e.g. 15/08/1995)",
                        supportingText = "Format: DD/MM/YYYY — tap calendar icon to pick."
                    )
                    Spacer(Modifier.height(10.dp))
                    AppDropdownField("Gender *", OshitechConstants.GENDER_OPTIONS, gender, "Select gender") { gender = it }
                    Spacer(Modifier.height(10.dp))
                    AppDropdownField(if (isStudent) "Caste category *" else "Category *", OshitechConstants.CASTE_CATEGORIES, casteCategory, "Select category") { casteCategory = it }
                    Spacer(Modifier.height(10.dp))
                    AppDropdownField("State *", OshitechConstants.INDIAN_STATES, stateCode, "Select state") { stateCode = it }

                    if (isStudent) {
                        Spacer(Modifier.height(10.dp))
                        AppDropdownField("Class *", OshitechConstants.STUDENT_CLASSES, classLevel, "Select class") { classLevel = it }
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Father's name *", fatherName, { fatherName = it }, placeholder = "e.g. Rajesh Sharma")
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Mother's name *", motherName, { motherName = it }, placeholder = "e.g. Sunita Sharma")
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Parent phone * (10 digits)", guardianPhone, { guardianPhone = it.filter(Char::isDigit).take(10) }, placeholder = "e.g. 9876543210", supportingText = "School sends attendance & fee alerts on this number.", keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone))
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Student phone (optional)", studentPhone, { studentPhone = it.filter(Char::isDigit).take(10) }, placeholder = "10-digit mobile (optional)", keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone))
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Aadhaar number (optional, 12 digits)", aadhaar, { aadhaar = it.filter(Char::isDigit).take(12) }, placeholder = "12-digit number (no spaces)", keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number), supportingText = "Stored encrypted and removed after approval.")
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Full address *", address, { address = it }, placeholder = "House No., Village/Area, City, District, PIN", singleLine = false)
                    } else {
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Phone number * (10 digits)", teacherPhone, { teacherPhone = it.filter(Char::isDigit).take(10) }, placeholder = "e.g. 9876543210", keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone))
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Highest qualification *", qualification, { qualification = it }, placeholder = "e.g. M.Sc., B.Ed.")
                        Spacer(Modifier.height(10.dp))
                        AppDropdownField("Teaching experience *", OshitechConstants.EXPERIENCE_OPTIONS, experience, "Select experience") { experience = it }
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Teaching subjects *", teachingSubjects, { teachingSubjects = it }, placeholder = "e.g. Mathematics, Physics", supportingText = "Separate multiple subjects with commas.")
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Teaching medium *", teachingMedium, { teachingMedium = it }, placeholder = "e.g. Hindi, English")
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Previous school (optional)", previousSchool, { previousSchool = it }, placeholder = "Name of last school taught (if any)")
                        Spacer(Modifier.height(10.dp))
                        LabeledTextField("Permanent address *", permanentAddress, { permanentAddress = it }, placeholder = "House No., Village/Area, City, District, PIN", singleLine = false)
                        Spacer(Modifier.height(12.dp))
                        FileUploadPickerCard(
                            title = "Qualification Certificate (PDF)",
                            hint = "Upload degree / B.Ed. certificate as PDF (max 3 MB). Helps admin verify faster.",
                            selectedUri = certificateUri,
                            isPdf = true,
                            required = false,
                            onPick = { certPicker.launch("application/pdf") },
                            onClear = { certificateUri = null }
                        )
                        Spacer(Modifier.height(12.dp))
                        Text("Classes you can teach *", style = MaterialTheme.typography.labelMedium)
                        Spacer(Modifier.height(6.dp))
                        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            OshitechConstants.TEACHER_CLASS_LEVELS.chunked(3).forEach { rowLevels ->
                                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    rowLevels.forEach { lvl ->
                                        val selected = lvl in selectedTeacherClasses
                                        FilterChip(
                                            selected = selected,
                                            onClick = {
                                                selectedTeacherClasses = if (selected) selectedTeacherClasses - lvl else selectedTeacherClasses + lvl
                                            },
                                            label = { Text(lvl, style = MaterialTheme.typography.labelSmall) },
                                            modifier = Modifier.weight(1f)
                                        )
                                    }
                                    repeat(3 - rowLevels.size) { Spacer(Modifier.weight(1f)) }
                                }
                            }
                        }
                        if (courses.isNotEmpty()) {
                            Spacer(Modifier.height(10.dp))
                            Text("Courses at this school (optional)", style = MaterialTheme.typography.labelMedium)
                            Spacer(Modifier.height(4.dp))
                            FilterChipRow(
                                courses.map { it.str("id") to it.str("name") },
                                selectedSchoolCourses.firstOrNull().orEmpty(),
                                { cid ->
                                    selectedSchoolCourses = if (cid in selectedSchoolCourses) selectedSchoolCourses - cid else selectedSchoolCourses + cid
                                }
                            )
                        }
                    }
                }
            }

            // -------------------- 03 COURSE & ACADEMIC YEAR (Student only when school picked)
            if (isStudent && selectedSchoolId.isNotBlank() && (courses.isNotEmpty() || academicYears.isNotEmpty())) {
                item {
                    OshitechCard {
                        SectionLabel("03 · Course & Academic Year")
                        if (courses.isNotEmpty()) {
                            AppDropdownField("Applying for course *", courses.map { it.str("id") to "${it.str("name")} (${it.str("code")})" }, courseId, "Select course") { courseId = it }
                            Spacer(Modifier.height(10.dp))
                        }
                        if (academicYears.isNotEmpty()) {
                            AppDropdownField("Academic year *", academicYears.map { it.str("id") to it.str("name") }, academicYearId, "Select academic year") { academicYearId = it }
                        }
                    }
                }
            }

            // -------------------- SECURITY & SUBMIT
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
                        text = if (isStudent) "Submit Student Application" else "Submit Teacher Application",
                        loading = busy,
                        onClick = {
                            error = null
                            if (selectedSchoolId.isBlank() && schoolQuery.trim().length < 2) {
                                error = "Type your school name first."
                                return@PrimaryButton
                            }
                            if (emailToken.isBlank()) {
                                error = "Verify your email with OTP before submitting."
                                return@PrimaryButton
                            }
                            if (password.length < 10) {
                                error = "Password must be at least 10 characters."
                                return@PrimaryButton
                            }
                            if (captchaId.isBlank() || captchaAnswer.trim().length != 5) {
                                error = "Enter the 5-character security code."
                                return@PrimaryButton
                            }
                            if (BuildConfig.TURNSTILE_SITE_KEY.isNotBlank() && turnstileToken.isBlank()) {
                                error = "Complete the Cloudflare verification check."
                                return@PrimaryButton
                            }
                            val dobIso = `in`.oshitech.erp.core.util.FormatUtils.dobDisplayToIso(dob)
                            if (dobIso == null) {
                                error = "Enter a valid Date of Birth as DD/MM/YYYY (e.g. 15/08/2012)."
                                return@PrimaryButton
                            }
                            if (!isStudent && selectedTeacherClasses.isEmpty() && selectedSchoolCourses.isEmpty()) {
                                error = "Select at least one class you can teach."
                                return@PrimaryButton
                            }
                            busy = true
                            scope.launch {
                                try {
                                    val form = MultipartBody.Builder().setType(MultipartBody.FORM)
                                        .addFormDataPart("role", role)
                                        .addFormDataPart("email", email.trim())
                                        .addFormDataPart("email_token", emailToken)
                                        .addFormDataPart("password", password)
                                        .addFormDataPart("first_name", firstName.trim())
                                        .addFormDataPart("last_name", lastName.trim())
                                        .addFormDataPart("date_of_birth", dobIso)
                                        .addFormDataPart("gender", gender)
                                        .addFormDataPart("caste_category", casteCategory)
                                        .addFormDataPart("state_code", stateCode)
                                        .addFormDataPart("captcha_id", captchaId)
                                        .addFormDataPart("captcha", captchaAnswer.trim())
                                        .addFormDataPart("turnstile_token", turnstileToken)
                                    if (selectedSchoolId.isNotBlank()) form.addFormDataPart("school_id", selectedSchoolId)
                                    else form.addFormDataPart("school_name", schoolQuery.trim())

                                    if (isStudent) {
                                        form.addFormDataPart("class_level", classLevel)
                                        form.addFormDataPart("father_name", fatherName.trim())
                                        form.addFormDataPart("mother_name", motherName.trim())
                                        form.addFormDataPart("guardian_phone", guardianPhone.trim())
                                        if (studentPhone.isNotBlank()) form.addFormDataPart("phone", studentPhone.trim())
                                        if (aadhaar.isNotBlank()) form.addFormDataPart("aadhaar_number", aadhaar.trim())
                                        form.addFormDataPart("address", address.trim())
                                        if (courseId.isNotBlank()) form.addFormDataPart("course_id", courseId)
                                        if (academicYearId.isNotBlank()) form.addFormDataPart("academic_year_id", academicYearId)
                                    } else {
                                        form.addFormDataPart("phone", teacherPhone.trim())
                                        form.addFormDataPart("qualification", qualification.trim())
                                        form.addFormDataPart("experience", experience)
                                        form.addFormDataPart("teaching_subjects", teachingSubjects.trim())
                                        form.addFormDataPart("teaching_medium", teachingMedium.trim())
                                        if (previousSchool.isNotBlank()) form.addFormDataPart("previous_school", previousSchool.trim())
                                        form.addFormDataPart("permanent_address", permanentAddress.trim())
                                        selectedTeacherClasses.forEachIndexed { idx, lvl -> form.addFormDataPart("class_levels[$idx]", lvl) }
                                        selectedSchoolCourses.forEachIndexed { idx, cid -> form.addFormDataPart("course_ids[$idx]", cid) }
                                    }

                                    photoUri?.let { uri ->
                                        val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                                        val mime = context.contentResolver.getType(uri) ?: "image/jpeg"
                                        if (bytes != null) form.addFormDataPart("profile_photo", "photo.jpg", bytes.toRequestBody(mime.toMediaTypeOrNull()))
                                    }
                                    if (!isStudent) {
                                        certificateUri?.let { uri ->
                                            val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                                            if (bytes != null) form.addFormDataPart("qualification_certificate", "certificate.pdf", bytes.toRequestBody("application/pdf".toMediaTypeOrNull()))
                                        }
                                    }

                                    val res = api.postMultipart("/api/v1/auth/register/", form.build(), authenticated = false)
                                    submittedRef = res.str("id").take(8).uppercase()
                                    submittedMsg = res.str("detail").ifBlank { "Request sent for review." }
                                } catch (e: Exception) {
                                    error = e.message
                                    turnstileToken = ""; turnstileKey++
                                    loadCaptcha()
                                } finally {
                                    busy = false
                                }
                            }
                        }
                    )
                    Spacer(Modifier.height(8.dp))
                    TextButton(modifier = Modifier.fillMaxWidth(), onClick = { onGoToLogin(role) }) {
                        Text(if (isStudent) "Already admitted? Sign in to Student Portal" else "Already applied? Sign in to Teacher Portal")
                    }
                }
                Spacer(Modifier.navigationBarsPadding())
            }
        }
    }
}
