package com.civicresolve.app.ui.complaints

import android.app.AlertDialog
import android.content.Intent
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.ArrayAdapter
import android.widget.LinearLayout
import android.widget.Spinner
import android.widget.TextView
import androidx.fragment.app.Fragment
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.LinearLayoutManager
import com.civicresolve.app.R
import com.civicresolve.app.data.local.CachedPayloadEntity
import com.civicresolve.app.data.local.CivicDatabase
import com.civicresolve.app.data.local.OfflineSyncWorker
import com.civicresolve.app.data.model.ComplaintItem
import com.civicresolve.app.data.model.DepartmentDto
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.data.session.SessionManager
import com.civicresolve.app.databinding.FragmentComplaintsBinding
import com.civicresolve.app.util.UiHelpers
import com.google.gson.Gson
import com.google.gson.reflect.TypeToken
import kotlinx.coroutines.launch

class ComplaintsFragment : Fragment() {

    private var _binding: FragmentComplaintsBinding? = null
    private val binding get() = _binding!!
    private lateinit var adapter: ComplaintAdapter
    private val gson = Gson()

    private var selectedStatus: String? = null
    private var onlyMine: Boolean = false
    private var onlyOverdue: Boolean = false
    private var selectedPriority: String? = null
    private var selectedDepartmentId: Int? = null
    private var selectedOrdering: String = "-created_at"
    private var currentPage: Int = 1
    private var departments: List<DepartmentDto> = emptyList()
    private var skipNextResume: Boolean = false

    override fun onCreateView(inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?): View {
        _binding = FragmentComplaintsBinding.inflate(inflater, container, false)
        return binding.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        adapter = ComplaintAdapter { item ->
            startActivity(
                Intent(requireContext(), ComplaintDetailActivity::class.java)
                    .putExtra(ComplaintDetailActivity.EXTRA_COMPLAINT_ID, item.complaintId)
            )
        }
        binding.rvComplaints.layoutManager = LinearLayoutManager(requireContext())
        binding.rvComplaints.adapter = adapter

        if (SessionManager(requireContext()).getRole() == "CITIZEN") {
            binding.chipMine.visibility = View.GONE
        }

        binding.fabNewComplaint.setOnClickListener {
            startActivity(Intent(requireContext(), CreateComplaintActivity::class.java))
        }

        binding.btnSearch.setOnClickListener {
            currentPage = 1
            loadComplaints()
        }
        binding.swipeComplaints.setOnRefreshListener { loadComplaints() }

        binding.chipGroupStatus.setOnCheckedStateChangeListener { _, checkedIds ->
            val id = checkedIds.firstOrNull()
            onlyMine = id == R.id.chipMine
            onlyOverdue = id == R.id.chipOverdue
            selectedStatus = when (id) {
                R.id.chipPending -> "PENDING"
                R.id.chipInProgress -> "IN_PROGRESS"
                R.id.chipResolved -> "RESOLVED"
                else -> null
            }
            currentPage = 1
            loadComplaints()
        }

        binding.btnFilterOptions.setOnClickListener { openFilterDialog() }
        binding.btnOfflineDrafts.setOnClickListener { openDraftsDialog() }
        binding.btnResetFilters.setOnClickListener {
            binding.etSearch.setText("")
            selectedPriority = null
            selectedDepartmentId = null
            selectedOrdering = "-created_at"
            onlyMine = false
            onlyOverdue = false
            selectedStatus = null
            binding.chipAll.isChecked = true
            currentPage = 1
            updateFilterSummary()
            loadComplaints()
        }

        binding.btnPrevPage.setOnClickListener {
            if (currentPage > 1) {
                currentPage--
                loadComplaints()
            }
        }
        binding.btnNextPage.setOnClickListener {
            currentPage++
            loadComplaints()
        }

        loadDepartmentsCache()
        updateFilterSummary()
        skipNextResume = true
        loadComplaints()
    }

    override fun onResume() {
        super.onResume()
        if (skipNextResume) {
            skipNextResume = false
            return
        }
        loadComplaints()
    }

    fun refreshLive() {
        if (_binding != null && isAdded) loadComplaints()
    }

    private fun openDraftsDialog() {
        val ctx = requireContext()
        viewLifecycleOwner.lifecycleScope.launch {
            val dao = CivicDatabase.getInstance(ctx).draftDao()
            val drafts = dao.getAll()
            if (drafts.isEmpty()) {
                UiHelpers.toast(ctx, "No offline drafts or queued items")
                return@launch
            }
            val labels = drafts.map { "[${it.syncStatus}] ${it.title.ifBlank { "Untitled" }} — ${it.departmentName}" }.toTypedArray()
            AlertDialog.Builder(ctx)
                .setTitle("Offline Drafts & Sync Queue")
                .setItems(labels) { _, idx ->
                    val chosen = drafts[idx]
                    startActivity(
                        Intent(ctx, CreateComplaintActivity::class.java)
                            .putExtra(CreateComplaintActivity.EXTRA_DRAFT_LOCAL_ID, chosen.localId)
                    )
                }
                .setPositiveButton("Sync Queued Now") { _, _ ->
                    OfflineSyncWorker.enqueue(ctx)
                    UiHelpers.toast(ctx, "Offline sync scheduled")
                }
                .setNegativeButton("Close", null)
                .show()
        }
    }

    private fun loadDepartmentsCache() {
        viewLifecycleOwner.lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(requireContext()).getDepartments()
                if (res.isSuccessful && res.body() != null) {
                    departments = res.body()!!
                }
            } catch (_: Exception) {}
        }
    }

    private fun openFilterDialog() {
        val statuses = listOf(
            null to "All Statuses",
            "PENDING" to "Pending",
            "SUBMITTED" to "Submitted",
            "UNDER_REVIEW" to "Under Review",
            "ASSIGNED" to "Assigned",
            "ACCEPTED" to "Accepted",
            "IN_PROGRESS" to "In Progress",
            "ON_HOLD" to "On Hold",
            "RESOLUTION_SUBMITTED" to "Resolution Submitted",
            "RESOLVED" to "Resolved",
            "CLOSED" to "Closed",
            "REJECTED" to "Rejected",
            "REOPENED" to "Reopened",
            "ESCALATED" to "Escalated"
        )
        val priorities = listOf(null to "All Priorities", "LOW" to "Low", "MEDIUM" to "Medium", "HIGH" to "High", "EMERGENCY" to "Emergency")
        val sorts = listOf("-created_at" to "Newest First", "created_at" to "Oldest First", "-priority" to "Priority (High-Low)", "status" to "Status")
        val deptPairs = listOf(null to "All Departments") + departments.map { it.id to it.departmentName }

        val container = LinearLayout(requireContext()).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 24, 48, 8)
        }

        val tvSt = TextView(requireContext()).apply { text = "Status" }
        val spStatus = Spinner(requireContext()).apply {
            adapter = ArrayAdapter(requireContext(), android.R.layout.simple_spinner_dropdown_item, statuses.map { it.second })
            setSelection(statuses.indexOfFirst { it.first == selectedStatus }.coerceAtLeast(0))
        }

        val tvP = TextView(requireContext()).apply { text = "Priority"; setPadding(0, 16, 0, 0) }
        val spPriority = Spinner(requireContext()).apply {
            adapter = ArrayAdapter(requireContext(), android.R.layout.simple_spinner_dropdown_item, priorities.map { it.second })
            setSelection(priorities.indexOfFirst { it.first == selectedPriority }.coerceAtLeast(0))
        }

        val tvD = TextView(requireContext()).apply { text = "Department"; setPadding(0, 16, 0, 0) }
        val spDept = Spinner(requireContext()).apply {
            adapter = ArrayAdapter(requireContext(), android.R.layout.simple_spinner_dropdown_item, deptPairs.map { it.second })
            setSelection(deptPairs.indexOfFirst { it.first == selectedDepartmentId }.coerceAtLeast(0))
        }

        val tvS = TextView(requireContext()).apply { text = "Sort Order"; setPadding(0, 16, 0, 0) }
        val spSort = Spinner(requireContext()).apply {
            adapter = ArrayAdapter(requireContext(), android.R.layout.simple_spinner_dropdown_item, sorts.map { it.second })
            setSelection(sorts.indexOfFirst { it.first == selectedOrdering }.coerceAtLeast(0))
        }

        container.addView(tvSt); container.addView(spStatus)
        container.addView(tvP); container.addView(spPriority)
        container.addView(tvD); container.addView(spDept)
        container.addView(tvS); container.addView(spSort)

        AlertDialog.Builder(requireContext())
            .setTitle("Filter & Sort Complaints")
            .setView(container)
            .setPositiveButton("Apply") { _, _ ->
                selectedStatus = statuses[spStatus.selectedItemPosition].first
                selectedPriority = priorities[spPriority.selectedItemPosition].first
                selectedDepartmentId = deptPairs[spDept.selectedItemPosition].first
                selectedOrdering = sorts[spSort.selectedItemPosition].first
                onlyMine = false
                onlyOverdue = false
                currentPage = 1
                updateFilterSummary()
                loadComplaints()
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun updateFilterSummary() {
        val parts = mutableListOf<String>()
        selectedStatus?.let { parts.add(it.replace("_", " ")) }
        selectedPriority?.let { parts.add("Priority: $it") }
        selectedDepartmentId?.let { id ->
            departments.find { it.id == id }?.let { parts.add(it.departmentName) }
        }
        val sortLabel = when (selectedOrdering) {
            "created_at" -> "Oldest first"
            "-priority" -> "Priority"
            "status" -> "Status"
            else -> "Newest first"
        }
        parts.add(sortLabel)
        binding.tvFilterSummary.text = parts.joinToString(" • ")

        val hasExtra = selectedStatus != null || selectedPriority != null || selectedDepartmentId != null ||
            selectedOrdering != "-created_at" || !binding.etSearch.text.isNullOrBlank()
        binding.btnResetFilters.visibility = if (hasExtra) View.VISIBLE else View.GONE
    }

    private fun loadComplaints() {
        if (_binding == null) return
        binding.swipeComplaints.isRefreshing = true
        val query = binding.etSearch.text?.toString()?.trim()?.takeIf { it.isNotEmpty() }
        updateFilterSummary()
        val cacheKey = "complaints_${SessionManager(requireContext()).getUserId()}"
        viewLifecycleOwner.lifecycleScope.launch {
            val db = CivicDatabase.getInstance(requireContext())
            if (currentPage == 1 && selectedStatus == null && query == null && !onlyMine && !onlyOverdue) {
                db.cacheDao().get(cacheKey)?.let { cached ->
                    try {
                        val type = object : TypeToken<List<ComplaintItem>>() {}.type
                        val cachedItems: List<ComplaintItem> = gson.fromJson(cached.jsonBody, type)
                        if (_binding != null && adapter.itemCount == 0) {
                            adapter.submitList(cachedItems)
                        }
                    } catch (_: Exception) {}
                }
            }
            val pendingDrafts = db.draftDao().countPending()
            _binding?.btnOfflineDrafts?.text = if (pendingDrafts > 0) "Drafts ($pendingDrafts)" else "Drafts"

            try {
                val res = ApiClient.getApi(requireContext()).getComplaints(
                    query = query,
                    status = selectedStatus,
                    priority = selectedPriority,
                    department = selectedDepartmentId,
                    overdue = if (onlyOverdue) 1 else null,
                    ordering = selectedOrdering,
                    mine = if (onlyMine) 1 else null,
                    page = currentPage
                )
                if (res.isSuccessful && res.body() != null && _binding != null) {
                    val body = res.body()!!
                    adapter.submitList(body.results)
                    binding.emptyContainer.visibility = if (body.results.isEmpty()) View.VISIBLE else View.GONE
                    if (currentPage == 1 && selectedStatus == null && query == null) {
                        db.cacheDao().put(CachedPayloadEntity(cacheKey, gson.toJson(body.results)))
                    }

                    val showPagination = body.next != null || body.previous != null
                    binding.layoutPagination.visibility = if (showPagination) View.VISIBLE else View.GONE
                    binding.btnPrevPage.isEnabled = body.previous != null
                    binding.btnNextPage.isEnabled = body.next != null
                    binding.tvPageInfo.text = "Page $currentPage (${body.count} total)"
                } else {
                    restoreCachedList(db, cacheKey)
                }
            } catch (_: Exception) {
                restoreCachedList(db, cacheKey)
            } finally {
                _binding?.swipeComplaints?.isRefreshing = false
            }
        }
    }

    private suspend fun restoreCachedList(db: CivicDatabase, cacheKey: String) {
        val cached = db.cacheDao().get(cacheKey)
        if (cached != null && _binding != null) {
            try {
                val type = object : TypeToken<List<ComplaintItem>>() {}.type
                val items: List<ComplaintItem> = gson.fromJson(cached.jsonBody, type)
                adapter.submitList(items)
                binding.emptyContainer.visibility = if (items.isEmpty()) View.VISIBLE else View.GONE
                binding.tvFilterSummary.text = "Offline cached view"
                return
            } catch (_: Exception) {}
        }
        if (isAdded) UiHelpers.toast(requireContext(), "Offline — unable to reach server")
    }

    override fun onDestroyView() {
        super.onDestroyView()
        _binding = null
    }
}
