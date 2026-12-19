package com.civicresolve.app.ui.auth

import android.app.AlertDialog
import android.content.Intent
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import com.civicresolve.app.BuildConfig
import com.civicresolve.app.data.model.ApiErrorParser
import com.civicresolve.app.data.model.ForgotPasswordRequest
import com.civicresolve.app.data.model.LoginRequest
import com.civicresolve.app.data.model.ResetPasswordRequest
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.data.session.SessionManager
import com.civicresolve.app.databinding.ActivityLoginBinding
import com.civicresolve.app.ui.main.MainActivity
import com.civicresolve.app.ui.publicportal.PublicPortalActivity
import com.civicresolve.app.util.UiHelpers
import kotlinx.coroutines.launch

class LoginActivity : AppCompatActivity() {

    private lateinit var binding: ActivityLoginBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        UiHelpers.applyUserPreferences(this)
        super.onCreate(savedInstanceState)
        binding = ActivityLoginBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.btnLogin.setOnClickListener { attemptLogin() }
        binding.tvGoRegister.setOnClickListener {
            startActivity(Intent(this, RegisterActivity::class.java))
        }
        binding.tvForgotPassword.setOnClickListener { openForgotPasswordDialog() }
        binding.btnPublicPortal.setOnClickListener {
            startActivity(Intent(this, PublicPortalActivity::class.java))
        }
        binding.btnQuickLang.setOnClickListener {
            val s = SessionManager(this)
            val next = if (s.getLanguageCode() == "ta") "en" else "ta"
            s.setLanguageCode(next)
            UiHelpers.applyUserPreferences(this)
        }
        binding.btnQuickTheme.setOnClickListener {
            val s = SessionManager(this)
            val next = if (s.getDarkMode() == 2) 1 else 2
            s.setDarkMode(next)
            UiHelpers.applyUserPreferences(this)
        }
        binding.tvServerUrl.setOnClickListener { openServerSettings() }
    }

    private fun openForgotPasswordDialog() {
        val input = EditText(this).apply { hint = "Username or Registered Email" }
        AlertDialog.Builder(this)
            .setTitle("Reset Password via OTP")
            .setMessage("Enter your username or email to receive a 6-digit recovery OTP.")
            .setView(input)
            .setPositiveButton("Send OTP") { _, _ ->
                val ident = input.text.toString().trim()
                if (ident.isEmpty()) return@setPositiveButton
                lifecycleScope.launch {
                    try {
                        val res = ApiClient.getApi(this@LoginActivity)
                            .forgotPassword(ForgotPasswordRequest(ident))
                        if (res.isSuccessful) {
                            UiHelpers.toast(this@LoginActivity, "OTP dispatched if account exists")
                            openResetConfirmDialog(ident)
                        } else {
                            UiHelpers.toast(this@LoginActivity, "Failed to request OTP")
                        }
                    } catch (e: Exception) {
                        UiHelpers.toast(this@LoginActivity, "Network error: ${e.localizedMessage}")
                    }
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun openResetConfirmDialog(identifier: String) {
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 24, 48, 8)
        }
        val etOtp = EditText(this).apply { hint = "6-digit OTP" }
        val pwType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
        val etNewPw = EditText(this).apply { hint = "New Password (min 8 chars)"; inputType = pwType }
        val etConfirm = EditText(this).apply { hint = "Confirm New Password"; inputType = pwType }
        container.addView(etOtp)
        container.addView(etNewPw)
        container.addView(etConfirm)

        AlertDialog.Builder(this)
            .setTitle("Verify OTP & Reset")
            .setView(container)
            .setPositiveButton("Reset Password") { _, _ ->
                lifecycleScope.launch {
                    try {
                        val res = ApiClient.getApi(this@LoginActivity).resetPassword(
                            ResetPasswordRequest(
                                identifier,
                                etOtp.text.toString().trim(),
                                etNewPw.text.toString(),
                                etConfirm.text.toString()
                            )
                        )
                        if (res.isSuccessful) {
                            UiHelpers.toast(this@LoginActivity, "Password reset! Please sign in.")
                        } else {
                            UiHelpers.toast(this@LoginActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Reset failed"))
                        }
                    } catch (e: Exception) {
                        UiHelpers.toast(this@LoginActivity, "Error: ${e.localizedMessage}")
                    }
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun openServerSettings() {
        val session = SessionManager(this)
        val input = EditText(this).apply {
            setText(session.getBaseUrl(BuildConfig.BASE_URL))
            hint = BuildConfig.BASE_URL
        }
        AlertDialog.Builder(this)
            .setTitle("Backend API URL")
            .setMessage("Cloud default: ${BuildConfig.BASE_URL}")
            .setView(input)
            .setPositiveButton("Save") { _, _ ->
                val url = input.text.toString().trim()
                if (url.startsWith("http")) {
                    session.setBaseUrl(url)
                    ApiClient.reset()
                    UiHelpers.toast(this, "Server URL updated")
                } else {
                    UiHelpers.toast(this, "URL must start with http:// or https://")
                }
            }
            .setNeutralButton("Use Cloud Default") { _, _ ->
                session.clearBaseUrlOverride()
                ApiClient.reset()
                UiHelpers.toast(this, "Reset to ${BuildConfig.BASE_URL}")
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun attemptLogin() {
        val username = binding.etUsername.text?.toString()?.trim().orEmpty()
        val password = binding.etPassword.text?.toString().orEmpty()
        if (username.isEmpty() || password.isEmpty()) {
            showError("Please enter both username/email and password.")
            return
        }

        setLoading(true)
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@LoginActivity).login(LoginRequest(username, password))
                if (res.isSuccessful && res.body() != null) {
                    val auth = res.body()!!
                    SessionManager(this@LoginActivity).saveAuth(auth.access, auth.refresh, auth.user)
                    startActivity(Intent(this@LoginActivity, MainActivity::class.java))
                    finish()
                } else {
                    showError(ApiErrorParser.parse(res.errorBody()?.string(), "Invalid credentials."))
                }
            } catch (e: Exception) {
                showError("Cannot reach server: ${e.localizedMessage ?: "Network error"}")
            } finally {
                setLoading(false)
            }
        }
    }

    private fun setLoading(loading: Boolean) {
        binding.progressLogin.visibility = if (loading) View.VISIBLE else View.GONE
        binding.btnLogin.isEnabled = !loading
        if (loading) binding.tvError.visibility = View.GONE
    }

    private fun showError(msg: String) {
        binding.tvError.text = msg
        binding.tvError.visibility = View.VISIBLE
    }
}
