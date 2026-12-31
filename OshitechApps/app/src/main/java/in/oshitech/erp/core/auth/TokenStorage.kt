package `in`.oshitech.erp.core.auth

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

private val Context.oshitechDataStore: DataStore<Preferences> by preferencesDataStore(name = "oshitech_secure_prefs")

enum class BackendMode(val id: String, val label: String, val description: String) {
    AUTO("auto", "Auto (Django Primary + FastAPI Failover)", "Uses Django first; falls back to FastAPI automatically on outage."),
    DJANGO("django", "Django Backend", "Connects directly to Django REST API (/)."),
    FASTAPI("fastapi", "FastAPI Backend", "Connects directly to FastAPI (/fast-api).");

    companion object {
        fun fromId(id: String?): BackendMode = entries.firstOrNull { it.id == id } ?: AUTO
    }
}

/**
 * Hardware-backed Android Keystore AES-256-GCM encrypted token storage + app preferences
 * including dual-backend (Django + FastAPI) mode & debug endpoint overrides.
 */
class TokenStorage(private val context: Context) {
    private val keyAlias = "oshitech_erp_token_key_v1"
    private val accessKey = stringPreferencesKey("enc_access_token")
    private val refreshKey = stringPreferencesKey("enc_refresh_token")
    private val darkModeKey = booleanPreferencesKey("pref_dark_mode")
    private val biometricLockKey = booleanPreferencesKey("pref_biometric_lock")
    private val fcmTokenKey = stringPreferencesKey("pref_fcm_token")
    private val backendModeKey = stringPreferencesKey("pref_backend_mode")
    private val debugFastApiUrlKey = stringPreferencesKey("debug_fastapi_url")
    private val debugDjangoUrlKey = stringPreferencesKey("debug_django_url")

    private val keyStore: KeyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }

    private fun getOrCreateKey(): SecretKey {
        val existing = keyStore.getKey(keyAlias, null) as? SecretKey
        if (existing != null) return existing
        val gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        gen.init(
            KeyGenParameterSpec.Builder(
                keyAlias,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build()
        )
        return gen.generateKey()
    }

    private fun encrypt(plain: String): String {
        return try {
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
            val iv = cipher.iv
            val bytes = cipher.doFinal(plain.toByteArray(Charsets.UTF_8))
            Base64.encodeToString(iv, Base64.NO_WRAP) + ":" + Base64.encodeToString(bytes, Base64.NO_WRAP)
        } catch (_: Exception) {
            ""
        }
    }

    private fun decrypt(encoded: String?): String? {
        if (encoded.isNullOrBlank() || !encoded.contains(":")) return null
        return try {
            val (ivB64, dataB64) = encoded.split(":", limit = 2)
            val iv = Base64.decode(ivB64, Base64.NO_WRAP)
            val data = Base64.decode(dataB64, Base64.NO_WRAP)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), GCMParameterSpec(128, iv))
            String(cipher.doFinal(data), Charsets.UTF_8)
        } catch (_: Exception) {
            null
        }
    }

    suspend fun saveTokens(access: String, refresh: String) {
        val encAccess = encrypt(access)
        val encRefresh = encrypt(refresh)
        context.oshitechDataStore.edit { prefs ->
            prefs[accessKey] = encAccess
            prefs[refreshKey] = encRefresh
        }
    }

    suspend fun getAccessToken(): String? {
        val prefs = context.oshitechDataStore.data.first()
        return decrypt(prefs[accessKey])
    }

    suspend fun getRefreshToken(): String? {
        val prefs = context.oshitechDataStore.data.first()
        return decrypt(prefs[refreshKey])
    }

    suspend fun clearTokens() {
        context.oshitechDataStore.edit { prefs ->
            prefs.remove(accessKey)
            prefs.remove(refreshKey)
        }
    }

    val darkModeFlow: Flow<Boolean?> = context.oshitechDataStore.data.map { it[darkModeKey] }

    suspend fun setDarkMode(enabled: Boolean) {
        context.oshitechDataStore.edit { it[darkModeKey] = enabled }
    }

    val biometricLockFlow: Flow<Boolean> = context.oshitechDataStore.data.map { it[biometricLockKey] ?: false }

    suspend fun isBiometricLockEnabled(): Boolean =
        context.oshitechDataStore.data.first()[biometricLockKey] ?: false

    suspend fun setBiometricLockEnabled(enabled: Boolean) {
        context.oshitechDataStore.edit { it[biometricLockKey] = enabled }
    }

    suspend fun getFcmToken(): String? =
        context.oshitechDataStore.data.first()[fcmTokenKey]?.takeIf { it.isNotBlank() }

    suspend fun setFcmToken(token: String) {
        context.oshitechDataStore.edit {
            if (token.isBlank()) it.remove(fcmTokenKey) else it[fcmTokenKey] = token.trim()
        }
    }

    val backendModeFlow: Flow<BackendMode> = context.oshitechDataStore.data.map {
        BackendMode.fromId(it[backendModeKey])
    }

    suspend fun getBackendMode(): BackendMode {
        return BackendMode.fromId(context.oshitechDataStore.data.first()[backendModeKey])
    }

    suspend fun setBackendMode(mode: BackendMode) {
        context.oshitechDataStore.edit { it[backendModeKey] = mode.id }
    }

    suspend fun getDebugFastApiUrl(): String? =
        context.oshitechDataStore.data.first()[debugFastApiUrlKey]?.takeIf { it.isNotBlank() }

    suspend fun setDebugFastApiUrl(url: String) {
        context.oshitechDataStore.edit {
            if (url.isBlank()) it.remove(debugFastApiUrlKey) else it[debugFastApiUrlKey] = url.trim().trimEnd('/')
        }
    }

    suspend fun getDebugDjangoUrl(): String? =
        context.oshitechDataStore.data.first()[debugDjangoUrlKey]?.takeIf { it.isNotBlank() }

    suspend fun setDebugDjangoUrl(url: String) {
        context.oshitechDataStore.edit {
            if (url.isBlank()) it.remove(debugDjangoUrlKey) else it[debugDjangoUrlKey] = url.trim().trimEnd('/')
        }
    }
}
