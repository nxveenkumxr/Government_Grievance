package com.civicresolve.app.ui.auth

import android.content.Intent
import android.os.Bundle
import android.view.View
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import com.civicresolve.app.data.model.ApiErrorParser
import com.civicresolve.app.data.model.RegisterRequest
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.data.session.SessionManager
import com.civicresolve.app.databinding.ActivityRegisterBinding
import com.civicresolve.app.ui.main.MainActivity
import com.civicresolve.app.util.UiHelpers
import kotlinx.coroutines.launch

class RegisterActivity : AppCompatActivity() {

    private lateinit var binding: ActivityRegisterBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityRegisterBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.btnRegister.setOnClickListener { submitRegistration() }
        binding.tvBackLogin.setOnClickListener { finish() }
    }

    private fun submitRegistration() {
        val first = binding.etFirstName.text?.toString()?.trim().orEmpty()
        val last = binding.etLastName.text?.toString()?.trim().orEmpty()
        val username = binding.etUsername.text?.toString()?.trim().orEmpty()
        val email = binding.etEmail.text?.toString()?.trim().orEmpty()
        val phone = binding.etPhone.text?.toString()?.trim().orEmpty()
        val pass = binding.etPassword.text?.toString().orEmpty()
        val confirm = binding.etConfirmPassword.text?.toString().orEmpty()

        if (first.isEmpty() || last.isEmpty() || username.isEmpty() || email.isEmpty() || phone.isEmpty() || pass.isEmpty()) {
            showError("All fields are required.")
            return
        }
        if (pass != confirm) {
            showError("Passwords do not match.")
            return
        }

        binding.progressRegister.visibility = View.VISIBLE
        binding.btnRegister.isEnabled = false
        binding.tvError.visibility = View.GONE

        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@RegisterActivity).register(
                    RegisterRequest(first, last, username, email, phone, pass, confirm)
                )
                if (res.isSuccessful && res.body() != null) {
                    val auth = res.body()!!
                    SessionManager(this@RegisterActivity).saveAuth(auth.access, auth.refresh, auth.user)
                    UiHelpers.toast(this@RegisterActivity, "Welcome to CivicResolve!")
                    val intent = Intent(this@RegisterActivity, MainActivity::class.java).apply {
                        flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
                    }
                    startActivity(intent)
                } else {
                    showError(ApiErrorParser.parse(res.errorBody()?.string(), "Registration failed."))
                }
            } catch (e: Exception) {
                showError("Network error: ${e.localizedMessage}")
            } finally {
                binding.progressRegister.visibility = View.GONE
                binding.btnRegister.isEnabled = true
            }
        }
    }

    private fun showError(msg: String) {
        binding.tvError.text = msg
        binding.tvError.visibility = View.VISIBLE
    }
}
