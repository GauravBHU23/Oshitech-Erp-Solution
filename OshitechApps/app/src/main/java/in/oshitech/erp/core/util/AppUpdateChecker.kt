package `in`.oshitech.erp.core.util

import android.content.Context
import android.content.Intent
import android.net.Uri
import `in`.oshitech.erp.BuildConfig
import `in`.oshitech.erp.core.network.ApiClient
import `in`.oshitech.erp.core.network.bool
import `in`.oshitech.erp.core.network.int
import `in`.oshitech.erp.core.network.str
import kotlinx.serialization.json.JsonObject

data class AppUpdateInfo(
    val latestVersionCode: Int,
    val latestVersionName: String,
    val minVersionCode: Int,
    val forceUpdate: Boolean,
    val downloadUrl: String,
    val releaseNotes: String
)

/**
 * Checks Django (primary) / FastAPI (failover) `/api/app-version/` endpoint for
 * direct APK updates before Play Store launch AND seamlessly transitions to Play Store URL later.
 * Uses zero restricted permissions (no REQUEST_INSTALL_PACKAGES).
 */
object AppUpdateChecker {
    fun evaluateUpdate(json: JsonObject, currentVersionCode: Int): AppUpdateInfo? {
        val latestCode = json.int("latest_version_code", currentVersionCode)
        val minCode = json.int("min_version_code", 1)
        if (latestCode <= currentVersionCode && currentVersionCode >= minCode) return null

        val apkUrl = json.str("apk_url").takeIf { it.startsWith("https://", ignoreCase = true) }
        val playUrl = json.str("play_store_url").takeIf { it.startsWith("https://", ignoreCase = true) }
        val targetUrl = apkUrl ?: playUrl ?: return null

        val forced = json.bool("force_update") || currentVersionCode < minCode
        return AppUpdateInfo(
            latestVersionCode = latestCode,
            latestVersionName = json.str("latest_version_name", "$latestCode"),
            minVersionCode = minCode,
            forceUpdate = forced,
            downloadUrl = targetUrl,
            releaseNotes = json.str("release_notes")
        )
    }

    suspend fun check(api: ApiClient): AppUpdateInfo? {
        return runCatching {
            val res = api.getObject("/api/app-version/", authenticated = false)
            evaluateUpdate(res, BuildConfig.VERSION_CODE)
        }.getOrNull()
    }

    fun openDownload(context: Context, info: AppUpdateInfo) {
        if (!info.downloadUrl.startsWith("https://", ignoreCase = true)) return
        runCatching {
            context.startActivity(
                Intent(Intent.ACTION_VIEW, Uri.parse(info.downloadUrl)).apply {
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }
            )
        }
    }
}
