package `in`.oshitech.erp

import android.Manifest
import android.content.pm.PackageManager
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Fingerprint
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import androidx.fragment.app.FragmentActivity
import `in`.oshitech.erp.core.auth.SessionState
import `in`.oshitech.erp.core.util.AppUpdateChecker
import `in`.oshitech.erp.core.util.AppUpdateInfo
import `in`.oshitech.erp.core.util.BiometricHelper
import `in`.oshitech.erp.ui.components.PrimaryButton
import `in`.oshitech.erp.ui.navigation.OshitechNavApp
import `in`.oshitech.erp.ui.theme.OshitechTheme
import kotlinx.coroutines.launch

class MainActivity : FragmentActivity() {
    private val notifPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { /* Granted or dismissed gracefully */ }

    override fun onCreate(savedInstanceState: Bundle?) {
        installSplashScreen()
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(Color.TRANSPARENT)
        )

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            notifPermLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        }

        val app = application as OshitechApp
        setContent {
            val systemDark = isSystemInDarkTheme()
            val storedDark by app.tokenStorage.darkModeFlow.collectAsState(initial = null)
            val biometricEnabled by app.tokenStorage.biometricLockFlow.collectAsState(initial = false)
            val sessionState by app.authRepository.state.collectAsState()
            val darkTheme = storedDark ?: systemDark
            val scope = rememberCoroutineScope()
            var updateInfo by remember { mutableStateOf<AppUpdateInfo?>(null) }
            var unlocked by remember { mutableStateOf(false) }
            var lockError by remember { mutableStateOf<String?>(null) }

            LaunchedEffect(Unit) {
                app.authRepository.bootstrap()
                updateInfo = AppUpdateChecker.check(app.apiClient)
            }

            fun promptUnlock() {
                lockError = null
                BiometricHelper.authenticate(
                    activity = this@MainActivity,
                    onSuccess = { unlocked = true },
                    onError = { lockError = it }
                )
            }

            val needsLock = biometricEnabled && sessionState is SessionState.SignedIn && !unlocked &&
                BiometricHelper.canAuthenticate(this@MainActivity)

            LaunchedEffect(needsLock) {
                if (needsLock) promptUnlock()
            }

            OshitechTheme(darkTheme = darkTheme) {
                if (needsLock) {
                    Box(
                        modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).padding(24.dp),
                        contentAlignment = Alignment.Center
                    ) {
                        Column(
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(12.dp)
                        ) {
                            Icon(Icons.Filled.Fingerprint, contentDescription = null, modifier = Modifier.size(64.dp), tint = MaterialTheme.colorScheme.primary)
                            Text("Oshitech ERP Locked", style = MaterialTheme.typography.headlineSmall)
                            Text("Authenticate with fingerprint, face, or PIN to continue.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            lockError?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error) }
                            PrimaryButton("Unlock App", onClick = ::promptUnlock)
                        }
                    }
                } else {
                    OshitechNavApp(
                        api = app.apiClient,
                        authRepo = app.authRepository,
                        darkTheme = darkTheme,
                        onToggleTheme = {
                            scope.launch { app.tokenStorage.setDarkMode(!darkTheme) }
                        }
                    )
                }

                updateInfo?.let { info ->
                    AlertDialog(
                        onDismissRequest = { if (!info.forceUpdate) updateInfo = null },
                        title = { Text("Update Available (v${info.latestVersionName})") },
                        text = {
                            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Text(
                                    if (info.forceUpdate) {
                                        "A required update is available. Please update now to continue using Oshitech ERP."
                                    } else {
                                        "A newer version of Oshitech ERP is ready to download. Your data and login stay safe."
                                    },
                                    style = MaterialTheme.typography.bodyMedium
                                )
                                if (info.releaseNotes.isNotBlank()) {
                                    Text(info.releaseNotes, style = MaterialTheme.typography.bodySmall)
                                }
                            }
                        },
                        confirmButton = {
                            Button(onClick = { AppUpdateChecker.openDownload(this@MainActivity, info) }) {
                                Text("Update Now")
                            }
                        },
                        dismissButton = if (!info.forceUpdate) {
                            {
                                TextButton(onClick = { updateInfo = null }) {
                                    Text("Later")
                                }
                            }
                        } else null
                    )
                }
            }
        }
    }
}
