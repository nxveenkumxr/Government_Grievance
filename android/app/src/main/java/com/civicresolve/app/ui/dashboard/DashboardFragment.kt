package com.civicresolve.app.ui.dashboard

import android.animation.ValueAnimator
import android.content.Intent
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.view.animation.DecelerateInterpolator
import android.widget.TextView
import androidx.fragment.app.Fragment
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.LinearLayoutManager
import com.civicresolve.app.R
import com.civicresolve.app.data.local.CachedPayloadEntity
import com.civicresolve.app.data.local.CivicDatabase
import com.civicresolve.app.data.local.OfflineSyncWorker
import com.civicresolve.app.data.model.DashboardResponse
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.data.session.SessionManager
import com.civicresolve.app.databinding.FragmentDashboardBinding
import com.civicresolve.app.ui.complaints.ComplaintAdapter
import com.civicresolve.app.ui.complaints.ComplaintDetailActivity
import com.civicresolve.app.ui.complaints.CreateComplaintActivity
import com.civicresolve.app.ui.main.MainActivity
import com.civicresolve.app.ui.officers.FieldVisitsActivity
import com.civicresolve.app.ui.staff.StaffManagementActivity
import com.civicresolve.app.util.UiHelpers
import com.google.gson.Gson
import kotlinx.coroutines.launch

class DashboardFragment : Fragment() {

    private var _binding: FragmentDashboardBinding? = null
    private val binding get() = _binding!!
    private lateinit var adapter: ComplaintAdapter
    private val gson = Gson()
    private var skipNextResume = false

    override fun onCreateView(inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?): View {
        _binding = FragmentDashboardBinding.inflate(inflater, container, false)
        return binding.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        val session = SessionManager(requireContext())
        val role = session.getRole()

        binding.tvWelcomeTitle.text = "Hello, ${session.getFullName().ifBlank { session.getUsername() }}"
        binding.tvWelcomeSubtitle.text = when (role) {
            "ADMIN" -> "Super Administrator • Global Overview"
            "DEPARTMENT_HEAD" -> "Department Head • ${session.getDepartmentName()}"
            "OFFICER" -> "Field Officer • ${session.getDepartmentName()}"
            else -> "Citizen Service Portal • Track & Lodge Issues"
        }

        if (role == "CITIZEN") {
            binding.btnPrimaryAction.text = "Lodge Grievance"
            binding.btnPrimaryAction.setOnClickListener {
                startActivity(Intent(requireContext(), CreateComplaintActivity::class.java))
            }
        } else {
            binding.btnPrimaryAction.text = "View All Cases"
            binding.btnPrimaryAction.setOnClickListener {
                (activity as? MainActivity)?.navigateToTab(R.id.nav_complaints)
            }
        }

        if (role in listOf("ADMIN", "DEPARTMENT_HEAD")) {
            binding.btnStaffAction.visibility = View.VISIBLE
            binding.btnStaffAction.setOnClickListener {
                startActivity(Intent(requireContext(), StaffManagementActivity::class.java))
            }
        } else if (role == "OFFICER") {
            binding.btnStaffAction.visibility = View.VISIBLE
            binding.btnStaffAction.text = "Field Visits"
            binding.btnStaffAction.setOnClickListener {
                startActivity(Intent(requireContext(), FieldVisitsActivity::class.java))
            }
        }

        binding.tvOfflineSyncBanner.setOnClickListener {
            OfflineSyncWorker.enqueue(requireContext())
            UiHelpers.toast(requireContext(), "Syncing queued offline items...")
        }

        adapter = ComplaintAdapter { item ->
            startActivity(
                Intent(requireContext(), ComplaintDetailActivity::class.java)
                    .putExtra(ComplaintDetailActivity.EXTRA_COMPLAINT_ID, item.complaintId)
            )
        }
        binding.rvRecent.layoutManager = LinearLayoutManager(requireContext())
        binding.rvRecent.adapter = adapter

        binding.swipeRefresh.setOnRefreshListener { loadDashboard() }
        skipNextResume = true
        loadDashboard()
    }

    override fun onResume() {
        super.onResume()
        if (skipNextResume) {
            skipNextResume = false
            return
        }
        loadDashboard()
    }

    fun refreshLive() {
        if (_binding != null && isAdded) loadDashboard()
    }

    private fun loadDashboard() {
        binding.swipeRefresh.isRefreshing = true
        val cacheKey = "dashboard_${SessionManager(requireContext()).getUserId()}"
        viewLifecycleOwner.lifecycleScope.launch {
            val db = CivicDatabase.getInstance(requireContext())
            // Instant cache-first UI render while network refreshes in background
            db.cacheDao().get(cacheKey)?.let { cached ->
                try {
                    val quick = gson.fromJson(cached.jsonBody, DashboardResponse::class.java)
                    if (_binding != null) bindDashboard(quick, offlineCached = false)
                } catch (_: Exception) {}
            }

            val pendingOffline = db.draftDao().countPending()
            if (_binding != null) {
                if (pendingOffline > 0) {
                    binding.tvOfflineSyncBanner.visibility = View.VISIBLE
                    binding.tvOfflineSyncBanner.text =
                        "$pendingOffline offline draft/queued item(s) waiting — Tap to sync when online"
                } else {
                    binding.tvOfflineSyncBanner.visibility = View.GONE
                }
            }

            try {
                val res = ApiClient.getApi(requireContext()).getDashboard()
                if (res.isSuccessful && res.body() != null && _binding != null) {
                    val data = res.body()!!
                    db.cacheDao().put(CachedPayloadEntity(cacheKey, gson.toJson(data)))
                    bindDashboard(data, offlineCached = false)
                } else {
                    restoreCachedDashboard(db, cacheKey)
                }
            } catch (_: Exception) {
                restoreCachedDashboard(db, cacheKey)
            } finally {
                _binding?.swipeRefresh?.isRefreshing = false
            }
        }
    }

    private suspend fun restoreCachedDashboard(db: CivicDatabase, cacheKey: String) {
        val cached = db.cacheDao().get(cacheKey)
        if (cached != null && _binding != null) {
            try {
                val data = gson.fromJson(cached.jsonBody, DashboardResponse::class.java)
                bindDashboard(data, offlineCached = true)
                return
            } catch (_: Exception) {}
        }
        if (isAdded) UiHelpers.toast(requireContext(), "Offline — unable to reach server")
    }

    private fun bindDashboard(data: DashboardResponse, offlineCached: Boolean) {
        val s = data.stats
        val pendingCount = s.pending + s.underReview + s.assigned
        val resolvedCount = s.resolved + s.closed
        animateCounter(binding.tvStatTotal, s.total)
        animateCounter(binding.tvStatPending, pendingCount)
        animateCounter(binding.tvStatProgress, s.inProgress)
        animateCounter(binding.tvStatResolved, resolvedCount)

        val ratePct = if (s.total > 0) ((resolvedCount * 100) / s.total).coerceIn(0, 100) else 0
        binding.tvResolutionRate.text = "$ratePct%"
        binding.progressResolutionRate.setProgressCompat(ratePct, true)

        (activity as? MainActivity)?.updateNotificationBadge(s.unreadNotifications)

        val extraParts = mutableListOf<String>()
        if (offlineCached) extraParts.add("Cached Offline View")
        when (data.role) {
            "ADMIN" -> extraParts.add("Users: ${data.totalUsers ?: 0} • Depts: ${data.totalDepartments ?: 0}")
            "DEPARTMENT_HEAD" -> extraParts.add("Active Officers: ${data.officerCount ?: 0}")
        }
        extraParts.add("Overdue: ${s.overdue} • Escalated: ${s.escalated} • Rejected: ${s.rejected}")

        binding.tvRoleSummary.visibility = View.VISIBLE
        binding.tvRoleSummary.text = extraParts.joinToString(" | ")

        adapter.submitList(data.recentComplaints)
        binding.cardEmptyRecent.visibility =
            if (data.recentComplaints.isEmpty()) View.VISIBLE else View.GONE
    }

    private fun animateCounter(tv: TextView, target: Int) {
        if (target <= 0) {
            tv.text = "0"
            return
        }
        ValueAnimator.ofInt(0, target).apply {
            duration = 480L
            interpolator = DecelerateInterpolator()
            addUpdateListener { anim ->
                if (_binding != null) tv.text = (anim.animatedValue as Int).toString()
            }
            start()
        }
    }

    override fun onDestroyView() {
        super.onDestroyView()
        _binding = null
    }
}
