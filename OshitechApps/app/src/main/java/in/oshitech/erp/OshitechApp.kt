package `in`.oshitech.erp

import android.app.Application
import coil.ImageLoader
import coil.ImageLoaderFactory
import coil.decode.SvgDecoder
import `in`.oshitech.erp.core.auth.AuthRepository
import `in`.oshitech.erp.core.auth.TokenStorage
import `in`.oshitech.erp.core.network.ApiClient
import `in`.oshitech.erp.core.notifications.OshitechFirebaseMessagingService
import `in`.oshitech.erp.core.util.OfflineCache
import java.io.File

class OshitechApp : Application(), ImageLoaderFactory {
    lateinit var tokenStorage: TokenStorage
        private set
    lateinit var offlineCache: OfflineCache
        private set
    lateinit var apiClient: ApiClient
        private set
    lateinit var authRepository: AuthRepository
        private set

    override fun onCreate() {
        super.onCreate()
        tokenStorage = TokenStorage(this)
        offlineCache = OfflineCache(File(filesDir, "offline_cache"))
        apiClient = ApiClient(tokenStorage).apply {
            offlineCache = this@OshitechApp.offlineCache
        }
        authRepository = AuthRepository(apiClient, tokenStorage)
        OshitechFirebaseMessagingService.init(this, tokenStorage)
    }

    override fun newImageLoader(): ImageLoader {
        return ImageLoader.Builder(this)
            .okHttpClient(apiClient.imageOkHttp)
            .components {
                add(SvgDecoder.Factory())
            }
            .crossfade(true)
            .build()
    }
}
