package `in`.oshitech.erp.ui.screens.public_hub

import android.annotation.SuppressLint
import android.webkit.CookieManager
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import `in`.oshitech.erp.ui.components.GradientHeroHeader

/**
 * In-app HTTPS WebView for PhonePe/Cashfree fee checkout, STRE Online Exam,
 * Registration, Status, Admit Card & Certificate views.
 */
@SuppressLint("SetJavaScriptEnabled")
@Composable
fun InAppWebViewScreen(
    title: String,
    url: String,
    darkTheme: Boolean,
    onPaymentReturn: ((String) -> Unit)? = null,
    onBack: () -> Unit
) {
    var progress by remember { mutableIntStateOf(0) }
    var currentUrl by remember { mutableStateOf(url) }
    var returnHandled by remember { mutableStateOf(false) }

    Column(modifier = Modifier.fillMaxSize()) {
        GradientHeroHeader(
            title = title,
            subtitle = currentUrl.substringBefore("?").take(55),
            onBack = onBack,
            darkTheme = darkTheme
        )
        if (progress in 1..99) {
            LinearProgressIndicator(
                progress = { progress / 100f },
                modifier = Modifier.fillMaxWidth().height(3.dp)
            )
        }
        AndroidView(
            modifier = Modifier.fillMaxSize(),
            factory = { ctx ->
                WebView(ctx).apply {
                    settings.javaScriptEnabled = true
                    settings.domStorageEnabled = true
                    settings.loadWithOverviewMode = true
                    settings.useWideViewPort = true
                    CookieManager.getInstance().setAcceptCookie(true)
                    CookieManager.getInstance().setAcceptThirdPartyCookies(this, true)
                    webViewClient = object : WebViewClient() {
                        override fun onPageFinished(view: WebView?, loadedUrl: String?) {
                            if (loadedUrl != null) {
                                currentUrl = loadedUrl
                                if (!returnHandled && onPaymentReturn != null &&
                                    loadedUrl.contains("oshitech.in/stre/status") &&
                                    (loadedUrl.contains("order=") || loadedUrl.contains("cf_order="))
                                ) {
                                    returnHandled = true
                                    onPaymentReturn(loadedUrl)
                                }
                            }
                        }
                    }
                    webChromeClient = object : WebChromeClient() {
                        override fun onProgressChanged(view: WebView?, newProgress: Int) {
                            progress = newProgress
                        }
                    }
                    loadUrl(url)
                }
            }
        )
    }
}
