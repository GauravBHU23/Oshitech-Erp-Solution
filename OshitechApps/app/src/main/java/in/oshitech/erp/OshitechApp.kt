package `in`.oshitech.erp

import android.app.Application
import coil.ImageLoader
import coil.ImageLoaderFactory
import coil.decode.SvgDecoder
import `in`.oshitech.erp.core.auth.AuthRepository
import `in`.oshitech.erp.core.auth.TokenStorage
import `in`.oshitech.erp.core.network.ApiClient

class OshitechApp : Application(), ImageLoaderFactory {
    lateinit var tokenStorage: TokenStorage
        private set
    lateinit var apiClient: ApiClient
        private set
    lateinit var authRepository: AuthRepository
        private set

    override fun onCreate() {
        super.onCreate()
        tokenStorage = TokenStorage(this)
        apiClient = ApiClient(tokenStorage)
        authRepository = AuthRepository(apiClient, tokenStorage)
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
