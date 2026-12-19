package com.civicresolve.app.data.session

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import com.civicresolve.app.data.model.UserSummary

class SessionManager(context: Context) {

    private val appContext = context.applicationContext

    private val prefs: SharedPreferences = createSecurePrefs(appContext)
    private val settingsPrefs: SharedPreferences =
        appContext.getSharedPreferences(SETTINGS_PREFS_NAME, Context.MODE_PRIVATE)

    private fun createSecurePrefs(ctx: Context): SharedPreferences {
        return try {
            val masterKey = MasterKey.Builder(ctx)
                .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
                .build()
            EncryptedSharedPreferences.create(
                ctx,
                PREFS_NAME,
                masterKey,
                EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
                EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
            )
        } catch (_: Exception) {
            // Fallback only if Keystore hardware initialization is unavailable
            ctx.getSharedPreferences("${PREFS_NAME}_fallback", Context.MODE_PRIVATE)
        }
    }

    fun saveAuth(access: String, refresh: String, user: UserSummary) {
        prefs.edit()
            .putString(KEY_ACCESS, access)
            .putString(KEY_REFRESH, refresh)
            .putInt(KEY_USER_ID, user.id)
            .putString(KEY_USERNAME, user.username)
            .putString(KEY_FULL_NAME, user.fullName ?: user.username)
            .putString(KEY_EMAIL, user.email ?: "")
            .putString(KEY_PHONE, user.phone ?: "")
            .putString(KEY_ROLE, user.role)
            .putString(KEY_ROLE_DISPLAY, user.roleDisplay ?: user.role)
            .putInt(KEY_DEPT_ID, user.department ?: -1)
            .putString(KEY_DEPT_NAME, user.departmentName ?: "")
            .apply()
    }

    fun updateUser(user: UserSummary) {
        prefs.edit()
            .putString(KEY_FULL_NAME, user.fullName ?: user.username)
            .putString(KEY_EMAIL, user.email ?: "")
            .putString(KEY_PHONE, user.phone ?: "")
            .putString(KEY_ROLE, user.role)
            .putString(KEY_ROLE_DISPLAY, user.roleDisplay ?: user.role)
            .putInt(KEY_DEPT_ID, user.department ?: -1)
            .putString(KEY_DEPT_NAME, user.departmentName ?: "")
            .apply()
    }

    fun updateAccessToken(access: String) {
        prefs.edit().putString(KEY_ACCESS, access).apply()
    }

    fun getBaseUrl(defaultUrl: String): String {
        val saved = settingsPrefs.getString(KEY_BASE_URL, null)?.takeIf { it.isNotBlank() }
        if (saved != null && defaultUrl.startsWith("https://") && isLocalDevUrl(saved)) {
            clearBaseUrlOverride()
            return defaultUrl
        }
        return saved ?: defaultUrl
    }

    fun setBaseUrl(url: String) {
        val normalized = if (url.endsWith("/")) url else "$url/"
        settingsPrefs.edit().putString(KEY_BASE_URL, normalized).apply()
    }

    fun clearBaseUrlOverride() {
        settingsPrefs.edit().remove(KEY_BASE_URL).apply()
    }

    private fun isLocalDevUrl(url: String): Boolean {
        val lower = url.lowercase()
        return lower.contains("://192.168.") ||
            lower.contains("://10.0.2.2") ||
            lower.contains("://127.0.0.1") ||
            lower.contains("://localhost")
    }

    fun getLanguageCode(): String = settingsPrefs.getString(KEY_LANGUAGE, "en") ?: "en"
    fun setLanguageCode(code: String) {
        settingsPrefs.edit().putString(KEY_LANGUAGE, code).apply()
    }

    fun getDarkMode(): Int = settingsPrefs.getInt(KEY_DARK_MODE, 0) // 0=system, 1=light, 2=dark
    fun setDarkMode(mode: Int) {
        settingsPrefs.edit().putInt(KEY_DARK_MODE, mode).apply()
    }

    fun saveFcmToken(token: String) {
        settingsPrefs.edit().putString(KEY_FCM_TOKEN, token).apply()
    }
    fun getFcmToken(): String? = settingsPrefs.getString(KEY_FCM_TOKEN, null)

    fun getAccessToken(): String? = prefs.getString(KEY_ACCESS, null)
    fun getRefreshToken(): String? = prefs.getString(KEY_REFRESH, null)
    fun isLoggedIn(): Boolean = !getAccessToken().isNullOrBlank()
    fun getUserId(): Int = prefs.getInt(KEY_USER_ID, -1)
    fun getUsername(): String = prefs.getString(KEY_USERNAME, "") ?: ""
    fun getFullName(): String = prefs.getString(KEY_FULL_NAME, "") ?: ""
    fun getEmail(): String = prefs.getString(KEY_EMAIL, "") ?: ""
    fun getPhone(): String = prefs.getString(KEY_PHONE, "") ?: ""
    fun getRole(): String = prefs.getString(KEY_ROLE, "CITIZEN") ?: "CITIZEN"
    fun getRoleDisplay(): String = prefs.getString(KEY_ROLE_DISPLAY, "Citizen") ?: "Citizen"
    fun getDepartmentId(): Int = prefs.getInt(KEY_DEPT_ID, -1)
    fun getDepartmentName(): String = prefs.getString(KEY_DEPT_NAME, "") ?: ""

    fun clear() {
        // Clear sensitive auth tokens while keeping server URL, theme, and language settings intact
        prefs.edit().clear().apply()
    }

    companion object {
        private const val PREFS_NAME = "civicresolve_secure_session"
        private const val SETTINGS_PREFS_NAME = "civicresolve_app_settings"
        private const val KEY_ACCESS = "access"
        private const val KEY_REFRESH = "refresh"
        private const val KEY_USER_ID = "user_id"
        private const val KEY_USERNAME = "username"
        private const val KEY_FULL_NAME = "full_name"
        private const val KEY_EMAIL = "email"
        private const val KEY_PHONE = "phone"
        private const val KEY_ROLE = "role"
        private const val KEY_ROLE_DISPLAY = "role_display"
        private const val KEY_DEPT_ID = "dept_id"
        private const val KEY_DEPT_NAME = "dept_name"
        private const val KEY_BASE_URL = "base_url"
        private const val KEY_LANGUAGE = "language"
        private const val KEY_DARK_MODE = "dark_mode"
        private const val KEY_FCM_TOKEN = "fcm_token"
    }
}
