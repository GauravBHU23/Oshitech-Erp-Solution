package `in`.oshitech.erp.ui.screens.account

import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Dns
import androidx.compose.material.icons.filled.ErrorOutline
import androidx.compose.material.icons.filled.Speed
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import `in`.oshitech.erp.BuildConfig
import `in`.oshitech.erp.core.auth.BackendMode
import `in`.oshitech.erp.core.network.ApiClient
import `in`.oshitech.erp.core.network.BackendHealthReport
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch

/** Dual-Backend (Django + FastAPI) Selector & Live Health Diagnostics Screen. */
@Composable
fun BackendStatusScreen(
    api: ApiClient,
    darkTheme: Boolean,
    onBack: () -> Unit
) {
    val scope = rememberCoroutineScope()
    var mode by remember { mutableStateOf(api.backendMode) }
    var fastApiUrl by remember { mutableStateOf(api.fastApiBaseUrl) }
    var djangoUrl by remember { mutableStateOf(api.djangoBaseUrl) }
    var reports by remember { mutableStateOf<List<BackendHealthReport>>(emptyList()) }
    var checking by remember { mutableStateOf(false) }
    var savedMsg by remember { mutableStateOf<String?>(null) }

    fun runHealthChecks() {
        checking = true
        scope.launch {
            reports = coroutineScope {
                val d = async { api.checkHealth("Django Backend (Primary)", djangoUrl.trim().trimEnd('/')) }
                val f = async { api.checkHealth("FastAPI Backend (Failover)", fastApiUrl.trim().trimEnd('/')) }
                listOf(d.await(), f.await())
            }
            checking = false
        }
    }

    LaunchedEffect(Unit) { runHealthChecks() }

    DataScreenScaffold(
        title = "Backend Server Status",
        subtitle = "Active served by: ${api.lastServedBy}",
        onBack = onBack,
        darkTheme = darkTheme,
        isRefreshing = checking,
        onRefresh = ::runHealthChecks
    ) {
        savedMsg?.let { SuccessBanner(it) }

        SectionLabel("Routing Mode (Django + FastAPI)")
        OshitechCard {
            BackendMode.entries.forEach { option ->
                Row(
                    modifier = Modifier.fillMaxWidth().padding(vertical = 6.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    RadioButton(
                        selected = mode == option,
                        onClick = {
                            mode = option
                            api.backendMode = option
                            scope.launch {
                                api.tokenStorage.setBackendMode(option)
                                savedMsg = "Switched mode to ${option.label}"
                            }
                        }
                    )
                    Spacer(Modifier.width(8.dp))
                    Column(modifier = Modifier.weight(1f)) {
                        Text(option.label, style = MaterialTheme.typography.titleSmall)
                        Text(option.description, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }

        SectionLabel("Live Health Checks")
        if (checking && reports.isEmpty()) {
            Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator()
            }
        }
        reports.forEach { r ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Icon(
                            if (r.healthy) Icons.Filled.CheckCircle else Icons.Filled.ErrorOutline,
                            contentDescription = null,
                            tint = if (r.healthy) `in`.oshitech.erp.ui.theme.BrandColors.Success else `in`.oshitech.erp.ui.theme.BrandColors.Danger
                        )
                        Text(r.name, style = MaterialTheme.typography.titleMedium)
                    }
                    StatusPill(if (r.healthy) "READY" else "OFFLINE", if (r.healthy) StatusTone.SUCCESS else StatusTone.DANGER)
                }
                Spacer(Modifier.height(6.dp))
                InfoRow("Endpoint", r.url)
                InfoRow("Latency", "${r.latencyMs} ms")
                InfoRow("PostgreSQL DB", if (r.databaseOk) "Connected" else "Issue / Offline")
                InfoRow("Redis Cache", if (r.cacheOk) "Connected" else "Issue / Offline")
                InfoRow("Release", r.release)
                r.error?.let { InfoRow("Error", it) }
            }
        }

        PrimaryButton("Re-check Both Backends", loading = checking, onClick = ::runHealthChecks)

        if (BuildConfig.DEBUG) {
            SectionLabel("Debug Endpoint Overrides")
            OshitechCard {
                LabeledTextField("Django URL (Primary)", djangoUrl, { djangoUrl = it }, placeholder = "https://oshitech.in")
                Spacer(Modifier.height(8.dp))
                LabeledTextField("FastAPI URL (Failover)", fastApiUrl, { fastApiUrl = it }, placeholder = "https://oshitech.in/fast-api")
                Spacer(Modifier.height(10.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(
                        modifier = Modifier.weight(1f),
                        onClick = {
                            djangoUrl = "https://oshitech.in"
                            fastApiUrl = "https://oshitech.in/fast-api"
                        }
                    ) { Text("Live Site") }
                    OutlinedButton(
                        modifier = Modifier.weight(1f),
                        onClick = {
                            djangoUrl = "https://10.0.2.2:8443"
                            fastApiUrl = "https://10.0.2.2:8443/fast-api"
                        }
                    ) { Text("Local Dev") }
                }
                Spacer(Modifier.height(8.dp))
                OutlinedButton(
                    modifier = Modifier.fillMaxWidth(),
                    onClick = {
                        val f = fastApiUrl.trim().trimEnd('/')
                        val d = djangoUrl.trim().trimEnd('/')
                        api.fastApiBaseUrl = f
                        api.djangoBaseUrl = d
                        scope.launch {
                            api.tokenStorage.setDebugFastApiUrl(f)
                            api.tokenStorage.setDebugDjangoUrl(d)
                            savedMsg = "Saved Django & FastAPI URLs."
                            runHealthChecks()
                        }
                    }
                ) {
                    Icon(Icons.Filled.Dns, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text("Save Debug URLs & Test")
                }
            }
        } else {
            OshitechCard {
                InfoRow("Django Base (Primary)", api.djangoBaseUrl)
                InfoRow("FastAPI Base (Failover)", api.fastApiBaseUrl)
            }
        }
    }
}
