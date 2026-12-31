package `in`.oshitech.erp.core.util

import java.io.File
import java.security.MessageDigest

/**
 * Lightweight persistent offline JSON cache stored inside app-private filesDir.
 * Serves cached notices, STRE exam info, timetable, ID cards, and report cards when offline.
 */
class OfflineCache(private val cacheDir: File) {
    init {
        if (!cacheDir.exists()) cacheDir.mkdirs()
    }

    private fun fileFor(key: String): File {
        val hash = MessageDigest.getInstance("SHA-256")
            .digest(key.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
            .take(32)
        return File(cacheDir, "$hash.json")
    }

    fun put(key: String, json: String) {
        runCatching {
            fileFor(key).writeText(json, Charsets.UTF_8)
        }
    }

    fun get(key: String, maxAgeMs: Long = 7L * 24 * 60 * 60 * 1000): String? {
        return runCatching {
            val file = fileFor(key)
            if (!file.exists()) return null
            if (maxAgeMs > 0 && System.currentTimeMillis() - file.lastModified() > maxAgeMs) return null
            file.readText(Charsets.UTF_8).takeIf { it.isNotBlank() }
        }.getOrNull()
    }

    fun clear() {
        runCatching {
            cacheDir.listFiles()?.forEach { it.delete() }
        }
    }

    companion object {
        /** Formats remaining seconds as HH:MM:SS or MM:SS for the online exam timer. */
        fun formatTimer(totalSeconds: Int): String {
            val safe = totalSeconds.coerceAtLeast(0)
            val h = safe / 3600
            val m = (safe % 3600) / 60
            val s = safe % 60
            return if (h > 0) "%02d:%02d:%02d".format(h, m, s) else "%02d:%02d".format(m, s)
        }
    }
}
