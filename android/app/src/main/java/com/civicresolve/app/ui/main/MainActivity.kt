package com.civicresolve.app.ui.main

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.fragment.app.Fragment
import androidx.lifecycle.lifecycleScope
import com.civicresolve.app.R
import com.civicresolve.app.data.local.OfflineSyncWorker
import com.civicresolve.app.data.model.DeviceTokenRequest
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.data.remote.WebSocketManager
import com.civicresolve.app.data.session.SessionManager
import com.civicresolve.app.databinding.ActivityMainBinding
import com.civicresolve.app.ui.complaints.ComplaintsFragment
import com.civicresolve.app.ui.complaints.CreateComplaintActivity
import com.civicresolve.app.ui.dashboard.DashboardFragment
import com.civicresolve.app.ui.notifications.NotificationsFragment
import com.civicresolve.app.ui.officers.FieldVisitsActivity
import com.civicresolve.app.ui.profile.ProfileFragment
import com.civicresolve.app.ui.staff.StaffManagementActivity
import com.civicresolve.app.util.NotificationHelper
import com.civicresolve.app.util.UiHelpers
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch

class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding

    private val notifPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { _ -> }

    override fun onCreate(savedInstanceState: Bundle?) {
        UiHelpers.applyUserPreferences(this)
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        val session = SessionManager(this)
        val role = session.getRole()
        binding.toolbar.subtitle = "${session.getRoleDisplay()} Portal"
        binding.toolbar.setOnMenuItemClickListener { menuItem ->
            when (menuItem.itemId) {
                R.id.action_toggle_theme -> {
                    val curNight = session.getDarkMode()
                    val next = if (curNight == 2) 1 else 2
                    session.setDarkMode(next)
                    UiHelpers.applyUserPreferences(this)
                    UiHelpers.toast(this, if (next == 2) "Dark Theme" else "Light Theme")
                    true
                }
                R.id.action_public_help -> {
                    startActivity(Intent(this, com.civicresolve.app.ui.publicportal.PublicPortalActivity::class.java))
                    true
                }
                else -> false
            }
        }

        // Configure distinct role-based BottomNavigation menus
        binding.bottomNav.menu.clear()
        val menuRes = when (role) {
            "OFFICER" -> R.menu.bottom_nav_officer
            "DEPARTMENT_HEAD" -> R.menu.bottom_nav_head
            "ADMIN" -> R.menu.bottom_nav_admin
            else -> R.menu.bottom_nav_citizen
        }
        binding.bottomNav.inflateMenu(menuRes)

        if (savedInstanceState == null) {
            switchFragment(DashboardFragment())
        }

        binding.bottomNav.setOnItemSelectedListener { item ->
            when (item.itemId) {
                R.id.nav_dashboard -> switchFragment(DashboardFragment())
                R.id.nav_complaints -> switchFragment(ComplaintsFragment())
                R.id.nav_notifications -> switchFragment(NotificationsFragment())
                R.id.nav_profile -> switchFragment(ProfileFragment())
                R.id.nav_new_complaint -> {
                    startActivity(Intent(this, CreateComplaintActivity::class.java))
                    false
                }
                R.id.nav_visits -> {
                    startActivity(Intent(this, FieldVisitsActivity::class.java))
                    false
                }
                R.id.nav_officers -> {
                    startActivity(
                        Intent(this, StaffManagementActivity::class.java)
                            .putExtra(StaffManagementActivity.EXTRA_INITIAL_TAB, StaffManagementActivity.TAB_OFFICERS)
                    )
                    false
                }
                R.id.nav_reports -> {
                    startActivity(
                        Intent(this, StaffManagementActivity::class.java)
                            .putExtra(StaffManagementActivity.EXTRA_INITIAL_TAB, StaffManagementActivity.TAB_ANALYTICS)
                    )
                    false
                }
                R.id.nav_users -> {
                    startActivity(
                        Intent(this, StaffManagementActivity::class.java)
                            .putExtra(StaffManagementActivity.EXTRA_INITIAL_TAB, StaffManagementActivity.TAB_USERS)
                    )
                    false
                }
                else -> false
            }
        }

        NotificationHelper.ensureChannel(this)
        requestNotificationPermissionIfNeeded()
        registerSavedDeviceTokenIfAny()
        OfflineSyncWorker.enqueue(this)

        lifecycleScope.launch {
            WebSocketManager.events.collectLatest { ev ->
                if (ev.message.isNotBlank()) {
                    UiHelpers.toast(this@MainActivity, ev.message)
                }
                val cur = supportFragmentManager.findFragmentById(R.id.fragmentContainer)
                if (cur is DashboardFragment) cur.refreshLive()
                else if (cur is NotificationsFragment) cur.refreshLive()
                else if (cur is ComplaintsFragment) cur.refreshLive()
            }
        }
    }

    override fun onStart() {
        super.onStart()
        WebSocketManager.connect(this)
    }

    private fun requestNotificationPermissionIfNeeded() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED
            ) {
                notifPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
        }
    }

    private fun registerSavedDeviceTokenIfAny() {
        val token = SessionManager(this).getFcmToken() ?: return
        lifecycleScope.launch {
            try {
                ApiClient.getApi(this@MainActivity).registerDeviceToken(
                    DeviceTokenRequest(token = token, deviceName = "${Build.MANUFACTURER} ${Build.MODEL}")
                )
            } catch (_: Exception) {}
        }
    }

    fun navigateToTab(menuItemId: Int) {
        if (binding.bottomNav.menu.findItem(menuItemId) != null) {
            binding.bottomNav.selectedItemId = menuItemId
        }
    }

    fun updateNotificationBadge(unreadCount: Int) {
        if (binding.bottomNav.menu.findItem(R.id.nav_notifications) == null) return
        if (unreadCount > 0) {
            val badge = binding.bottomNav.getOrCreateBadge(R.id.nav_notifications)
            badge.isVisible = true
            badge.number = unreadCount
        } else {
            binding.bottomNav.removeBadge(R.id.nav_notifications)
        }
    }

    private fun switchFragment(fragment: Fragment): Boolean {
        supportFragmentManager.beginTransaction()
            .replace(R.id.fragmentContainer, fragment)
            .commit()
        return true
    }
}
