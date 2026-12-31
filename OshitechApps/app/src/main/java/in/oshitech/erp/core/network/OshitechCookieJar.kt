package `in`.oshitech.erp.core.network

import okhttp3.Cookie
import okhttp3.CookieJar
import okhttp3.HttpUrl
import java.util.concurrent.ConcurrentHashMap

/**
 * Thread-safe CookieJar supporting BOTH Django (/) and FastAPI (/fast-api)
 * on the same host without colliding CSRF or candidate session cookies.
 */
class OshitechCookieJar : CookieJar {
    private val store = ConcurrentHashMap<String, ConcurrentHashMap<String, Cookie>>()

    private fun bucketKey(url: HttpUrl): String {
        val prefix = if (url.encodedPath.startsWith("/fast-api")) "/fast-api" else "/"
        return "${url.scheme}://${url.host}:${url.port}$prefix"
    }

    override fun saveFromResponse(url: HttpUrl, cookies: List<Cookie>) {
        val bucket = store.getOrPut(bucketKey(url)) { ConcurrentHashMap() }
        val now = System.currentTimeMillis()
        for (cookie in cookies) {
            if (cookie.expiresAt < now || cookie.value.isEmpty()) {
                bucket.remove(cookie.name)
            } else {
                bucket[cookie.name] = cookie
            }
        }
    }

    override fun loadForRequest(url: HttpUrl): List<Cookie> {
        val bucket = store[bucketKey(url)] ?: return emptyList()
        val now = System.currentTimeMillis()
        return bucket.values.filter { it.expiresAt >= now }
    }

    fun getCsrfToken(url: HttpUrl): String? {
        return loadForRequest(url).firstOrNull { it.name == "csrftoken" }?.value
    }

    fun clear() {
        store.clear()
    }
}
