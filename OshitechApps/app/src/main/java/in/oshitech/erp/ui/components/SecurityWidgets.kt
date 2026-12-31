package `in`.oshitech.erp.ui.components

import android.annotation.SuppressLint
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Email
import androidx.compose.material.icons.filled.MarkEmailRead
import androidx.compose.material.icons.filled.Pin
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import coil.compose.AsyncImage
import coil.request.ImageRequest
import `in`.oshitech.erp.BuildConfig
import `in`.oshitech.erp.ui.theme.BrandColors
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** Renders inline SVG captcha returned by /api/v1/auth/captcha/ via Coil SVG decoder. */
@Composable
fun CaptchaRow(
    svgXml: String?,
    loading: Boolean,
    answer: String,
    onAnswerChange: (String) -> Unit,
    onRefresh: () -> Unit,
    enabled: Boolean = true,
    showLabel: Boolean = true,
    showHint: Boolean = true
) {
    Column(modifier = Modifier.fillMaxWidth()) {
        if (showLabel) {
            Text(
                text = "Security check",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurface,
                modifier = Modifier.padding(bottom = 6.dp)
            )
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Surface(
                modifier = Modifier.width(136.dp).height(48.dp),
                shape = RoundedCornerShape(12.dp),
                color = BrandColors.AccentIndigoBg,
                border = BorderStroke(1.dp, BrandColors.AccentIndigoBorder)
            ) {
                Box(contentAlignment = Alignment.Center) {
                    when {
                        !svgXml.isNullOrBlank() -> {
                            val bytes = remember(svgXml) { svgXml.toByteArray(Charsets.UTF_8) }
                            AsyncImage(
                                model = ImageRequest.Builder(LocalContext.current)
                                    .data(bytes)
                                    .build(),
                                contentDescription = "Captcha security image",
                                contentScale = ContentScale.Fit,
                                modifier = Modifier.fillMaxSize().padding(4.dp)
                            )
                        }
                        loading -> CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp)
                        else -> Text("Unavailable", style = MaterialTheme.typography.bodySmall, color = BrandColors.TextMutedLight)
                    }
                }
            }
            OutlinedIconButton(
                onClick = onRefresh,
                enabled = enabled && !loading,
                modifier = Modifier.size(44.dp),
                shape = RoundedCornerShape(12.dp)
            ) {
                Icon(Icons.Filled.Refresh, contentDescription = "Refresh captcha", tint = MaterialTheme.colorScheme.primary)
            }
            OutlinedTextField(
                value = answer,
                onValueChange = { if (it.length <= 5) onAnswerChange(it.uppercase()) },
                modifier = Modifier.weight(1f),
                placeholder = { Text("Code") },
                singleLine = true,
                enabled = enabled,
                shape = RoundedCornerShape(12.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = MaterialTheme.colorScheme.primary,
                    unfocusedBorderColor = MaterialTheme.colorScheme.outline
                )
            )
        }
        if (showHint || (!loading && svgXml.isNullOrBlank())) {
            Spacer(Modifier.height(4.dp))
            Text(
                text = if (!loading && svgXml.isNullOrBlank()) {
                    "Could not load captcha. Tap refresh to retry."
                } else {
                    "Enter the 5 characters shown above."
                },
                style = MaterialTheme.typography.bodySmall,
                color = if (!loading && svgXml.isNullOrBlank()) BrandColors.Danger else MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

/**
 * Cloudflare Turnstile WebView widget mirroring mobile/src/screens/auth/TurnstileWidget.tsx.
 * When TURNSTILE_SITE_KEY is configured via BuildConfig, renders the real Turnstile challenge.
 */
@SuppressLint("SetJavaScriptEnabled")
@Composable
fun TurnstileWidget(
    siteKey: String = BuildConfig.TURNSTILE_SITE_KEY,
    apiBaseUrl: String,
    attemptKey: Int,
    onTokenChange: (String) -> Unit,
    showLabel: Boolean = true
) {
    var errorMessage by remember(attemptKey) { mutableStateOf<String?>(null) }

    if (siteKey.isBlank()) {
        // Mirror TurnstileWidget.tsx behavior safely for unconfigured builds
        Surface(
            modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
            shape = RoundedCornerShape(10.dp),
            color = BrandColors.WarningBg,
            border = BorderStroke(1.dp, BrandColors.Gold.copy(alpha = 0.4f))
        ) {
            Text(
                text = "Turnstile site key not configured for this build. Set -PturnstileSiteKey=<key> for production release.",
                style = MaterialTheme.typography.bodySmall,
                color = BrandColors.Warning,
                modifier = Modifier.padding(10.dp)
            )
        }
        return
    }

    val widgetOrigin = remember(apiBaseUrl) {
        if (apiBaseUrl.startsWith("https://localhost:8443")) "https://localhost:8443/" else "https://oshitech.in/"
    }

    val html = remember(siteKey) {
        val escaped = siteKey.replace("\\", "\\\\").replace("\"", "\\\"").replace("<", "\\u003c")
        """<!DOCTYPE html>
<html><head><meta name="viewport" content="width=device-width, initial-scale=1.0" />
<style>html,body{margin:0;padding:0;background:transparent;display:flex;justify-content:center;}</style></head>
<body><div id="widget"></div>
<script>
  const deadline = setTimeout(() => AndroidBridge.onError('timeout'), 20000);
  function renderWidget() {
    clearTimeout(deadline);
    window.turnstile.render('#widget', {
      sitekey: "$escaped",
      size: 'flexible',
      callback: function(token) { AndroidBridge.onToken(token); },
      'expired-callback': function() { AndroidBridge.onExpired(); },
      'error-callback': function(code) { AndroidBridge.onError(String(code || 'err')); return true; }
    });
  }
  function loadFailed() { clearTimeout(deadline); AndroidBridge.onError('network'); }
</script>
<script src="https://challenges.cloudflare.com/turnstile/v0/api.js?onload=renderWidget&render=explicit" onerror="loadFailed()" async defer></script>
</body></html>"""
    }

    Column(modifier = Modifier.fillMaxWidth().padding(vertical = 2.dp)) {
        if (showLabel) {
            Text(
                text = "Security verification",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurface,
                modifier = Modifier.padding(bottom = 4.dp)
            )
        }
        key(attemptKey) {
            AndroidView(
                modifier = Modifier.fillMaxWidth().height(68.dp).clip(RoundedCornerShape(10.dp)).background(Color.Transparent),
                factory = { ctx ->
                    WebView(ctx).apply {
                        settings.javaScriptEnabled = true
                        settings.domStorageEnabled = true
                        setBackgroundColor(android.graphics.Color.TRANSPARENT)
                        webViewClient = WebViewClient()
                        addJavascriptInterface(object {
                            @JavascriptInterface
                            fun onToken(token: String) {
                                post {
                                    errorMessage = null
                                    onTokenChange(token)
                                }
                            }
                            @JavascriptInterface
                            fun onExpired() {
                                post {
                                    errorMessage = "Verification expired. Please try again."
                                    onTokenChange("")
                                }
                            }
                            @JavascriptInterface
                            fun onError(code: String) {
                                post {
                                    errorMessage = "Verification failed ($code). Check your network."
                                    onTokenChange("")
                                }
                            }
                        }, "AndroidBridge")
                        loadDataWithBaseURL(widgetOrigin, html, "text/html", "UTF-8", null)
                    }
                }
            )
        }
        errorMessage?.let {
            Spacer(Modifier.height(4.dp))
            Text(it, style = MaterialTheme.typography.bodySmall, color = BrandColors.Danger)
        }
    }
}

/** Simple coroutine loader state used cleanly across all screens. */
@Composable
fun <T> rememberAsyncData(
    key: Any? = Unit,
    loader: suspend () -> T
): AsyncDataState<T> {
    var data by remember(key) { mutableStateOf<T?>(null) }
    var loading by remember(key) { mutableStateOf(true) }
    var refreshing by remember(key) { mutableStateOf(false) }
    var error by remember(key) { mutableStateOf<String?>(null) }
    var trigger by remember(key) { mutableIntStateOf(0) }

    LaunchedEffect(key, trigger) {
        if (data == null) loading = true else refreshing = true
        error = null
        try {
            data = loader()
        } catch (e: Exception) {
            error = e.message ?: "Could not load data. Please try again."
        } finally {
            loading = false
            refreshing = false
        }
    }

    return AsyncDataState(
        data = data,
        loading = loading,
        refreshing = refreshing,
        error = error,
        reload = { trigger++ }
    )
}

data class AsyncDataState<T>(
    val data: T?,
    val loading: Boolean,
    val refreshing: Boolean,
    val error: String?,
    val reload: () -> Unit
)

/**
 * Reusable, zero-confusion Email + 6-digit OTP verification section with live resend countdown,
 * inline error/success messages, and clear inbox/spam guidance.
 */
@Composable
fun EmailOtpVerifySection(
    email: String,
    onEmailChange: (String) -> Unit,
    emailToken: String,
    onEmailTokenChange: (String) -> Unit,
    placeholder: String = "e.g. student.name@gmail.com",
    helperText: String = "1) Type email  →  2) Tap Send OTP  →  3) Check inbox/spam & enter 6-digit code",
    onSendOtp: suspend (cleanEmail: String) -> Pair<String, Int>,
    onVerifyOtp: suspend (cleanEmail: String, code: String) -> String
) {
    val scope = rememberCoroutineScope()
    var otpSent by remember { mutableStateOf(false) }
    var otpCode by remember { mutableStateOf("") }
    var resendSeconds by remember { mutableIntStateOf(0) }
    var busy by remember { mutableStateOf(false) }
    var infoMsg by remember { mutableStateOf<String?>(null) }
    var errMsg by remember { mutableStateOf<String?>(null) }

    val cleanEmail = email.trim().lowercase()
    val emailLooksValid = Regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$").matches(cleanEmail)
    val verified = emailToken.isNotBlank()

    LaunchedEffect(resendSeconds) {
        if (resendSeconds > 0) {
            delay(1000)
            resendSeconds--
        }
    }

    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(14.dp),
        color = if (verified) BrandColors.Success.copy(alpha = 0.08f)
        else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.45f)
    ) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    "Email Verification *",
                    style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.Bold),
                    color = MaterialTheme.colorScheme.onSurface
                )
                StatusPill(
                    text = if (verified) "Verified" else if (otpSent) "OTP Sent" else "Required",
                    tone = when {
                        verified -> StatusTone.SUCCESS
                        otpSent -> StatusTone.INFO
                        else -> StatusTone.WARNING
                    }
                )
            }

            if (!verified) {
                Text(
                    text = helperText,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            LabeledTextField(
                label = "Email address *",
                value = email,
                onValueChange = {
                    onEmailChange(it)
                    if (verified) onEmailTokenChange("")
                    otpSent = false
                    otpCode = ""
                    infoMsg = null
                    errMsg = null
                },
                placeholder = placeholder,
                enabled = !busy && !verified,
                leadingIcon = { Icon(Icons.Filled.Email, contentDescription = null, modifier = Modifier.size(20.dp)) },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email)
            )

            if (verified) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Icon(Icons.Filled.CheckCircle, contentDescription = null, tint = BrandColors.Success, modifier = Modifier.size(18.dp))
                        Text(
                            "Email verified successfully",
                            style = MaterialTheme.typography.bodySmall.copy(fontWeight = FontWeight.SemiBold),
                            color = BrandColors.Success
                        )
                    }
                    TextButton(
                        contentPadding = PaddingValues(horizontal = 8.dp, vertical = 2.dp),
                        onClick = {
                            onEmailTokenChange("")
                            otpSent = false
                            otpCode = ""
                            infoMsg = null
                            errMsg = null
                            resendSeconds = 0
                        }
                    ) { Text("Change") }
                }
            } else {
                OutlinedButton(
                    enabled = !busy && emailLooksValid && resendSeconds == 0,
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier.fillMaxWidth().height(48.dp),
                    onClick = {
                        busy = true
                        errMsg = null
                        infoMsg = null
                        scope.launch {
                            try {
                                val (msg, waitSecs) = onSendOtp(cleanEmail)
                                otpSent = true
                                infoMsg = msg.ifBlank { "OTP sent! Check your Inbox and Spam folder." }
                                resendSeconds = waitSecs.coerceAtLeast(30)
                            } catch (e: Exception) {
                                errMsg = e.message ?: "Could not send OTP. Check email address and try again."
                            } finally {
                                busy = false
                            }
                        }
                    }
                ) {
                    if (busy && !otpSent) {
                        CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp)
                        Spacer(Modifier.width(8.dp))
                        Text("Sending OTP...")
                    } else {
                        Icon(Icons.Filled.MarkEmailRead, contentDescription = null, modifier = Modifier.size(17.dp))
                        Spacer(Modifier.width(7.dp))
                        Text(
                            when {
                                resendSeconds > 0 -> "Resend OTP in ${resendSeconds}s"
                                otpSent -> "Resend OTP"
                                else -> "Send OTP to Email"
                            }
                        )
                    }
                }

                if (!emailLooksValid && email.isNotBlank()) {
                    Text(
                        "Enter a valid email address, e.g. name@gmail.com",
                        style = MaterialTheme.typography.bodySmall,
                        color = BrandColors.Warning
                    )
                }

                infoMsg?.let { SuccessBanner(it) }

                if (otpSent) {
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(
                            "Enter 6-digit OTP *",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            OutlinedTextField(
                                value = otpCode,
                                onValueChange = { otpCode = it.filter(Char::isDigit).take(6); errMsg = null },
                                modifier = Modifier.weight(1f),
                                placeholder = { Text("123456") },
                                singleLine = true,
                                leadingIcon = { Icon(Icons.Filled.Pin, contentDescription = null, modifier = Modifier.size(18.dp)) },
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                                shape = RoundedCornerShape(12.dp),
                                colors = OutlinedTextFieldDefaults.colors(
                                    focusedBorderColor = MaterialTheme.colorScheme.primary,
                                    unfocusedBorderColor = MaterialTheme.colorScheme.outline,
                                    focusedContainerColor = MaterialTheme.colorScheme.surface,
                                    unfocusedContainerColor = MaterialTheme.colorScheme.surface
                                )
                            )
                            Button(
                                enabled = !busy && otpCode.length == 6,
                                shape = RoundedCornerShape(12.dp),
                                modifier = Modifier.height(54.dp),
                                onClick = {
                                    busy = true
                                    errMsg = null
                                    scope.launch {
                                        try {
                                            val token = onVerifyOtp(cleanEmail, otpCode)
                                            if (token.isBlank()) {
                                                errMsg = "Verification did not return a token. Try again."
                                            } else {
                                                onEmailTokenChange(token)
                                                infoMsg = "Email verified!"
                                            }
                                        } catch (e: Exception) {
                                            errMsg = e.message ?: "Invalid or expired OTP. Check code or resend."
                                        } finally {
                                            busy = false
                                        }
                                    }
                                }
                            ) {
                                if (busy) CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                                else Text("Verify")
                            }
                        }
                    }
                }

                errMsg?.let { ErrorBanner(it) }
            }
        }
    }
}
