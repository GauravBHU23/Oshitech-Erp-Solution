package `in`.oshitech.erp.core.auth

import `in`.oshitech.erp.core.network.ApiClient
import `in`.oshitech.erp.core.network.ApiException
import `in`.oshitech.erp.core.network.LoginOutcome
import `in`.oshitech.erp.core.network.str
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.json.JsonObject

data class AuthUser(
    val id: String,
    val email: String,
    val firstName: String,
    val lastName: String,
    val role: String,
    val schoolId: String?,
    val phone: String,
    val profilePhoto: String?
) {
    val fullName: String
        get() = listOf(firstName, lastName).filter { it.isNotBlank() }.joinToString(" ").ifBlank { email }

    companion object {
        fun fromJson(obj: JsonObject): AuthUser = AuthUser(
            id = obj.str("id"),
            email = obj.str("email"),
            firstName = obj.str("first_name"),
            lastName = obj.str("last_name"),
            role = obj.str("role"),
            schoolId = obj.str("school").takeIf { it.isNotBlank() },
            phone = obj.str("phone"),
            profilePhoto = obj.str("profile_photo").takeIf { it.isNotBlank() }
        )
    }
}

sealed class SessionState {
    data object Loading : SessionState()
    data object SignedOut : SessionState()
    data class SignedIn(val user: AuthUser) : SessionState()
}

class AuthRepository(
    private val api: ApiClient,
    private val tokenStorage: TokenStorage
) {
    private val _state = MutableStateFlow<SessionState>(SessionState.Loading)
    val state: StateFlow<SessionState> = _state.asStateFlow()

    suspend fun bootstrap() {
        api.initBaseUrl()
        val token = tokenStorage.getAccessToken()
        if (token.isNullOrBlank()) {
            _state.value = SessionState.SignedOut
            return
        }
        try {
            val me = api.getObject("/api/v1/auth/me/")
            _state.value = SessionState.SignedIn(AuthUser.fromJson(me))
        } catch (e: ApiException) {
            if (e.statusCode in listOf(401, 403)) {
                tokenStorage.clearTokens()
            }
            _state.value = SessionState.SignedOut
        } catch (_: Exception) {
            _state.value = SessionState.SignedOut
        }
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
        val outcome = api.login(email, password, portalRole, captchaId, captcha, turnstileToken, authenticatorCode)
        if (outcome is LoginOutcome.Authenticated) {
            _state.value = SessionState.SignedIn(AuthUser.fromJson(outcome.user))
        }
        return outcome
    }

    suspend fun verifyAdminOtp(challengeId: String, code: String, portalRole: String) {
        val outcome = api.verifyAdminEmailOtp(challengeId, code, portalRole)
        _state.value = SessionState.SignedIn(AuthUser.fromJson(outcome.user))
    }

    suspend fun refreshUser() {
        runCatching {
            val me = api.getObject("/api/v1/auth/me/")
            _state.value = SessionState.SignedIn(AuthUser.fromJson(me))
        }
    }

    suspend fun logout() {
        api.logout()
        _state.value = SessionState.SignedOut
    }
}
