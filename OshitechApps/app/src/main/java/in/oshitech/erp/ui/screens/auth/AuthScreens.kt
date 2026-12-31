package `in`.oshitech.erp.ui.screens.auth

import androidx.compose.animation.core.*
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Assignment
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.filled.Login
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import `in`.oshitech.erp.BuildConfig
import `in`.oshitech.erp.R
import `in`.oshitech.erp.core.auth.AuthRepository
import `in`.oshitech.erp.core.auth.PortalInfo
import `in`.oshitech.erp.core.auth.Portals
import `in`.oshitech.erp.core.network.ApiClient
import `in`.oshitech.erp.core.network.LoginOutcome
import `in`.oshitech.erp.core.network.str
import `in`.oshitech.erp.ui.components.*
import `in`.oshitech.erp.ui.theme.BrandColors
import kotlinx.coroutines.launch
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MultipartBody

private fun portalIcon(slug: String): ImageVector = when (slug) {
    "student" -> Icons.Filled.School
    "parent" -> Icons.Filled.People
    "teacher" -> Icons.Filled.CastForEducation
    "accountant" -> Icons.Filled.Calculate
    "exam-controller" -> Icons.AutoMirrored.Filled.Assignment
    "school-admin" -> Icons.Filled.Business
    "super-admin" -> Icons.Filled.VerifiedUser
    "stre-admin" -> Icons.Filled.WorkspacePremium
    else -> Icons.Filled.Person
}

private fun portalAccent(slug: String): Color = when (slug) {
    "student" -> BrandColors.PortalBlue
    "parent" -> BrandColors.PortalEmerald
    "teacher" -> BrandColors.PortalViolet
    "accountant" -> BrandColors.PortalAmber
    "exam-controller" -> BrandColors.PortalRose
    "school-admin" -> BrandColors.PortalIndigo
    "super-admin" -> BrandColors.PortalSlate
    "stre-admin" -> BrandColors.PortalTeal
    else -> BrandColors.Primary
}

private fun portalHeroGradient(slug: String, darkTheme: Boolean): List<Color> = when (slug) {
    "student" -> if (darkTheme) listOf(Color(0xFF0F2957), Color(0xFF1E3A8A), Color(0xFF1D4ED8)) else listOf(Color(0xFF1E3A8A), Color(0xFF2563EB), Color(0xFF3B82F6))
    "parent" -> if (darkTheme) listOf(Color(0xFF063729), Color(0xFF065F46), Color(0xFF047857)) else listOf(Color(0xFF065F46), Color(0xFF059669), Color(0xFF10B981))
    "teacher" -> if (darkTheme) listOf(Color(0xFF2E1065), Color(0xFF4C1D95), Color(0xFF6D28D9)) else listOf(Color(0xFF4C1D95), Color(0xFF6D28D9), Color(0xFF8B5CF6))
    "accountant" -> if (darkTheme) listOf(Color(0xFF451A03), Color(0xFF78350F), Color(0xFFB45309)) else listOf(Color(0xFF78350F), Color(0xFFB45309), Color(0xFFD97706))
    "exam-controller" -> if (darkTheme) listOf(Color(0xFF4C0519), Color(0xFF881337), Color(0xFFBE123C)) else listOf(Color(0xFF881337), Color(0xFFBE123C), Color(0xFFE11D48))
    "school-admin" -> if (darkTheme) listOf(Color(0xFF1E1B4B), Color(0xFF312E81), Color(0xFF4338CA)) else listOf(Color(0xFF1E1B4B), Color(0xFF3730A3), Color(0xFF4F46E5))
    "super-admin" -> if (darkTheme) listOf(Color(0xFF020617), Color(0xFF0F172A), Color(0xFF1E293B)) else listOf(Color(0xFF0F172A), Color(0xFF1E293B), Color(0xFF334155))
    "stre-admin" -> if (darkTheme) listOf(Color(0xFF042F2E), Color(0xFF115E59), Color(0xFF0F766E)) else listOf(Color(0xFF115E59), Color(0xFF0F766E), Color(0xFF0D9488))
    else -> if (darkTheme) listOf(Color(0xFF0F172A), Color(0xFF312E81)) else listOf(Color(0xFF312E81), Color(0xFF4F46E5))
}

@Composable
fun BrandedSplashScreen() {
    val infinite = rememberInfiniteTransition(label = "pulse")
    val pulse by infinite.animateFloat(
        initialValue = 0.94f,
        targetValue = 1.06f,
        animationSpec = infiniteRepeatable(
            animation = tween(950, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "scale"
    )
    Box(
        modifier = Modifier.fillMaxSize().background(BrandColors.BrandGradient),
        contentAlignment = Alignment.Center
    ) {
        Canvas(modifier = Modifier.fillMaxSize()) {
            drawCircle(
                color = Color.White.copy(alpha = 0.08f),
                radius = size.minDimension * 0.55f,
                center = Offset(size.width * 0.5f, size.height * 0.45f)
            )
            drawCircle(
                color = Color.White.copy(alpha = 0.05f),
                radius = size.minDimension * 0.8f,
                center = Offset(size.width * 0.1f, size.height * 0.9f)
            )
        }
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Box(
                modifier = Modifier
                    .size(116.dp)
                    .scale(pulse)
                    .clip(RoundedCornerShape(30.dp))
                    .background(Color.White.copy(alpha = 0.16f))
                    .border(1.5.dp, Color.White.copy(alpha = 0.35f), RoundedCornerShape(30.dp)),
                contentAlignment = Alignment.Center
            ) {
                Image(
                    painter = painterResource(R.drawable.oshitech_splash_logo),
                    contentDescription = "Oshitech ERP logo",
                    modifier = Modifier.size(84.dp).clip(RoundedCornerShape(22.dp))
                )
            }
            Spacer(Modifier.height(22.dp))
            Text(
                "Oshitech ERP",
                style = MaterialTheme.typography.displaySmall,
                color = Color.White
            )
            Spacer(Modifier.height(6.dp))
            Text(
                "Education ERP & STRE Exam Platform",
                style = MaterialTheme.typography.bodyMedium,
                color = Color.White.copy(alpha = 0.85f)
            )
            Spacer(Modifier.height(30.dp))
            CircularProgressIndicator(
                color = Color.White,
                trackColor = Color.White.copy(alpha = 0.25f),
                modifier = Modifier.size(30.dp),
                strokeWidth = 3.dp
            )
        }
    }
}

@Composable
fun PortalSelectScreen(
    api: ApiClient,
    darkTheme: Boolean,
    onToggleTheme: () -> Unit,
    onSelectPortal: (String) -> Unit,
    onOpenPublicHub: () -> Unit,
    onOpenStrePublic: () -> Unit,
    onOpenVerifyId: () -> Unit,
    onOpenSupport: () -> Unit,
    onOpenBackendStatus: () -> Unit
) {
    val isDark = MaterialTheme.colorScheme.background.luminance() < 0.3f

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        GradientHeroHeader(
            title = "Oshitech ERP",
            subtitle = "Smart Campus Companion",
            darkTheme = darkTheme,
            actions = {
                ThemeToggleButton(darkTheme = darkTheme, onToggle = onToggleTheme)
            },
            extraContent = {
                Spacer(Modifier.height(14.dp))
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(18.dp))
                        .background(Color.White.copy(alpha = 0.13f))
                        .border(1.dp, Color.White.copy(alpha = 0.20f), RoundedCornerShape(18.dp))
                        .padding(12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Image(
                        painter = painterResource(R.drawable.oshitech_logo),
                        contentDescription = "Oshitech Logo",
                        modifier = Modifier.size(44.dp).clip(RoundedCornerShape(12.dp))
                    )
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            "Welcome back",
                            style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.Bold),
                            color = Color.White
                        )
                        Spacer(Modifier.height(2.dp))
                        Text(
                            "Select your portal to continue",
                            style = MaterialTheme.typography.bodySmall,
                            color = Color.White.copy(alpha = 0.85f)
                        )
                    }
                    Box(
                        modifier = Modifier
                            .size(34.dp)
                            .clip(CircleShape)
                            .background(Color(0xFFF59E0B).copy(alpha = 0.22f)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            Icons.Filled.VerifiedUser,
                            contentDescription = null,
                            tint = Color(0xFFFDE68A),
                            modifier = Modifier.size(18.dp)
                        )
                    }
                }
            }
        )

        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 28.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            item {
                SectionLabel("Sign-In Portals")
                TwoColumnGrid(items = Portals.ALL) { portal, mod ->
                    val accent = portalAccent(portal.slug)
                    val iconBg = if (isDark) accent.copy(alpha = 0.24f) else accent.copy(alpha = 0.12f)
                    val iconFg = if (isDark && accent == BrandColors.PortalSlate) Color(0xFFCBD5E1) else accent
                    OshitechCard(
                        modifier = mod,
                        onClick = { onSelectPortal(portal.slug) },
                        contentPadding = PaddingValues(14.dp)
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.Top
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(44.dp)
                                    .clip(RoundedCornerShape(14.dp))
                                    .background(iconBg),
                                contentAlignment = Alignment.Center
                            ) {
                                Icon(
                                    portalIcon(portal.slug),
                                    contentDescription = null,
                                    tint = iconFg,
                                    modifier = Modifier.size(23.dp)
                                )
                            }
                            Box(
                                modifier = Modifier
                                    .size(26.dp)
                                    .clip(CircleShape)
                                    .background(MaterialTheme.colorScheme.surfaceVariant),
                                contentAlignment = Alignment.Center
                            ) {
                                Icon(
                                    Icons.AutoMirrored.Filled.KeyboardArrowRight,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.size(16.dp)
                                )
                            }
                        }
                        Spacer(Modifier.height(12.dp))
                        Text(
                            portal.shortTitle,
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        Spacer(Modifier.height(3.dp))
                        Text(
                            portal.subtitle,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
            }

            item {
                SectionLabel("Quick Tools")
                TwoColumnGrid(
                    items = listOf(
                        Triple("Verify ID Card", "Scan QR or enter code", onOpenVerifyId) to (Icons.Filled.QrCodeScanner to BrandColors.PortalCyan),
                        Triple("STRE Exam", "Candidate login & verify", onOpenStrePublic) to (Icons.Filled.EmojiEvents to BrandColors.PortalAmber),
                    )
                ) { (info, visual), mod ->
                    QuickActionTile(
                        icon = visual.first,
                        label = info.first,
                        subtitle = info.second,
                        tintColor = visual.second,
                        modifier = mod,
                        onClick = info.third
                    )
                }
                Spacer(Modifier.height(10.dp))
                OshitechCard(onClick = onOpenSupport, contentPadding = PaddingValues(14.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(40.dp)
                                .clip(RoundedCornerShape(12.dp))
                                .background(BrandColors.PortalEmerald.copy(alpha = if (isDark) 0.24f else 0.12f)),
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(Icons.Filled.SupportAgent, contentDescription = null, tint = BrandColors.PortalEmerald, modifier = Modifier.size(21.dp))
                        }
                        Column(modifier = Modifier.weight(1f)) {
                            Text("Help & Support", style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.Bold))
                            Text("Enquiry or track your ticket", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }

            item {
                Spacer(Modifier.height(6.dp))
                Text(
                    "Oshitech Education ERP",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.75f),
                    textAlign = TextAlign.Center,
                    modifier = Modifier.fillMaxWidth()
                )
                Spacer(Modifier.navigationBarsPadding())
            }
        }
    }
}

@Composable
fun LoginScreen(
    portal: PortalInfo,
    api: ApiClient,
    authRepo: AuthRepository,
    darkTheme: Boolean,
    onBack: () -> Unit,
    onForgotPassword: (String) -> Unit,
    onRegister: (String) -> Unit
) {
    val scope = rememberCoroutineScope()
    var email by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var showPassword by remember { mutableStateOf(false) }
    var captchaAnswer by remember { mutableStateOf("") }
    var captchaId by remember { mutableStateOf("") }
    var captchaSvg by remember { mutableStateOf<String?>(null) }
    var captchaLoading by remember { mutableStateOf(true) }
    var turnstileToken by remember { mutableStateOf("") }
    var turnstileKey by remember { mutableIntStateOf(0) }
    var authenticatorCode by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    var otpChallengeId by remember { mutableStateOf<String?>(null) }
    var otpEmailHint by remember { mutableStateOf("") }
    var otpDetail by remember { mutableStateOf("") }
    var otpCode by remember { mutableStateOf("") }
    var otpMessage by remember { mutableStateOf<String?>(null) }

    fun loadCaptcha() {
        captchaLoading = true
        captchaAnswer = ""
        captchaSvg = null
        captchaId = ""
        scope.launch {
            runCatching { api.fetchCaptcha() }
                .onSuccess { (id, svg) ->
                    captchaId = id
                    captchaSvg = svg
                }
                .onFailure {
                    captchaSvg = null
                    captchaId = ""
                }
            captchaLoading = false
        }
    }

    LaunchedEffect(Unit) { loadCaptcha() }

    fun submitLogin() {
        error = null
        if (email.isBlank() || password.isEmpty()) {
            error = "Enter your email and password."
            return
        }
        if (captchaId.isBlank() || captchaAnswer.trim().length != 5) {
            error = "Enter the 5-character security code."
            return
        }
        if (BuildConfig.TURNSTILE_SITE_KEY.isNotBlank() && turnstileToken.isBlank()) {
            error = "Please complete the Cloudflare security check."
            return
        }
        busy = true
        scope.launch {
            try {
                when (val result = authRepo.login(
                    email = email,
                    password = password,
                    portalRole = portal.role,
                    captchaId = captchaId,
                    captcha = captchaAnswer,
                    turnstileToken = turnstileToken,
                    authenticatorCode = authenticatorCode
                )) {
                    is LoginOutcome.Authenticated -> Unit
                    is LoginOutcome.EmailOtpRequired -> {
                        otpChallengeId = result.challengeId
                        otpEmailHint = result.emailHint
                        otpDetail = result.detail
                        otpCode = ""
                        otpMessage = null
                    }
                }
            } catch (e: Exception) {
                error = e.message ?: "Sign in failed. Please try again."
                turnstileToken = ""
                turnstileKey++
                loadCaptcha()
            } finally {
                busy = false
            }
        }
    }

    val accent = portalAccent(portal.slug)
    val heroGradient = portalHeroGradient(portal.slug, darkTheme)
    val isDark = MaterialTheme.colorScheme.background.luminance() < 0.3f
    val iconTint = if (isDark && accent == BrandColors.PortalSlate) Color(0xFFCBD5E1) else accent

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        GradientHeroHeader(
            title = portal.title,
            subtitle = portal.subtitle,
            badgeIcon = portalIcon(portal.slug),
            onBack = onBack,
            darkTheme = darkTheme,
            gradientColors = heroGradient,
            actions = {
                if (portal.requiresAuthenticatorCode) {
                    Surface(
                        shape = RoundedCornerShape(50),
                        color = Color.White.copy(alpha = 0.20f),
                        border = BorderStroke(1.dp, Color.White.copy(alpha = 0.30f))
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 9.dp, vertical = 5.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            Icon(Icons.Filled.Security, contentDescription = null, tint = Color.White, modifier = Modifier.size(12.dp))
                            Text("2FA", style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.Bold), color = Color.White)
                        }
                    }
                }
            }
        )

        LazyColumn(
            modifier = Modifier.fillMaxSize().navigationBarsPadding(),
            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 14.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            // Single clean unified login card for ALL 8 portals — zero clutter, fits on one screen!
            item {
                OshitechCard(contentPadding = PaddingValues(horizontal = 18.dp, vertical = 18.dp)) {
                    LabeledTextField(
                        label = "Email address",
                        value = email,
                        onValueChange = { email = it },
                        placeholder = portal.emailPlaceholder,
                        leadingIcon = { Icon(Icons.Filled.Email, contentDescription = null, tint = iconTint, modifier = Modifier.size(20.dp)) },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email)
                    )
                    Spacer(Modifier.height(12.dp))
                    LabeledTextField(
                        label = "Password",
                        value = password,
                        onValueChange = { password = it },
                        placeholder = "Enter your password",
                        leadingIcon = { Icon(Icons.Filled.Lock, contentDescription = null, tint = iconTint, modifier = Modifier.size(20.dp)) },
                        visualTransformation = if (showPassword) VisualTransformation.None else PasswordVisualTransformation(),
                        trailingIcon = {
                            IconButton(onClick = { showPassword = !showPassword }) {
                                Icon(
                                    if (showPassword) Icons.Filled.VisibilityOff else Icons.Filled.Visibility,
                                    contentDescription = "Toggle password",
                                    tint = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    )
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.End
                    ) {
                        TextButton(
                            onClick = { onForgotPassword(portal.slug) },
                            contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp),
                            modifier = Modifier.height(32.dp)
                        ) {
                            Text(
                                "Forgot password?",
                                style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.SemiBold),
                                color = iconTint
                            )
                        }
                    }

                    if (portal.requiresAuthenticatorCode) {
                        Spacer(Modifier.height(4.dp))
                        LabeledTextField(
                            label = "Authenticator / Recovery code (optional)",
                            value = authenticatorCode,
                            onValueChange = { authenticatorCode = it.uppercase().take(16) },
                            placeholder = "6-digit code if 2FA enabled",
                            leadingIcon = { Icon(Icons.Filled.Key, contentDescription = null, tint = iconTint, modifier = Modifier.size(20.dp)) },
                            supportingText = "Admin logins also verify an emailed 6-digit OTP."
                        )
                    }

                    HorizontalDivider(
                        modifier = Modifier.padding(vertical = 12.dp),
                        color = MaterialTheme.colorScheme.outline.copy(alpha = 0.55f)
                    )

                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                        modifier = Modifier.padding(bottom = 8.dp)
                    ) {
                        Icon(Icons.Filled.VerifiedUser, contentDescription = null, tint = iconTint, modifier = Modifier.size(16.dp))
                        Text(
                            "Security Verification",
                            style = MaterialTheme.typography.labelLarge.copy(fontWeight = FontWeight.Bold),
                            color = MaterialTheme.colorScheme.onSurface
                        )
                    }

                    CaptchaRow(
                        svgXml = captchaSvg,
                        loading = captchaLoading,
                        answer = captchaAnswer,
                        onAnswerChange = { captchaAnswer = it },
                        onRefresh = ::loadCaptcha,
                        enabled = !busy,
                        showLabel = false,
                        showHint = false
                    )
                    Spacer(Modifier.height(8.dp))
                    TurnstileWidget(
                        apiBaseUrl = api.baseUrl,
                        attemptKey = turnstileKey,
                        onTokenChange = { turnstileToken = it },
                        showLabel = false
                    )

                    error?.let { errMsg ->
                        Spacer(Modifier.height(8.dp))
                        ErrorBanner(message = errMsg)
                    }

                    Spacer(Modifier.height(14.dp))
                    PrimaryButton(
                        text = "Sign in to ${portal.shortTitle}",
                        onClick = ::submitLogin,
                        loading = busy,
                        enabled = !captchaLoading,
                        containerColor = if (isDark && accent == BrandColors.PortalSlate) Color(0xFF334155) else accent,
                        leadingIcon = Icons.AutoMirrored.Filled.Login
                    )
                }

                Spacer(Modifier.height(10.dp))
                Row(
                    modifier = Modifier.fillMaxWidth().padding(bottom = 8.dp),
                    horizontalArrangement = Arrangement.Center,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        Icons.Filled.Lock,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f),
                        modifier = Modifier.size(13.dp)
                    )
                    Spacer(Modifier.width(5.dp))
                    Text(
                        "Encrypted session · Oshitech Education ERP",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.75f)
                    )
                }
            }
        }
    }

    if (otpChallengeId != null) {
        AlertDialog(
            onDismissRequest = { if (!busy) otpChallengeId = null },
            shape = RoundedCornerShape(24.dp),
            icon = {
                Box(
                    modifier = Modifier
                        .size(48.dp)
                        .clip(CircleShape)
                        .background(iconTint.copy(alpha = if (isDark) 0.24f else 0.12f)),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(Icons.Filled.MarkEmailRead, contentDescription = null, tint = iconTint, modifier = Modifier.size(24.dp))
                }
            },
            title = { Text("Admin Email Verification", textAlign = TextAlign.Center) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text(
                        otpDetail.ifBlank { "Enter the 6-digit sign-in code sent to $otpEmailHint" },
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.fillMaxWidth()
                    )
                    LabeledTextField(
                        label = "6-digit OTP code",
                        value = otpCode,
                        onValueChange = { otpCode = it.filter(Char::isDigit).take(6) },
                        placeholder = "000000",
                        leadingIcon = { Icon(Icons.Filled.Pin, contentDescription = null, tint = iconTint, modifier = Modifier.size(20.dp)) },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number)
                    )
                    otpMessage?.let { SuccessBanner(it) }
                    error?.let { ErrorBanner(it) }
                }
            },
            confirmButton = {
                Button(
                    enabled = !busy && otpCode.length == 6,
                    colors = ButtonDefaults.buttonColors(containerColor = if (isDark && accent == BrandColors.PortalSlate) Color(0xFF334155) else accent),
                    shape = RoundedCornerShape(12.dp),
                    onClick = {
                        val cid = otpChallengeId ?: return@Button
                        busy = true
                        error = null
                        scope.launch {
                            try {
                                authRepo.verifyAdminOtp(cid, otpCode, portal.role)
                                otpChallengeId = null
                            } catch (e: Exception) {
                                error = e.message ?: "Invalid code."
                            } finally {
                                busy = false
                            }
                        }
                    }
                ) { Text("Verify & Sign In") }
            },
            dismissButton = {
                TextButton(
                    enabled = !busy,
                    onClick = {
                        val cid = otpChallengeId ?: return@TextButton
                        scope.launch {
                            runCatching { api.resendAdminEmailOtp(cid) }
                                .onSuccess { otpMessage = it }
                                .onFailure { error = it.message }
                        }
                    }
                ) { Text("Resend Code") }
            }
        )
    }
}

@Composable
fun ForgotPasswordScreen(
    portalSlug: String,
    api: ApiClient,
    darkTheme: Boolean,
    onBack: () -> Unit
) {
    val scope = rememberCoroutineScope()
    var step by remember { mutableIntStateOf(1) }
    var email by remember { mutableStateOf("") }
    var captchaId by remember { mutableStateOf("") }
    var captchaSvg by remember { mutableStateOf<String?>(null) }
    var captchaAnswer by remember { mutableStateOf("") }
    var captchaLoading by remember { mutableStateOf(true) }
    var turnstileToken by remember { mutableStateOf("") }
    var turnstileKey by remember { mutableIntStateOf(0) }
    var code by remember { mutableStateOf("") }
    var newPassword by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf<String?>(null) }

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

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        GradientHeroHeader(
            title = "Reset Password",
            subtitle = "Verify via email OTP to set a new password",
            onBack = onBack,
            darkTheme = darkTheme
        )
        LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            item {
                OshitechCard(contentPadding = PaddingValues(20.dp)) {
                    if (step == 1) {
                        LabeledTextField(
                            label = "Registered email",
                            value = email,
                            onValueChange = { email = it },
                            placeholder = "e.g. student.name@gmail.com",
                            leadingIcon = { Icon(Icons.Filled.Email, contentDescription = null, modifier = Modifier.size(20.dp)) },
                            supportingText = "We will send a 6-digit reset OTP to this email.",
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email)
                        )
                        Spacer(Modifier.height(12.dp))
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
                        error?.let { ErrorBanner(it); Spacer(Modifier.height(8.dp)) }
                        PrimaryButton(
                            text = "Send Reset Code",
                            loading = busy,
                            onClick = {
                                error = null
                                busy = true
                                scope.launch {
                                    try {
                                        message = api.requestPasswordReset(email, portalSlug, captchaId, captchaAnswer, turnstileToken)
                                        step = 2
                                    } catch (e: Exception) {
                                        error = e.message
                                        turnstileKey++
                                        turnstileToken = ""
                                        loadCaptcha()
                                    } finally {
                                        busy = false
                                    }
                                }
                            }
                        )
                    } else {
                        message?.let { SuccessBanner(it); Spacer(Modifier.height(12.dp)) }
                        LabeledTextField(
                            label = "6-digit Email OTP",
                            value = code,
                            onValueChange = { code = it.filter(Char::isDigit).take(6) },
                            placeholder = "Enter 6-digit OTP from inbox/spam",
                            leadingIcon = { Icon(Icons.Filled.Pin, contentDescription = null, modifier = Modifier.size(20.dp)) },
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number)
                        )
                        Spacer(Modifier.height(12.dp))
                        PasswordTextField(
                            label = "New password",
                            value = newPassword,
                            onValueChange = { newPassword = it },
                            placeholder = "Create a strong new password",
                            supportingText = "Minimum 8 characters with letters and numbers."
                        )
                        Spacer(Modifier.height(12.dp))
                        error?.let { ErrorBanner(it); Spacer(Modifier.height(8.dp)) }
                        PrimaryButton(
                            text = "Update Password",
                            loading = busy,
                            onClick = {
                                error = null
                                busy = true
                                scope.launch {
                                    try {
                                        message = api.confirmPasswordReset(email, portalSlug, code, newPassword)
                                        step = 3
                                    } catch (e: Exception) {
                                        error = e.message
                                    } finally {
                                        busy = false
                                    }
                                }
                            }
                        )
                        if (step == 3) {
                            Spacer(Modifier.height(12.dp))
                            TextButton(onClick = onBack, modifier = Modifier.fillMaxWidth()) {
                                Text("Back to Sign In")
                            }
                        }
                    }
                }
                Spacer(Modifier.navigationBarsPadding())
            }
        }
    }
}

@Composable
fun RegistrationScreen(
    role: String,
    api: ApiClient,
    darkTheme: Boolean,
    onBack: () -> Unit
) {
    val scope = rememberCoroutineScope()
    var step by remember { mutableIntStateOf(1) }
    var schoolCode by remember { mutableStateOf("") }
    var schoolName by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var otpCode by remember { mutableStateOf("") }
    var emailToken by remember { mutableStateOf("") }
    var firstName by remember { mutableStateOf("") }
    var lastName by remember { mutableStateOf("") }
    var phone by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var classLevel by remember { mutableStateOf("") }
    var fatherName by remember { mutableStateOf("") }
    var motherName by remember { mutableStateOf("") }
    var guardianPhone by remember { mutableStateOf("") }
    var qualification by remember { mutableStateOf("") }
    var experience by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var info by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf<String?>(null) }

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        GradientHeroHeader(
            title = if (role == "teacher") "Teacher Registration" else "Student Registration",
            subtitle = "Step $step of 4 · Self-register with school code",
            onBack = onBack,
            darkTheme = darkTheme
        )
        LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            item {
                OshitechCard(contentPadding = PaddingValues(20.dp)) {
                    error?.let { ErrorBanner(it); Spacer(Modifier.height(10.dp)) }
                    info?.let { SuccessBanner(it); Spacer(Modifier.height(10.dp)) }

                    when (step) {
                        1 -> {
                            LabeledTextField("School code", schoolCode, { schoolCode = it.uppercase() }, placeholder = "e.g. SCH001")
                            Spacer(Modifier.height(12.dp))
                            LabeledTextField("Email address", email, { email = it }, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email))
                            Spacer(Modifier.height(14.dp))
                            PrimaryButton("Verify School & Send OTP", loading = busy, onClick = {
                                error = null; info = null; busy = true
                                scope.launch {
                                    try {
                                        val opts = api.getObject("/api/v1/auth/registration-options/?school_code=${java.net.URLEncoder.encode(schoolCode.trim(), "UTF-8")}", authenticated = false)
                                        schoolName = (opts["school"] as? kotlinx.serialization.json.JsonObject)?.str("name").orEmpty()
                                        val res = api.postObject("/api/v1/auth/registration-otp/send/", buildJsonObject {
                                            put("email", email.trim())
                                            put("role", role)
                                        }, authenticated = false)
                                        info = "OTP sent for $schoolName. ${res.str("detail")}"
                                        step = 2
                                    } catch (e: Exception) {
                                        error = e.message
                                    } finally {
                                        busy = false
                                    }
                                }
                            })
                        }
                        2 -> {
                            LabeledTextField("6-digit OTP code", otpCode, { otpCode = it.filter(Char::isDigit).take(6) }, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number))
                            Spacer(Modifier.height(14.dp))
                            PrimaryButton("Verify Email OTP", loading = busy, onClick = {
                                error = null; busy = true
                                scope.launch {
                                    try {
                                        val res = api.postObject("/api/v1/auth/registration-otp/verify/", buildJsonObject {
                                            put("email", email.trim())
                                            put("code", otpCode.trim())
                                        }, authenticated = false)
                                        emailToken = res.str("email_token")
                                        info = "Email verified for $schoolName."
                                        step = 3
                                    } catch (e: Exception) {
                                        error = e.message
                                    } finally {
                                        busy = false
                                    }
                                }
                            })
                        }
                        3 -> {
                            LabeledTextField("First name *", firstName, { firstName = it })
                            Spacer(Modifier.height(10.dp))
                            LabeledTextField("Last name", lastName, { lastName = it })
                            Spacer(Modifier.height(10.dp))
                            LabeledTextField("Phone number", phone, { phone = it }, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone))
                            Spacer(Modifier.height(10.dp))
                            LabeledTextField("Password *", password, { password = it }, visualTransformation = PasswordVisualTransformation())
                            if (role == "student") {
                                Spacer(Modifier.height(10.dp))
                                LabeledTextField("Class level (e.g. 10)", classLevel, { classLevel = it })
                                Spacer(Modifier.height(10.dp))
                                LabeledTextField("Father's name", fatherName, { fatherName = it })
                                Spacer(Modifier.height(10.dp))
                                LabeledTextField("Mother's name", motherName, { motherName = it })
                                Spacer(Modifier.height(10.dp))
                                LabeledTextField("Guardian phone", guardianPhone, { guardianPhone = it }, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone))
                            } else {
                                Spacer(Modifier.height(10.dp))
                                LabeledTextField("Qualification", qualification, { qualification = it })
                                Spacer(Modifier.height(10.dp))
                                LabeledTextField("Experience", experience, { experience = it })
                            }
                            Spacer(Modifier.height(14.dp))
                            PrimaryButton("Submit Registration", loading = busy, onClick = {
                                error = null; busy = true
                                scope.launch {
                                    try {
                                        val form = MultipartBody.Builder().setType(MultipartBody.FORM)
                                            .addFormDataPart("school_code", schoolCode.trim())
                                            .addFormDataPart("role", role)
                                            .addFormDataPart("email", email.trim())
                                            .addFormDataPart("email_token", emailToken)
                                            .addFormDataPart("password", password)
                                            .addFormDataPart("first_name", firstName.trim())
                                            .addFormDataPart("last_name", lastName.trim())
                                            .addFormDataPart("phone", phone.trim())
                                        if (role == "student") {
                                            if (classLevel.isNotBlank()) form.addFormDataPart("class_level", classLevel.trim())
                                            if (fatherName.isNotBlank()) form.addFormDataPart("father_name", fatherName.trim())
                                            if (motherName.isNotBlank()) form.addFormDataPart("mother_name", motherName.trim())
                                            if (guardianPhone.isNotBlank()) form.addFormDataPart("guardian_phone", guardianPhone.trim())
                                        } else {
                                            if (qualification.isNotBlank()) form.addFormDataPart("qualification", qualification.trim())
                                            if (experience.isNotBlank()) form.addFormDataPart("experience", experience.trim())
                                        }
                                        val res = api.postMultipart("/api/v1/auth/register/", form.build(), authenticated = false)
                                        info = res.str("detail").ifBlank { "Registration submitted! Wait for school admin approval." }
                                        step = 4
                                    } catch (e: Exception) {
                                        error = e.message
                                    } finally {
                                        busy = false
                                    }
                                }
                            })
                        }
                        4 -> {
                            Text("Your registration has been submitted to $schoolName. Once approved by the school administrator, you can sign in.", style = MaterialTheme.typography.bodyMedium)
                            Spacer(Modifier.height(14.dp))
                            PrimaryButton("Back to Sign In", onClick = onBack)
                        }
                    }
                }
                Spacer(Modifier.navigationBarsPadding())
            }
        }
    }
}
