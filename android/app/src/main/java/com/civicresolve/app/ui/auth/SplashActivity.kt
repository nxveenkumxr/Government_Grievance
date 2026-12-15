package com.civicresolve.app.ui.auth

import android.content.Intent
import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.data.session.SessionManager
import com.civicresolve.app.databinding.ActivitySplashBinding
import com.civicresolve.app.ui.main.MainActivity
import com.civicresolve.app.util.UiHelpers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

class SplashActivity : AppCompatActivity() {

    private lateinit var binding: ActivitySplashBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        UiHelpers.applyUserPreferences(this)
        super.onCreate(savedInstanceState)
        binding = ActivitySplashBinding.inflate(layoutInflater)
        setContentView(binding.root)

        val session = SessionManager(this)
        lifecycleScope.launch {
            delay(100)
            if (session.isLoggedIn()) {
                try {
                    val res = ApiClient.getApi(this@SplashActivity).getProfile()
                    if (res.isSuccessful && res.body() != null) {
                        session.updateUser(res.body()!!)
                    }
                } catch (_: Exception) {
                    // Preserve cached encrypted session when offline
                }
                startActivity(Intent(this@SplashActivity, MainActivity::class.java))
            } else {
                startActivity(Intent(this@SplashActivity, LoginActivity::class.java))
            }
            finish()
        }
    }
}
