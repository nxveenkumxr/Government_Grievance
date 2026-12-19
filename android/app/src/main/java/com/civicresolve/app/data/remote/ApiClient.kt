package com.civicresolve.app.data.remote

import android.content.Context
import com.civicresolve.app.BuildConfig
import com.civicresolve.app.data.model.RefreshRequest
import com.civicresolve.app.data.session.SessionManager
import okhttp3.Authenticator
import okhttp3.Cache
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.io.File
import java.util.concurrent.TimeUnit

object ApiClient {

    @Volatile
    private var apiInstance: CivicResolveApi? = null

    fun getApi(context: Context): CivicResolveApi {
        val session = SessionManager(context)
        return apiInstance ?: synchronized(this) {
            apiInstance ?: buildRetrofit(context.applicationContext, session).create(CivicResolveApi::class.java).also {
                apiInstance = it
            }
        }
    }

    fun reset() {
        synchronized(this) {
            apiInstance = null
        }
    }

    private fun buildRetrofit(appContext: Context, session: SessionManager): Retrofit {
        val logging = HttpLoggingInterceptor().apply {
            level = if (BuildConfig.DEBUG) HttpLoggingInterceptor.Level.BASIC
            else HttpLoggingInterceptor.Level.NONE
        }

        val authInterceptor = Interceptor { chain ->
            val original = chain.request()
            val token = session.getAccessToken()
            val builder = original.newBuilder()
            if (!token.isNullOrBlank() && original.header("Authorization") == null) {
                builder.header("Authorization", "Bearer $token")
            }
            chain.proceed(builder.build())
        }

        val tokenAuthenticator = TokenRefreshAuthenticator(session)
        val httpCache = Cache(File(appContext.cacheDir, "http_cache"), 10L * 1024 * 1024)

        val client = OkHttpClient.Builder()
            .cache(httpCache)
            .addInterceptor(authInterceptor)
            .addInterceptor(logging)
            .authenticator(tokenAuthenticator)
            .retryOnConnectionFailure(true)
            .connectTimeout(45, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .writeTimeout(60, TimeUnit.SECONDS)
            .build()

        return Retrofit.Builder()
            .baseUrl(session.getBaseUrl(BuildConfig.BASE_URL))
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
    }

    private class TokenRefreshAuthenticator(private val session: SessionManager) : Authenticator {
        override fun authenticate(route: Route?, response: Response): Request? {
            if (responseCount(response) >= 2) return null
            val refreshToken = session.getRefreshToken() ?: return null

            val refreshClient = OkHttpClient.Builder()
                .connectTimeout(45, TimeUnit.SECONDS)
                .readTimeout(45, TimeUnit.SECONDS)
                .build()
            val refreshApi = Retrofit.Builder()
                .baseUrl(session.getBaseUrl(BuildConfig.BASE_URL))
                .client(refreshClient)
                .addConverterFactory(GsonConverterFactory.create())
                .build()
                .create(CivicResolveApi::class.java)

            return try {
                val res = refreshApi.refreshTokenSync(RefreshRequest(refreshToken)).execute()
                if (res.isSuccessful && res.body() != null) {
                    val newAccess = res.body()!!.access
                    session.updateAccessToken(newAccess)
                    response.request.newBuilder()
                        .header("Authorization", "Bearer $newAccess")
                        .build()
                } else {
                    session.clear()
                    null
                }
            } catch (_: Exception) {
                null
            }
        }

        private fun responseCount(response: Response): Int {
            var count = 1
            var prior = response.priorResponse
            while (prior != null) {
                count++
                prior = prior.priorResponse
            }
            return count
        }
    }
}
