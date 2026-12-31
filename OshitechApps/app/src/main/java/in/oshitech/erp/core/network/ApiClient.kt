package `in`.oshitech.erp.core.network

import `in`.oshitech.erp.BuildConfig
import `in`.oshitech.erp.core.auth.BackendMode
import `in`.oshitech.erp.core.auth.TokenStorage
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.DeserializationStrategy
import kotlinx.serialization.json.*
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.logging.HttpLoggingInterceptor
import java.io.IOException
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

class ApiException(
    val statusCode: Int,
    override val message: String,
    val code: String? = null,
    val rawBody: String = ""
) : Exception(message)

sealed class LoginOutcome {
    data class Authenticated(val user: JsonObject) : LoginOutcome()
    data class EmailOtpRequired(
        val challengeId: String,
        val emailHint: String,
        val detail: String,
        val resendAfter: Int
    ) : LoginOutcome()
}

data class BackendHealthReport(
    val name: String,
    val url: String,
    val healthy: Boolean,
    val latencyMs: Long,
    val databaseOk: Boolean,
    val cacheOk: Boolean,
    val release: String,
    val error: String? = null
)

/**
 * Dual-Backend HTTP client supporting BOTH Django (/) and FastAPI (/fast-api)!
 * - Mode AUTO: Django primary with seamless automatic failover to FastAPI on network/502/503/504 errors.
 * - Mode DJANGO: Uses Django exclusively.
 * - Mode FASTAPI: Uses FastAPI exclusively.
 *
 * Also supports:
 * - X-Client: mobile header on every request
 * - CSRF double-submit cookies isolated per backend base path
 * - Single-flight Bearer token refresh on 401
 * - Automatic pagination follower (max 50 pages)
 * - Multipart uploads (photos, registration, CSV/Excel import, notices)
 */
class ApiClient(val tokenStorage: TokenStorage) {
    val json = Json {
        ignoreUnknownKeys = true
        coerceInputValues = true
        explicitNulls = false
        isLenient = true
    }

    private val jsonMediaType = "application/json; charset=utf-8".toMediaType()
    private val cookieJar = OshitechCookieJar()
    private val refreshMutex = Mutex()
    private val sessionVersion = AtomicInteger(0)

    @Volatile
    var backendMode: BackendMode = BackendMode.AUTO

    @Volatile
    var fastApiBaseUrl: String = BuildConfig.FASTAPI_BASE_URL.trimEnd('/')

    @Volatile
    var djangoBaseUrl: String = BuildConfig.DJANGO_BASE_URL.trimEnd('/')

    @Volatile
    var lastServedBy: String = "Django"
        private set

    @Volatile
    var offlineCache: `in`.oshitech.erp.core.util.OfflineCache? = null

    @Volatile
    var lastResponseFromCache: Boolean = false
        private set

    /** Currently preferred base URL for image loading & WebView origins. */
    val baseUrl: String
        get() = when (backendMode) {
            BackendMode.FASTAPI -> fastApiBaseUrl
            BackendMode.DJANGO -> djangoBaseUrl
            BackendMode.AUTO -> djangoBaseUrl
        }

    val okHttp: OkHttpClient = OkHttpClient.Builder()
        .cookieJar(cookieJar)
        .connectTimeout(20, TimeUnit.SECONDS)
        .readTimeout(25, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .apply {
            if (BuildConfig.DEBUG) {
                addInterceptor(HttpLoggingInterceptor().apply {
                    level = HttpLoggingInterceptor.Level.BASIC
                    redactHeader("Authorization")
                    redactHeader("Cookie")
                    redactHeader("Set-Cookie")
                    redactHeader("X-CSRFToken")
                })
            }
        }
        .build()

    /** OkHttp client dedicated to Coil image loading with Bearer auth header. */
    val imageOkHttp: OkHttpClient by lazy {
        okHttp.newBuilder()
            .addInterceptor { chain ->
                val req = chain.request()
                val reqHost = req.url.host
                val fastHost = fastApiBaseUrl.toHttpUrlOrNull()?.host
                val djangoHost = djangoBaseUrl.toHttpUrlOrNull()?.host
                if (reqHost == fastHost || reqHost == djangoHost) {
                    val token = kotlinx.coroutines.runBlocking { tokenStorage.getAccessToken() }
                    val builder = req.newBuilder().header("X-Client", "mobile")
                    if (!token.isNullOrBlank()) {
                        builder.header("Authorization", "Bearer $token")
                    }
                    chain.proceed(builder.build())
                } else {
                    chain.proceed(req)
                }
            }
            .build()
    }

    suspend fun initBaseUrl() {
        backendMode = tokenStorage.getBackendMode()
        if (BuildConfig.DEBUG) {
            tokenStorage.getDebugFastApiUrl()?.let { fastApiBaseUrl = it }
            tokenStorage.getDebugDjangoUrl()?.let { djangoBaseUrl = it }
        }
    }

    private fun candidateBases(): List<Pair<String, String>> = when (backendMode) {
        BackendMode.DJANGO -> listOf("Django" to djangoBaseUrl)
        BackendMode.FASTAPI -> listOf("FastAPI" to fastApiBaseUrl)
        BackendMode.AUTO -> {
            if (djangoBaseUrl == fastApiBaseUrl) listOf("Django" to djangoBaseUrl)
            else listOf("Django" to djangoBaseUrl, "FastAPI" to fastApiBaseUrl)
        }
    }

    fun absoluteUrl(pathOrUrl: String, targetBase: String = baseUrl): String {
        if (pathOrUrl.startsWith("http://", true) || pathOrUrl.startsWith("https://", true)) {
            return pathOrUrl
        }
        val clean = if (pathOrUrl.startsWith("/")) pathOrUrl else "/$pathOrUrl"
        return "${targetBase.trimEnd('/')}$clean"
    }

    private fun shouldFailover(statusCode: Int): Boolean = statusCode in listOf(502, 503, 504)

    // ------------------------------------------------------------------ Health Diagnostics

    suspend fun checkHealth(name: String, targetBase: String): BackendHealthReport = withContext(Dispatchers.IO) {
        val started = System.currentTimeMillis()
        try {
            val healthReq = Request.Builder()
                .url(absoluteUrl("/api/health/", targetBase))
                .header("X-Client", "mobile")
                .get()
                .build()
            var dbOk = false
            var cacheOk = false
            var statusOk = false
            var httpCode = 0
            okHttp.newCall(healthReq).execute().use { res ->
                httpCode = res.code
                val raw = res.body?.string().orEmpty()
                statusOk = res.isSuccessful
                runCatching {
                    val checks = json.parseToJsonElement(raw).jsonObject.obj("checks")
                    dbOk = checks?.bool("database") == true
                    cacheOk = checks?.bool("cache") == true
                }
            }
            val release = runCatching {
                val verReq = Request.Builder()
                    .url(absoluteUrl("/api/version/", targetBase))
                    .header("X-Client", "mobile")
                    .get()
                    .build()
                okHttp.newCall(verReq).execute().use { res ->
                    if (res.isSuccessful) {
                        json.parseToJsonElement(res.body?.string().orEmpty()).jsonObject.str("release", "ok")
                    } else "—"
                }
            }.getOrDefault("—")

            BackendHealthReport(
                name = name,
                url = targetBase,
                healthy = statusOk,
                latencyMs = System.currentTimeMillis() - started,
                databaseOk = dbOk,
                cacheOk = cacheOk,
                release = release,
                error = when {
                    statusOk -> null
                    httpCode == 404 && name.contains("FastAPI", ignoreCase = true) ->
                        "Not deployed at this URL yet (HTTP 404). App is live on Django."
                    else -> "HTTP $httpCode"
                }
            )
        } catch (e: Exception) {
            BackendHealthReport(
                name = name,
                url = targetBase,
                healthy = false,
                latencyMs = System.currentTimeMillis() - started,
                databaseOk = false,
                cacheOk = false,
                release = "—",
                error = e.message ?: "Unreachable"
            )
        }
    }

    // ------------------------------------------------------------------ CSRF

    private suspend fun ensureCsrfCookie(targetBase: String) = withContext(Dispatchers.IO) {
        val url = absoluteUrl("/api/v1/auth/csrf/", targetBase).toHttpUrlOrNull()
            ?: throw ApiException(0, "Invalid server URL configuration.")
        if (!cookieJar.getCsrfToken(url).isNullOrBlank()) return@withContext
        val req = Request.Builder()
            .url(url)
            .header("X-Client", "mobile")
            .get()
            .build()
        okHttp.newCall(req).execute().use { res ->
            if (!res.isSuccessful) {
                throw ApiException(res.code, "Could not initialize secure session (HTTP ${res.code}).")
            }
        }
    }

    private suspend fun csrfPost(path: String, payload: JsonObject): Pair<Int, String> = withContext(Dispatchers.IO) {
        val candidates = candidateBases()
        var lastError: Exception? = null
        for ((idx, pair) in candidates.withIndex()) {
            val (name, targetBase) = pair
            try {
                ensureCsrfCookie(targetBase)
                val url = absoluteUrl(path, targetBase).toHttpUrlOrNull()
                    ?: throw ApiException(0, "Invalid server URL.")
                val csrf = cookieJar.getCsrfToken(url).orEmpty()
                val req = Request.Builder()
                    .url(url)
                    .header("X-Client", "mobile")
                    .header("X-CSRFToken", csrf)
                    .post(payload.toString().toRequestBody(jsonMediaType))
                    .build()
                okHttp.newCall(req).execute().use { res ->
                    val raw = res.body?.string().orEmpty()
                    if (shouldFailover(res.code) && idx < candidates.lastIndex) {
                        lastError = ApiException(res.code, "$name unavailable (HTTP ${res.code})")
                        return@use
                    }
                    lastServedBy = name
                    return@withContext res.code to raw
                }
            } catch (e: IOException) {
                lastError = e
                if (idx == candidates.lastIndex) throw e
            } catch (e: ApiException) {
                lastError = e
                if (!shouldFailover(e.statusCode) || idx == candidates.lastIndex) throw e
            }
        }
        throw lastError ?: ApiException(503, "Both FastAPI and Django backends are unreachable.")
    }

    // ------------------------------------------------------------------ Auth flows

    suspend fun fetchCaptcha(): Pair<String, String> {
        val obj = getObject("/api/v1/auth/captcha/", authenticated = false)
        return obj.str("id") to obj.str("svg")
    }

    suspend fun login(
        email: String,
        password: String,
        portalRole: String,
        captchaId: String,
        captcha: String,
        turnstileToken: String,
        authenticatorCode: String = ""
    ): LoginOutcome {
        val payload = buildJsonObject {
            put("email", email.trim())
            put("password", password)
            put("portal_role", portalRole)
            put("captcha_id", captchaId)
            put("captcha", captcha.trim())
            put("turnstile_token", turnstileToken)
            put("authenticator_code", authenticatorCode.trim())
        }
        val (status, raw) = csrfPost("/api/v1/auth/login/", payload)
        if (status == 202) {
            val obj = runCatching { json.parseToJsonElement(raw).jsonObject }.getOrNull()
                ?: throw ApiException(status, "Admin verification required.")
            return LoginOutcome.EmailOtpRequired(
                challengeId = obj.str("challenge_id"),
                emailHint = obj.str("email_hint"),
                detail = obj.str("detail").ifBlank { "Enter the 6-digit code sent to your email." },
                resendAfter = obj.int("resend_after", 60)
            )
        }
        if (status !in 200..299) throw parseError(status, raw)
        return finishLogin(raw, portalRole)
    }

    suspend fun verifyAdminEmailOtp(challengeId: String, code: String, portalRole: String): LoginOutcome.Authenticated {
        val payload = buildJsonObject {
            put("challenge_id", challengeId)
            put("code", code.filter { it.isDigit() })
        }
        val (status, raw) = csrfPost("/api/v1/auth/login/verify-otp/", payload)
        if (status !in 200..299) throw parseError(status, raw)
        return finishLogin(raw, portalRole)
    }

    suspend fun resendAdminEmailOtp(challengeId: String): String {
        val payload = buildJsonObject { put("challenge_id", challengeId) }
        val (status, raw) = csrfPost("/api/v1/auth/login/resend-otp/", payload)
        if (status !in 200..299) throw parseError(status, raw)
        val obj = runCatching { json.parseToJsonElement(raw).jsonObject }.getOrNull()
        return obj?.str("detail").orEmpty().ifBlank { "A new code has been sent." }
    }

    private suspend fun finishLogin(raw: String, expectedRole: String): LoginOutcome.Authenticated {
        val obj = json.parseToJsonElement(raw).jsonObject
        val user = obj["user"]?.jsonObject ?: throw ApiException(502, "Invalid sign-in response.")
        val role = user.str("role")
        val tokens = obj["tokens"]?.jsonObject
        val access = tokens?.str("access").orEmpty()
        val refresh = tokens?.str("refresh").orEmpty()
        if (role.isBlank() || access.isBlank() || refresh.isBlank()) {
            throw ApiException(502, "Sign in did not return a valid mobile session.")
        }
        if (expectedRole.isNotBlank() && role != expectedRole) {
            logout()
            throw ApiException(403, "This account belongs to a different portal. Choose the correct portal to sign in.")
        }
        sessionVersion.incrementAndGet()
        tokenStorage.saveTokens(access, refresh)
        return LoginOutcome.Authenticated(user)
    }

    suspend fun requestPasswordReset(
        email: String,
        portalSlug: String,
        captchaId: String,
        captcha: String,
        turnstileToken: String
    ): String {
        val payload = buildJsonObject {
            put("email", email.trim())
            put("portal", portalSlug)
            put("captcha_id", captchaId)
            put("captcha", captcha.trim())
            put("turnstile_token", turnstileToken)
        }
        val (status, raw) = csrfPost("/api/v1/auth/forgot-password/", payload)
        if (status !in 200..299) throw parseError(status, raw)
        return runCatching { json.parseToJsonElement(raw).jsonObject.str("detail") }.getOrNull()
            ?.ifBlank { "A 6-digit code has been sent to your email." }
            ?: "A 6-digit code has been sent to your email."
    }

    suspend fun confirmPasswordReset(email: String, portalSlug: String, code: String, newPassword: String): String {
        val payload = buildJsonObject {
            put("email", email.trim())
            put("portal", portalSlug)
            put("code", code.trim())
            put("new_password", newPassword)
        }
        val (status, raw) = csrfPost("/api/v1/auth/forgot-password/confirm/", payload)
        if (status !in 200..299) throw parseError(status, raw)
        return runCatching { json.parseToJsonElement(raw).jsonObject.str("detail") }.getOrNull()
            ?.ifBlank { "Password updated. You can now sign in." }
            ?: "Password updated. You can now sign in."
    }

    suspend fun refreshSession(): String? {
        val versionAtStart = sessionVersion.get()
        return refreshMutex.withLock {
            if (sessionVersion.get() != versionAtStart) return@withLock null
            val refresh = tokenStorage.getRefreshToken() ?: return@withLock null
            val payload = buildJsonObject { put("refresh", refresh) }
            val (status, raw) = runCatching { csrfPost("/api/v1/auth/refresh/", payload) }
                .getOrElse { return@withLock null }
            if (sessionVersion.get() != versionAtStart) return@withLock null
            if (status !in 200..299) {
                if (status in listOf(400, 401, 403)) tokenStorage.clearTokens()
                return@withLock null
            }
            val obj = runCatching { json.parseToJsonElement(raw).jsonObject }.getOrNull()
            val tokens = obj?.get("tokens")?.jsonObject
            val newAccess = tokens?.str("access").orEmpty()
            val newRefresh = tokens?.str("refresh").orEmpty()
            if (newAccess.isBlank() || newRefresh.isBlank()) return@withLock null
            tokenStorage.saveTokens(newAccess, newRefresh)
            newAccess
        }
    }

    suspend fun logout() {
        val refresh = tokenStorage.getRefreshToken()
        sessionVersion.incrementAndGet()
        runCatching {
            csrfPost("/api/v1/auth/logout/", buildJsonObject {
                if (!refresh.isNullOrBlank()) put("refresh", refresh)
            })
        }
        tokenStorage.clearTokens()
        cookieJar.clear()
    }

    // ------------------------------------------------------------------ Generic requests (with Auto Failover)

    suspend fun requestRaw(
        path: String,
        method: String = "GET",
        jsonBody: JsonObject? = null,
        multipartBody: RequestBody? = null,
        authenticated: Boolean = true
    ): String = withContext(Dispatchers.IO) {
        val versionAtStart = sessionVersion.get()
        val body: RequestBody? = when {
            multipartBody != null -> multipartBody
            jsonBody != null -> jsonBody.toString().toRequestBody(jsonMediaType)
            method in listOf("POST", "PUT", "PATCH") -> "{}".toRequestBody(jsonMediaType)
            else -> null
        }

        suspend fun executeOn(targetBase: String, name: String, token: String?): Pair<Int, String> {
            val builder = Request.Builder()
                .url(absoluteUrl(path, targetBase))
                .header("X-Client", "mobile")
                .method(method, body)
            if (authenticated && !token.isNullOrBlank()) {
                builder.header("Authorization", "Bearer $token")
            }
            okHttp.newCall(builder.build()).execute().use { res ->
                val raw = res.body?.string().orEmpty()
                if (!shouldFailover(res.code)) {
                    lastServedBy = name
                }
                return res.code to raw
            }
        }

        val candidates = candidateBases()
        val initialToken = if (authenticated) tokenStorage.getAccessToken() else null
        var lastError: Exception? = null

        for ((idx, pair) in candidates.withIndex()) {
            val (name, targetBase) = pair
            try {
                var (status, raw) = executeOn(targetBase, name, initialToken)
                if (shouldFailover(status) && idx < candidates.lastIndex) {
                    lastError = ApiException(status, "$name returned HTTP $status")
                    continue
                }
                if (authenticated && status == 401 && sessionVersion.get() == versionAtStart) {
                    val currentToken = tokenStorage.getAccessToken()
                    val nextToken = if (currentToken != initialToken && !currentToken.isNullOrBlank()) {
                        currentToken
                    } else {
                        refreshSession()
                    }
                    if (!nextToken.isNullOrBlank() && sessionVersion.get() == versionAtStart) {
                        val retry = executeOn(targetBase, name, nextToken)
                        status = retry.first
                        raw = retry.second
                    }
                }
                if (status !in 200..299) throw parseError(status, raw)
                return@withContext raw
            } catch (e: IOException) {
                lastError = e
                if (idx == candidates.lastIndex) throw e
            }
        }
        throw lastError ?: ApiException(503, "Both FastAPI and Django backends are unreachable.")
    }

    suspend fun getJson(path: String, authenticated: Boolean = true): JsonElement {
        return try {
            val raw = requestRaw(path, "GET", authenticated = authenticated)
            lastResponseFromCache = false
            if (raw.isNotBlank() && !path.contains("captcha", ignoreCase = true) && !path.contains("health", ignoreCase = true)) {
                offlineCache?.put("${if (authenticated) "auth" else "pub"}:$path", raw)
            }
            if (raw.isBlank()) JsonNull else json.parseToJsonElement(raw)
        } catch (e: IOException) {
            val cached = offlineCache?.get("${if (authenticated) "auth" else "pub"}:$path")
            if (cached != null) {
                lastResponseFromCache = true
                json.parseToJsonElement(cached)
            } else {
                throw e
            }
        }
    }

    suspend fun getObject(path: String, authenticated: Boolean = true): JsonObject =
        getJson(path, authenticated).jsonObject

    suspend fun getArray(path: String, authenticated: Boolean = true): JsonArray {
        val el = getJson(path, authenticated)
        return when (el) {
            is JsonArray -> el
            is JsonObject -> el["results"]?.jsonArray ?: JsonArray(emptyList())
            else -> JsonArray(emptyList())
        }
    }

    /** Follows DRF/FastAPI `next` pagination links safely up to [maxPages]. */
    suspend fun getAllPages(path: String, maxPages: Int = 50, authenticated: Boolean = true): List<JsonObject> {
        val all = mutableListOf<JsonObject>()
        var nextPath: String? = path
        var page = 1
        while (nextPath != null && page <= maxPages) {
            val el = getJson(nextPath, authenticated)
            if (el is JsonArray) {
                all.addAll(el.mapNotNull { it as? JsonObject })
                return all
            }
            val obj = el as? JsonObject ?: return all
            val results = obj["results"]?.jsonArray.orEmpty()
            all.addAll(results.mapNotNull { it as? JsonObject })
            val nextUrl = obj["next"]?.let { if (it is JsonNull) null else it.jsonPrimitive.contentOrNull }
            if (nextUrl.isNullOrBlank()) return all
            val apiIdx = nextUrl.indexOf("/api/v1/")
            nextPath = if (apiIdx >= 0) nextUrl.substring(apiIdx) else nextUrl
            page++
        }
        return all
    }

    suspend fun postObject(path: String, body: JsonObject, authenticated: Boolean = true): JsonObject {
        val raw = requestRaw(path, "POST", jsonBody = body, authenticated = authenticated)
        return if (raw.isBlank()) JsonObject(emptyMap()) else json.parseToJsonElement(raw).jsonObject
    }

    suspend fun patchObject(path: String, body: JsonObject, authenticated: Boolean = true): JsonObject {
        val raw = requestRaw(path, "PATCH", jsonBody = body, authenticated = authenticated)
        return if (raw.isBlank()) JsonObject(emptyMap()) else json.parseToJsonElement(raw).jsonObject
    }

    suspend fun delete(path: String) {
        requestRaw(path, "DELETE", authenticated = true)
    }

    suspend fun postMultipart(path: String, body: MultipartBody, authenticated: Boolean = true): JsonObject {
        val raw = requestRaw(path, "POST", multipartBody = body, authenticated = authenticated)
        return if (raw.isBlank()) JsonObject(emptyMap()) else json.parseToJsonElement(raw).jsonObject
    }

    suspend fun patchMultipart(path: String, body: MultipartBody): JsonObject {
        val raw = requestRaw(path, "PATCH", multipartBody = body, authenticated = true)
        return if (raw.isBlank()) JsonObject(emptyMap()) else json.parseToJsonElement(raw).jsonObject
    }

    suspend fun <T> getDecoded(path: String, deserializer: DeserializationStrategy<T>, authenticated: Boolean = true): T {
        val raw = requestRaw(path, "GET", authenticated = authenticated)
        return json.decodeFromString(deserializer, raw)
    }

    fun parseError(statusCode: Int, raw: String): ApiException {
        if (raw.isBlank()) return ApiException(statusCode, "Request failed (HTTP $statusCode).")
        return try {
            val el = json.parseToJsonElement(raw)
            if (el is JsonObject) {
                val code = el["code"]?.jsonPrimitive?.contentOrNull
                val detail = el["detail"]?.let(::extractReadable)
                if (!detail.isNullOrBlank()) {
                    return ApiException(statusCode, detail, code, raw)
                }
                val firstEntry = el.entries.firstOrNull()
                if (firstEntry != null) {
                    val fieldMsg = extractReadable(firstEntry.value)
                    val label = firstEntry.key.replace('_', ' ').replaceFirstChar { it.uppercase() }
                    val msg = if (firstEntry.key == "non_field_errors") fieldMsg else "$label: $fieldMsg"
                    return ApiException(statusCode, msg, code, raw)
                }
            }
            ApiException(statusCode, raw.take(240), rawBody = raw)
        } catch (_: Exception) {
            ApiException(statusCode, raw.take(240).ifBlank { "Request failed (HTTP $statusCode)." }, rawBody = raw)
        }
    }

    private fun extractReadable(el: JsonElement): String = when (el) {
        is JsonPrimitive -> el.content
        is JsonArray -> el.firstOrNull()?.let(::extractReadable).orEmpty()
        is JsonObject -> el.entries.firstOrNull()?.let { extractReadable(it.value) }.orEmpty()
    }
}

// ------------------------------------------------------------------ Safe JsonObject extensions

fun JsonObject.str(key: String, default: String = ""): String {
    val el = this[key] ?: return default
    if (el is JsonNull) return default
    return (el as? JsonPrimitive)?.contentOrNull ?: default
}

fun JsonObject.int(key: String, default: Int = 0): Int {
    val el = this[key] ?: return default
    if (el is JsonNull) return default
    return (el as? JsonPrimitive)?.intOrNull ?: (el as? JsonPrimitive)?.contentOrNull?.toDoubleOrNull()?.toInt() ?: default
}

fun JsonObject.dbl(key: String, default: Double = 0.0): Double {
    val el = this[key] ?: return default
    if (el is JsonNull) return default
    return (el as? JsonPrimitive)?.doubleOrNull ?: (el as? JsonPrimitive)?.contentOrNull?.toDoubleOrNull() ?: default
}

fun JsonObject.bool(key: String, default: Boolean = false): Boolean {
    val el = this[key] ?: return default
    if (el is JsonNull) return default
    return (el as? JsonPrimitive)?.booleanOrNull ?: (el as? JsonPrimitive)?.contentOrNull?.toBooleanStrictOrNull() ?: default
}

fun JsonObject.obj(key: String): JsonObject? = this[key] as? JsonObject

fun JsonObject.arr(key: String): List<JsonObject> =
    (this[key] as? JsonArray)?.mapNotNull { it as? JsonObject }.orEmpty()

fun JsonObject.strList(key: String): List<String> =
    (this[key] as? JsonArray)?.mapNotNull { (it as? JsonPrimitive)?.contentOrNull }.orEmpty()
