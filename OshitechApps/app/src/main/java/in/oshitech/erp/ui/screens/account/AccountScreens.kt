package `in`.oshitech.erp.ui.screens.account

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import `in`.oshitech.erp.BuildConfig
import `in`.oshitech.erp.core.auth.AuthRepository
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.AppUpdateChecker
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.launch
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody

@Composable
fun ProfileScreen(
    api: ApiClient,
    authRepo: AuthRepository,
    darkTheme: Boolean,
    onToggleTheme: () -> Unit,
    onChangePassword: () -> Unit,
    onOpenBackendStatus: () -> Unit,
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getObject("/api/v1/auth/profile/") }

    var firstName by remember { mutableStateOf("") }
    var lastName by remember { mutableStateOf("") }
    var phone by remember { mutableStateOf("") }
    var qualification by remember { mutableStateOf("") }
    var isPublic by remember { mutableStateOf(false) }
    var role by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var photoUrl by remember { mutableStateOf<String?>(null) }
    var pickedPhotoUri by remember { mutableStateOf<Uri?>(null) }
    var saving by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var showLogoutConfirm by remember { mutableStateOf(false) }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) pickedPhotoUri = uri
    }

    LaunchedEffect(state.data) {
        val p = state.data ?: return@LaunchedEffect
        firstName = p.str("first_name")
        lastName = p.str("last_name")
        phone = p.str("phone")
        qualification = p.str("qualification")
        isPublic = p.bool("is_public")
        role = p.str("role")
        email = p.str("email")
        photoUrl = p.str("profile_photo").takeIf { it.isNotBlank() }?.let { api.absoluteUrl(it) }
    }

    DataScreenScaffold(
        title = "My Profile",
        subtitle = email.ifBlank { role.replace('_', ' ') },
        onBack = onBack,
        darkTheme = darkTheme,
        isLoading = state.loading,
        isRefreshing = state.refreshing,
        error = state.error,
        onRefresh = state.reload
    ) {
        OshitechCard {
            Column(modifier = Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                Box(
                    modifier = Modifier.size(90.dp).clip(CircleShape).background(MaterialTheme.colorScheme.primaryContainer),
                    contentAlignment = Alignment.Center
                ) {
                    val imgModel = pickedPhotoUri ?: photoUrl
                    if (imgModel != null) {
                        AsyncImage(
                            model = imgModel,
                            contentDescription = "Profile photo",
                            contentScale = ContentScale.Crop,
                            modifier = Modifier.fillMaxSize()
                        )
                    } else {
                        Icon(Icons.Filled.Person, contentDescription = null, modifier = Modifier.size(44.dp), tint = MaterialTheme.colorScheme.primary)
                    }
                }
                Spacer(Modifier.height(8.dp))
                TextButton(onClick = { picker.launch("image/*") }) {
                    Icon(Icons.Filled.CameraAlt, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text("Change Photo")
                }
                StatusPill(role)
            }
        }

        message?.let { SuccessBanner(it) }
        error?.let { ErrorBanner(it) }

        OshitechCard {
            LabeledTextField("First Name", firstName, { firstName = it })
            Spacer(Modifier.height(10.dp))
            LabeledTextField("Last Name", lastName, { lastName = it })
            Spacer(Modifier.height(10.dp))
            LabeledTextField("Phone Number", phone, { phone = it })
            if (role == "teacher") {
                Spacer(Modifier.height(10.dp))
                LabeledTextField("Qualification", qualification, { qualification = it })
                Spacer(Modifier.height(8.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text("Show on public teachers page", style = MaterialTheme.typography.bodyMedium)
                    Switch(checked = isPublic, onCheckedChange = { isPublic = it })
                }
            }
            Spacer(Modifier.height(14.dp))
            PrimaryButton("Save Profile", loading = saving, onClick = {
                saving = true; error = null; message = null
                scope.launch {
                    try {
                        val form = MultipartBody.Builder().setType(MultipartBody.FORM)
                            .addFormDataPart("first_name", firstName.trim())
                            .addFormDataPart("last_name", lastName.trim())
                            .addFormDataPart("phone", phone.trim())
                        if (role == "teacher") {
                            form.addFormDataPart("qualification", qualification.trim())
                            form.addFormDataPart("is_public", isPublic.toString())
                        }
                        pickedPhotoUri?.let { uri ->
                            val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                            val mime = context.contentResolver.getType(uri) ?: "image/jpeg"
                            if (bytes != null) {
                                form.addFormDataPart("profile_photo", "profile.jpg", bytes.toRequestBody(mime.toMediaTypeOrNull()))
                            }
                        }
                        api.patchMultipart("/api/v1/auth/profile/", form.build())
                        authRepo.refreshUser()
                        pickedPhotoUri = null
                        state.reload()
                        message = "Profile updated successfully."
                    } catch (e: Exception) {
                        error = e.message
                    } finally {
                        saving = false
                    }
                }
            })
        }

        OshitechCard {
            val bioEnabled by api.tokenStorage.biometricLockFlow.collectAsState(initial = false)
            val bioAvailable = remember { `in`.oshitech.erp.core.util.BiometricHelper.canAuthenticate(context) }

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(if (darkTheme) Icons.Filled.DarkMode else Icons.Filled.LightMode, contentDescription = null)
                    Spacer(Modifier.width(10.dp))
                    Text("Dark Mode", style = MaterialTheme.typography.titleSmall)
                }
                Switch(checked = darkTheme, onCheckedChange = { onToggleTheme() })
            }
            if (bioAvailable) {
                HorizontalDivider(modifier = Modifier.padding(vertical = 10.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Filled.Fingerprint, contentDescription = null)
                        Spacer(Modifier.width(10.dp))
                        Text("Fingerprint / PIN App Lock", style = MaterialTheme.typography.titleSmall)
                    }
                    Switch(
                        checked = bioEnabled,
                        onCheckedChange = { checked ->
                            scope.launch {
                                api.tokenStorage.setBiometricLockEnabled(checked)
                                message = if (checked) "App lock enabled." else "App lock disabled."
                            }
                        }
                    )
                }
            }
            HorizontalDivider(modifier = Modifier.padding(vertical = 10.dp))
            TextButton(onClick = {
                scope.launch {
                    val info = AppUpdateChecker.check(api)
                    if (info != null) {
                        AppUpdateChecker.openDownload(context, info)
                        message = "Update v${info.latestVersionName} opened for download."
                    } else {
                        message = "You are on the latest version (v${BuildConfig.VERSION_NAME})."
                    }
                }
            }, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Filled.SystemUpdate, contentDescription = null)
                Spacer(Modifier.width(8.dp))
                Text("Check for Updates")
            }
            TextButton(onClick = onOpenBackendStatus, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Filled.Dns, contentDescription = null)
                Spacer(Modifier.width(8.dp))
                Text("Backend Status (${api.lastServedBy})")
            }
            TextButton(onClick = onChangePassword, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Filled.LockReset, contentDescription = null)
                Spacer(Modifier.width(8.dp))
                Text("Change Password")
            }
            TextButton(onClick = { showLogoutConfirm = true }, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.AutoMirrored.Filled.Logout, contentDescription = null, tint = MaterialTheme.colorScheme.error)
                Spacer(Modifier.width(8.dp))
                Text("Sign Out", color = MaterialTheme.colorScheme.error)
            }
            Text(
                "App Version ${BuildConfig.VERSION_NAME}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.align(Alignment.CenterHorizontally).padding(top = 6.dp)
            )
        }
    }

    if (showLogoutConfirm) {
        AlertDialog(
            onDismissRequest = { showLogoutConfirm = false },
            title = { Text("Sign Out") },
            text = { Text("Are you sure you want to sign out of Oshitech ERP?") },
            confirmButton = {
                Button(
                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error),
                    onClick = {
                        showLogoutConfirm = false
                        scope.launch { authRepo.logout() }
                    }
                ) { Text("Sign Out") }
            },
            dismissButton = { TextButton(onClick = { showLogoutConfirm = false }) { Text("Cancel") } }
        )
    }
}

@Composable
fun ChangePasswordScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var current by remember { mutableStateOf("") }
    var newPass by remember { mutableStateOf("") }
    var confirm by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold(
        title = "Change Password",
        subtitle = "Other active devices will be signed out",
        onBack = onBack,
        darkTheme = darkTheme
    ) {
        message?.let { SuccessBanner(it) }
        error?.let { ErrorBanner(it) }
        OshitechCard {
            PasswordTextField(
                label = "Current password",
                value = current,
                onValueChange = { current = it },
                placeholder = "Enter your current password"
            )
            Spacer(Modifier.height(10.dp))
            PasswordTextField(
                label = "New password",
                value = newPass,
                onValueChange = { newPass = it },
                placeholder = "Create a new password",
                supportingText = "At least 8 characters with letters & numbers."
            )
            Spacer(Modifier.height(10.dp))
            PasswordTextField(
                label = "Confirm new password",
                value = confirm,
                onValueChange = { confirm = it },
                placeholder = "Re-type your new password"
            )
            Spacer(Modifier.height(16.dp))
            PrimaryButton("Update Password", loading = busy, onClick = {
                if (newPass != confirm) {
                    error = "New passwords do not match."
                    return@PrimaryButton
                }
                busy = true; error = null; message = null
                scope.launch {
                    try {
                        val res = api.postObject("/api/v1/auth/change-password/", buildJsonObject {
                            put("current_password", current)
                            put("new_password", newPass)
                        })
                        message = res.str("detail").ifBlank { "Password updated successfully." }
                        current = ""; newPass = ""; confirm = ""
                    } catch (e: Exception) {
                        error = e.message
                    } finally {
                        busy = false
                    }
                }
            })
        }
    }
}

/** Student & Parent in-app notifications (/api/v1/notifications/). */
@Composable
fun NotificationsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getObject("/api/v1/notifications/") }
    val items = state.data?.arr("items").orEmpty()

    DataScreenScaffold(
        title = "Notifications",
        subtitle = "${state.data?.int("unread_count") ?: 0} unread alerts",
        onBack = onBack,
        darkTheme = darkTheme,
        isLoading = state.loading,
        isRefreshing = state.refreshing,
        error = state.error,
        onRefresh = state.reload,
        actions = {
            if (items.any { !it.bool("is_read") }) {
                HeaderIconButton(Icons.Filled.DoneAll, "Mark all read", onClick = {
                    scope.launch {
                        val unreadKeys = items.filter { !it.bool("is_read") }.map { it.str("key") }
                        if (unreadKeys.isNotEmpty()) {
                            runCatching {
                                api.postObject("/api/v1/notifications/", buildJsonObject {
                                    putJsonArray("keys") { unreadKeys.forEach { add(kotlinx.serialization.json.JsonPrimitive(it)) } }
                                })
                                state.reload()
                            }
                        }
                    }
                })
            }
        }
    ) {
        if (items.isEmpty()) {
            EmptyState("You're all caught up! No notifications yet.", Icons.Filled.NotificationsNone)
        } else {
            items.forEach { item ->
                val isRead = item.bool("is_read")
                OshitechCard(
                    onClick = {
                        if (!isRead) {
                            scope.launch {
                                runCatching {
                                    api.postObject("/api/v1/notifications/", buildJsonObject {
                                        putJsonArray("keys") { add(kotlinx.serialization.json.JsonPrimitive(item.str("key"))) }
                                    })
                                    state.reload()
                                }
                            }
                        }
                    }
                ) {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(item.str("title"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                        if (!isRead) StatusPill("New", StatusTone.INFO)
                    }
                    Spacer(Modifier.height(4.dp))
                    Text(item.str("body"), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(4.dp))
                    Text(FormatUtils.shortDate(item.str("created_at")), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}
