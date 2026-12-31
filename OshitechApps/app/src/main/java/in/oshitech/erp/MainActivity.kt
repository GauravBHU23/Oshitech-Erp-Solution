package `in`.oshitech.erp

import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.unit.dp
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import `in`.oshitech.erp.core.util.AppUpdateChecker
import `in`.oshitech.erp.core.util.AppUpdateInfo
import `in`.oshitech.erp.ui.navigation.OshitechNavApp
import `in`.oshitech.erp.ui.theme.OshitechTheme
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        installSplashScreen()
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(Color.TRANSPARENT)
        )

        val app = application as OshitechApp
        setContent {
            val systemDark = isSystemInDarkTheme()
            val storedDark by app.tokenStorage.darkModeFlow.collectAsState(initial = null)
            val darkTheme = storedDark ?: systemDark
            val scope = rememberCoroutineScope()
            var updateInfo by remember { mutableStateOf<AppUpdateInfo?>(null) }

            LaunchedEffect(Unit) {
                app.authRepository.bootstrap()
                updateInfo = AppUpdateChecker.check(app.apiClient)
            }

            OshitechTheme(darkTheme = darkTheme) {
                OshitechNavApp(
                    api = app.apiClient,
                    authRepo = app.authRepository,
                    darkTheme = darkTheme,
                    onToggleTheme = {
                        scope.launch { app.tokenStorage.setDarkMode(!darkTheme) }
                    }
                )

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
