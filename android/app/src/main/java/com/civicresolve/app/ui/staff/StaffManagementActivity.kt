package com.civicresolve.app.ui.staff

import android.app.AlertDialog
import android.os.Bundle
import android.text.InputType
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.ArrayAdapter
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.Spinner
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import com.civicresolve.app.R
import com.civicresolve.app.data.model.AdminCreateUserRequest
import com.civicresolve.app.data.model.AdminUserUpdateRequest
import com.civicresolve.app.data.model.AnnouncementDto
import com.civicresolve.app.data.model.ApiErrorParser
import com.civicresolve.app.data.model.CategoryDto
import com.civicresolve.app.data.model.CreateCategoryRequest
import com.civicresolve.app.data.model.CreateDepartmentRequest
import com.civicresolve.app.data.model.DepartmentDto
import com.civicresolve.app.data.model.SLAPolicyDto
import com.civicresolve.app.data.model.UserSummary
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.data.session.SessionManager
import com.civicresolve.app.databinding.ActivityStaffManagementBinding
import com.civicresolve.app.databinding.ItemStaffCardBinding
import com.civicresolve.app.util.FileUploadHelper
import com.civicresolve.app.util.UiHelpers
import kotlinx.coroutines.launch

class StaffManagementActivity : AppCompatActivity() {

    private lateinit var binding: ActivityStaffManagementBinding
    private lateinit var adapter: StaffCardAdapter
    private var isAdmin = false
    private var currentUserId = -1
    private var departments: List<DepartmentDto> = emptyList()
    private var usersPage = 1

    data class CardRow(
        val title: String,
        val badge: String,
        val subtitle: String,
        val meta: String,
        val user: UserSummary? = null,
        val department: DepartmentDto? = null,
        val category: CategoryDto? = null
    )

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityStaffManagementBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.toolbar.setNavigationOnClickListener { finish() }
        val session = SessionManager(this)
        isAdmin = session.getRole() == "ADMIN"
        currentUserId = session.getUserId()
        binding.toolbar.subtitle = if (isAdmin) "Super Admin Console" else session.getDepartmentName()

        if (isAdmin) {
            binding.chipUsers.visibility = View.VISIBLE
            binding.chipDepartments.visibility = View.VISIBLE
            binding.chipCategories.visibility = View.VISIBLE
            binding.chipAudit.visibility = View.VISIBLE
            binding.btnAddDepartment.setOnClickListener { openDepartmentDialog(null) }
            binding.btnAddCategory.setOnClickListener { openCategoryDialog(null) }
            binding.btnAddUser.setOnClickListener { openCreateUserDialog() }
            binding.btnAdminConfig.setOnClickListener { openAdminConfigDialog() }
        }

        binding.btnExportCsv.setOnClickListener { downloadReport(isPdf = false) }
        binding.btnExportPdf.setOnClickListener { downloadReport(isPdf = true) }
        binding.btnRunSlaSweep.setOnClickListener { runSlaCheck() }
        binding.btnSearchUsers.setOnClickListener { usersPage = 1; loadUsers() }
        binding.btnPrevUsers.setOnClickListener { if (usersPage > 1) { usersPage--; loadUsers() } }
        binding.btnNextUsers.setOnClickListener { usersPage++; loadUsers() }

        adapter = StaffCardAdapter { row ->
            if (!isAdmin) return@StaffCardAdapter
            when {
                row.user != null -> openEditUserDialog(row.user)
                row.department != null -> openDepartmentDialog(row.department)
                row.category != null -> openCategoryDialog(row.category)
            }
        }
        binding.rvStaffCards.layoutManager = LinearLayoutManager(this)
        binding.rvStaffCards.adapter = adapter

        binding.chipGroupTabs.setOnCheckedStateChangeListener { _, checkedIds ->
            val checked = checkedIds.firstOrNull()
            updateTabBars(checked)
            when (checked) {
                R.id.chipAnalytics -> loadAnalytics()
                R.id.chipUsers -> { usersPage = 1; loadUsers() }
                R.id.chipDepartments -> loadDepartmentsList()
                R.id.chipCategories -> loadCategoriesList()
                R.id.chipAudit -> loadAuditAndHealth()
                else -> loadOfficers()
            }
        }

        loadDepartmentsCache()
        when (intent.getStringExtra(EXTRA_INITIAL_TAB)) {
            TAB_ANALYTICS -> binding.chipAnalytics.isChecked = true
            TAB_USERS -> if (isAdmin) binding.chipUsers.isChecked = true else loadOfficers()
            else -> loadOfficers()
        }
        updateTabBars(binding.chipGroupTabs.checkedChipId)
    }

    private fun updateTabBars(checked: Int?) {
        binding.layoutAnalyticsActions.visibility = if (checked == R.id.chipAnalytics) View.VISIBLE else View.GONE
        binding.layoutUserSearch.visibility = if (checked == R.id.chipUsers) View.VISIBLE else View.GONE
        if (checked != R.id.chipUsers) binding.layoutUserPagination.visibility = View.GONE

        val showAdminBar = isAdmin && (checked == R.id.chipDepartments || checked == R.id.chipCategories || checked == R.id.chipAudit)
        binding.layoutAdminActions.visibility = if (showAdminBar) View.VISIBLE else View.GONE
        binding.btnAddDepartment.visibility = if (isAdmin && checked == R.id.chipDepartments) View.VISIBLE else View.GONE
        binding.btnAddCategory.visibility = if (isAdmin && checked == R.id.chipCategories) View.VISIBLE else View.GONE
        binding.btnAdminConfig.visibility = if (isAdmin && checked == R.id.chipAudit) View.VISIBLE else View.GONE
    }

    private fun loadDepartmentsCache() {
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@StaffManagementActivity)
                    .getDepartments(if (isAdmin) 1 else null)
                if (res.isSuccessful && res.body() != null) departments = res.body()!!
            } catch (_: Exception) {}
        }
    }

    private fun loadOfficers() {
        setLoading(true)
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@StaffManagementActivity).getOfficers()
                if (res.isSuccessful && res.body() != null) {
                    val rows = res.body()!!.map { o ->
                        val assigned = o.assignedTotal ?: 0
                        val resolved = o.resolvedTotal ?: 0
                        val rate = if (assigned > 0) (resolved * 100) / assigned else 0
                        CardRow(
                            title = o.fullName ?: o.username,
                            badge = "${o.activeTotal ?: 0} Active (${o.overdueTotal ?: 0} Overdue)",
                            subtitle = "${o.departmentName ?: "Unassigned"} • @${o.username}",
                            meta = "Resolved: $resolved / $assigned ($rate% completion)"
                        )
                    }
                    showRows(rows)
                }
            } catch (_: Exception) {
                UiHelpers.toast(this@StaffManagementActivity, "Failed to load officers")
            } finally {
                setLoading(false)
            }
        }
    }

    private fun loadUsers() {
        setLoading(true)
        val search = binding.etUserSearch.text?.toString()?.trim()?.takeIf { it.isNotEmpty() }
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@StaffManagementActivity)
                    .getUsers(search = search, page = usersPage)
                if (res.isSuccessful && res.body() != null) {
                    val body = res.body()!!
                    val rows = body.results.map { u ->
                        CardRow(
                            title = "${u.fullName ?: u.username} (@${u.username})",
                            badge = u.roleDisplay ?: u.role,
                            subtitle = "${u.email ?: "-"} • ${u.phone ?: "-"}",
                            meta = buildString {
                                append(if (u.isActive) "Active" else "Inactive")
                                if (!u.departmentName.isNullOrBlank()) append(" • ${u.departmentName}")
                                append(" • Tap to edit / delete")
                            },
                            user = u
                        )
                    }
                    showRows(rows)
                    val showPager = body.next != null || body.previous != null
                    binding.layoutUserPagination.visibility = if (showPager) View.VISIBLE else View.GONE
                    binding.btnPrevUsers.isEnabled = body.previous != null
                    binding.btnNextUsers.isEnabled = body.next != null
                    binding.tvUsersPage.text = "Page $usersPage (${body.count} users)"
                }
            } catch (_: Exception) {
                UiHelpers.toast(this@StaffManagementActivity, "Failed to load users")
            } finally {
                setLoading(false)
            }
        }
    }

    private fun loadDepartmentsList() {
        setLoading(true)
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@StaffManagementActivity).getDepartments(includeInactive = 1)
                if (res.isSuccessful && res.body() != null) {
                    departments = res.body()!!
                    val rows = departments.map { d ->
                        CardRow(
                            title = d.departmentName,
                            badge = if (d.isActive) "Active" else "Inactive",
                            subtitle = d.description?.takeIf { it.isNotBlank() } ?: "No description",
                            meta = "${d.categoryCount} categories • Tap to edit or delete",
                            department = d
                        )
                    }
                    showRows(rows)
                }
            } catch (_: Exception) {
                UiHelpers.toast(this@StaffManagementActivity, "Failed to load departments")
            } finally {
                setLoading(false)
            }
        }
    }

    private fun loadCategoriesList() {
        setLoading(true)
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@StaffManagementActivity).getCategories(includeInactive = 1)
                if (res.isSuccessful && res.body() != null) {
                    val rows = res.body()!!.map { c ->
                        CardRow(
                            title = c.name,
                            badge = if (c.isActive) "Active" else "Inactive",
                            subtitle = "Department: ${c.departmentName ?: "#${c.department}"}",
                            meta = c.description?.takeIf { it.isNotBlank() } ?: "Tap to edit or delete",
                            category = c
                        )
                    }
                    showRows(rows)
                }
            } catch (_: Exception) {
                UiHelpers.toast(this@StaffManagementActivity, "Failed to load categories")
            } finally {
                setLoading(false)
            }
        }
    }

    private fun loadAnalytics() {
        setLoading(true)
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@StaffManagementActivity).getReportsSummary()
                if (res.isSuccessful && res.body() != null) {
                    val r = res.body()!!
                    val rows = mutableListOf<CardRow>()
                    rows.add(
                        CardRow(
                            title = "Overall Grievance Summary",
                            badge = "${r.total} Total",
                            subtitle = "Pending: ${(r.byStatus["PENDING"] ?: 0) + (r.byStatus["SUBMITTED"] ?: 0)} • In Progress: ${r.byStatus["IN_PROGRESS"] ?: 0} • Escalated: ${r.byStatus["ESCALATED"] ?: 0} • Resolved: ${(r.byStatus["RESOLVED"] ?: 0) + (r.byStatus["CLOSED"] ?: 0)}",
                            meta = "Priority — Emergency: ${r.byPriority["EMERGENCY"] ?: 0} • High: ${r.byPriority["HIGH"] ?: 0} • Avg Rating: ${r.averageRating?.let { "$it ★" } ?: "N/A"}"
                        )
                    )
                    r.departmentBreakdown.forEach { d ->
                        val pct = if (d.total > 0) (d.resolved * 100) / d.total else 0
                        rows.add(
                            CardRow(
                                title = d.name,
                                badge = "${d.total} Cases",
                                subtitle = "Resolved / Closed: ${d.resolved}",
                                meta = "Resolution Rate: $pct%"
                            )
                        )
                    }
                    showRows(rows)
                }
            } catch (_: Exception) {
                UiHelpers.toast(this@StaffManagementActivity, "Failed to load analytics")
            } finally {
                setLoading(false)
            }
        }
    }

    private fun loadAuditAndHealth() {
        setLoading(true)
        lifecycleScope.launch {
            try {
                val api = ApiClient.getApi(this@StaffManagementActivity)
                val rows = mutableListOf<CardRow>()
                val hRes = api.getSystemHealth()
                if (hRes.isSuccessful && hRes.body() != null) {
                    val h = hRes.body()!!
                    rows.add(
                        CardRow(
                            title = "System Health: ${h.status}",
                            badge = if (h.channelsEnabled) "WS Live" else "HTTP",
                            subtitle = "Users: ${h.counts["users"] ?: 0} • Complaints: ${h.counts["complaints"] ?: 0} • Overdue: ${h.counts["overdue_complaints"] ?: 0}",
                            meta = "Active Devices: ${h.counts["active_devices"] ?: 0} • FCM Configured: ${h.fcmConfigured}"
                        )
                    )
                }
                val aRes = api.getAuditLogs()
                if (aRes.isSuccessful && aRes.body() != null) {
                    aRes.body()!!.results.forEach { log ->
                        rows.add(
                            CardRow(
                                title = log.action,
                                badge = UiHelpers.shortDate(log.createdAt),
                                subtitle = "${log.actorName ?: "System"} • ${log.targetType ?: ""} ${log.targetId ?: ""}".trim(),
                                meta = log.detail ?: ""
                            )
                        )
                    }
                }
                showRows(rows)
            } catch (_: Exception) {
                UiHelpers.toast(this@StaffManagementActivity, "Failed to load audit telemetry")
            } finally {
                setLoading(false)
            }
        }
    }

    private fun runSlaCheck() {
        lifecycleScope.launch {
            val res = ApiClient.getApi(this@StaffManagementActivity).checkSlaEscalations()
            if (res.isSuccessful && res.body() != null) {
                UiHelpers.toast(this@StaffManagementActivity, "SLA Check done: ${res.body()!!.escalatedCount} escalated")
                loadAnalytics()
            } else {
                UiHelpers.toast(this@StaffManagementActivity, "SLA escalation check failed")
            }
        }
    }

    private fun downloadReport(isPdf: Boolean) {
        lifecycleScope.launch {
            try {
                val api = ApiClient.getApi(this@StaffManagementActivity)
                val res = if (isPdf) api.exportReportsPdf() else api.exportReportsCsv()
                if (res.isSuccessful && res.body() != null) {
                    val name = if (isPdf) "civicconnect_analytics.pdf" else "complaints_report.csv"
                    val mime = if (isPdf) "application/pdf" else "text/csv"
                    val opened = FileUploadHelper.saveAndOpenFile(this@StaffManagementActivity, res.body()!!, name, mime)
                    if (!opened) UiHelpers.toast(this@StaffManagementActivity, "Saved, no viewer app available")
                } else {
                    UiHelpers.toast(this@StaffManagementActivity, "Export failed")
                }
            } catch (e: Exception) {
                UiHelpers.toast(this@StaffManagementActivity, "Error: ${e.localizedMessage}")
            }
        }
    }

    private fun openCreateUserDialog() {
        val roles = listOf("OFFICER", "DEPARTMENT_HEAD", "CITIZEN", "ADMIN")
        val container = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(48, 24, 48, 8) }
        val etUser = EditText(this).apply { hint = "Username *" }
        val etFirst = EditText(this).apply { hint = "First Name *" }
        val etLast = EditText(this).apply { hint = "Last Name *" }
        val etEmail = EditText(this).apply { hint = "Email *"; inputType = InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS }
        val etPhone = EditText(this).apply { hint = "Phone (10 digits) *"; inputType = InputType.TYPE_CLASS_PHONE }
        val etPass = EditText(this).apply { hint = "Password (min 8) *"; inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }
        val spRole = Spinner(this).apply { adapter = ArrayAdapter(this@StaffManagementActivity, android.R.layout.simple_spinner_dropdown_item, roles) }
        val deptLabels = listOf("-- None --") + departments.map { it.departmentName }
        val spDept = Spinner(this).apply { adapter = ArrayAdapter(this@StaffManagementActivity, android.R.layout.simple_spinner_dropdown_item, deptLabels) }
        container.apply { addView(etUser); addView(etFirst); addView(etLast); addView(etEmail); addView(etPhone); addView(etPass); addView(spRole); addView(spDept) }

        AlertDialog.Builder(this)
            .setTitle("Create Staff / User Account")
            .setView(container)
            .setPositiveButton("Create") { _, _ ->
                val chosenRole = roles[spRole.selectedItemPosition]
                val dPos = spDept.selectedItemPosition
                val deptId = if (dPos > 0) departments[dPos - 1].id else null
                lifecycleScope.launch {
                    val res = ApiClient.getApi(this@StaffManagementActivity).createUser(
                        AdminCreateUserRequest(
                            etUser.text.toString().trim(),
                            etFirst.text.toString().trim(),
                            etLast.text.toString().trim(),
                            etEmail.text.toString().trim(),
                            etPhone.text.toString().trim(),
                            chosenRole,
                            deptId,
                            true,
                            etPass.text.toString()
                        )
                    )
                    if (res.isSuccessful) {
                        UiHelpers.toast(this@StaffManagementActivity, "Account created")
                        loadUsers()
                    } else {
                        UiHelpers.toast(this@StaffManagementActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Failed"))
                    }
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun openAdminConfigDialog() {
        val options = arrayOf("Publish Public Announcement", "Configure Department SLA Policy")
        AlertDialog.Builder(this)
            .setTitle("Platform Configuration")
            .setItems(options) { _, idx ->
                if (idx == 0) openAnnouncementDialog() else openSlaDialog()
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun openAnnouncementDialog() {
        val container = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(48, 24, 48, 8) }
        val etTitle = EditText(this).apply { hint = "Announcement Title *" }
        val etBody = EditText(this).apply { hint = "Details *" }
        container.addView(etTitle); container.addView(etBody)
        AlertDialog.Builder(this)
            .setTitle("Publish Announcement")
            .setView(container)
            .setPositiveButton("Publish") { _, _ ->
                lifecycleScope.launch {
                    val res = ApiClient.getApi(this@StaffManagementActivity)
                        .createAnnouncement(AnnouncementDto(title = etTitle.text.toString().trim(), body = etBody.text.toString().trim()))
                    if (res.isSuccessful) UiHelpers.toast(this@StaffManagementActivity, "Announcement broadcast live")
                    else UiHelpers.toast(this@StaffManagementActivity, "Failed")
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun openSlaDialog() {
        if (departments.isEmpty()) return
        val priorities = listOf("LOW", "MEDIUM", "HIGH", "EMERGENCY")
        val container = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(48, 24, 48, 8) }
        val spDept = Spinner(this).apply { adapter = ArrayAdapter(this@StaffManagementActivity, android.R.layout.simple_spinner_dropdown_item, departments) }
        val spPrio = Spinner(this).apply { adapter = ArrayAdapter(this@StaffManagementActivity, android.R.layout.simple_spinner_dropdown_item, priorities) }
        val etHours = EditText(this).apply { hint = "Resolution SLA Hours (e.g. 24)"; inputType = InputType.TYPE_CLASS_NUMBER }
        val etEscHours = EditText(this).apply { hint = "Escalation Hours (e.g. 48)"; inputType = InputType.TYPE_CLASS_NUMBER }
        container.apply { addView(spDept); addView(spPrio); addView(etHours); addView(etEscHours) }
        AlertDialog.Builder(this)
            .setTitle("Configure SLA Policy")
            .setView(container)
            .setPositiveButton("Save") { _, _ ->
                val d = departments[spDept.selectedItemPosition]
                val p = priorities[spPrio.selectedItemPosition]
                val resH = etHours.text.toString().toIntOrNull() ?: 48
                val escH = etEscHours.text.toString().toIntOrNull() ?: 72
                lifecycleScope.launch {
                    val res = ApiClient.getApi(this@StaffManagementActivity)
                        .createSlaPolicy(SLAPolicyDto(department = d.id, priority = p, resolutionHours = resH, escalationHours = escH))
                    if (res.isSuccessful) UiHelpers.toast(this@StaffManagementActivity, "SLA policy saved")
                    else UiHelpers.toast(this@StaffManagementActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Policy exists or invalid"))
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun openEditUserDialog(user: UserSummary) {
        val roles = listOf("CITIZEN", "OFFICER", "DEPARTMENT_HEAD", "ADMIN")
        val container = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(48, 24, 48, 8) }
        val spRole = Spinner(this).apply {
            adapter = ArrayAdapter(this@StaffManagementActivity, android.R.layout.simple_spinner_dropdown_item, roles)
            setSelection(roles.indexOf(user.role).coerceAtLeast(0))
        }
        val deptLabels = listOf("-- None --") + departments.map { it.departmentName }
        val spDept = Spinner(this).apply {
            adapter = ArrayAdapter(this@StaffManagementActivity, android.R.layout.simple_spinner_dropdown_item, deptLabels)
            val idx = departments.indexOfFirst { it.id == user.department }
            setSelection(if (idx >= 0) idx + 1 else 0)
        }
        val cbActive = CheckBox(this).apply { text = "Account Active"; isChecked = user.isActive }
        container.apply { addView(spRole); addView(spDept); addView(cbActive) }

        val builder = AlertDialog.Builder(this)
            .setTitle("Edit Role: ${user.username}")
            .setView(container)
            .setPositiveButton("Save") { _, _ ->
                val chosenRole = roles[spRole.selectedItemPosition]
                val deptPos = spDept.selectedItemPosition
                val deptId = if (deptPos > 0) departments[deptPos - 1].id else null
                lifecycleScope.launch {
                    val res = ApiClient.getApi(this@StaffManagementActivity).updateUserRole(
                        user.id, AdminUserUpdateRequest(chosenRole, deptId, cbActive.isChecked)
                    )
                    if (res.isSuccessful) { UiHelpers.toast(this@StaffManagementActivity, "User role updated"); loadUsers() }
                    else UiHelpers.toast(this@StaffManagementActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Update failed"))
                }
            }
            .setNegativeButton("Cancel", null)

        if (user.id != currentUserId) {
            builder.setNeutralButton("Delete") { _, _ ->
                confirmDelete("Delete user @${user.username}?") {
                    val res = ApiClient.getApi(this@StaffManagementActivity).deleteUser(user.id)
                    if (res.isSuccessful) { UiHelpers.toast(this@StaffManagementActivity, "User deleted"); loadUsers() }
                    else UiHelpers.toast(this@StaffManagementActivity, "Delete failed")
                }
            }
        }
        builder.show()
    }

    private fun openDepartmentDialog(existing: DepartmentDto?) {
        val container = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(48, 24, 48, 8) }
        val etName = EditText(this).apply { hint = "Department Name *"; setText(existing?.departmentName ?: "") }
        val etDesc = EditText(this).apply { hint = "Description (optional)"; setText(existing?.description ?: "") }
        val cbActive = CheckBox(this).apply { text = "Department Active"; isChecked = existing?.isActive ?: true }
        container.apply { addView(etName); addView(etDesc); if (existing != null) addView(cbActive) }

        val builder = AlertDialog.Builder(this)
            .setTitle(if (existing == null) "Create Department" else "Edit Department")
            .setView(container)
            .setPositiveButton("Save") { _, _ ->
                val name = etName.text.toString().trim()
                if (name.isEmpty()) return@setPositiveButton
                val body = CreateDepartmentRequest(name, etDesc.text.toString().trim(), cbActive.isChecked)
                lifecycleScope.launch {
                    val api = ApiClient.getApi(this@StaffManagementActivity)
                    val res = if (existing == null) api.createDepartment(body) else api.updateDepartment(existing.id, body)
                    if (res.isSuccessful) { UiHelpers.toast(this@StaffManagementActivity, "Department saved"); loadDepartmentsList() }
                    else UiHelpers.toast(this@StaffManagementActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Failed"))
                }
            }
            .setNegativeButton("Cancel", null)

        if (existing != null) {
            builder.setNeutralButton("Delete") { _, _ ->
                confirmDelete("Delete department '${existing.departmentName}'?") {
                    val res = ApiClient.getApi(this@StaffManagementActivity).deleteDepartment(existing.id)
                    if (res.isSuccessful) { UiHelpers.toast(this@StaffManagementActivity, "Department deleted"); loadDepartmentsList() }
                    else UiHelpers.toast(this@StaffManagementActivity, "Cannot delete linked department")
                }
            }
        }
        builder.show()
    }

    private fun openCategoryDialog(existing: CategoryDto?) {
        if (departments.isEmpty()) { UiHelpers.toast(this, "Create a department first"); return }
        val container = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(48, 24, 48, 8) }
        val spDept = Spinner(this).apply {
            adapter = ArrayAdapter(this@StaffManagementActivity, android.R.layout.simple_spinner_dropdown_item, departments)
            if (existing != null) {
                val idx = departments.indexOfFirst { it.id == existing.department }
                if (idx >= 0) setSelection(idx)
            }
        }
        val etName = EditText(this).apply { hint = "Category Name *"; setText(existing?.name ?: "") }
        val etDesc = EditText(this).apply { hint = "Description (optional)"; setText(existing?.description ?: "") }
        val cbActive = CheckBox(this).apply { text = "Category Active"; isChecked = existing?.isActive ?: true }
        container.apply { addView(spDept); addView(etName); addView(etDesc); if (existing != null) addView(cbActive) }

        val builder = AlertDialog.Builder(this)
            .setTitle(if (existing == null) "Create Complaint Category" else "Edit Category")
            .setView(container)
            .setPositiveButton("Save") { _, _ ->
                val dept = departments[spDept.selectedItemPosition]
                val name = etName.text.toString().trim()
                if (name.isEmpty()) return@setPositiveButton
                val body = CreateCategoryRequest(dept.id, name, etDesc.text.toString().trim(), cbActive.isChecked)
                lifecycleScope.launch {
                    val api = ApiClient.getApi(this@StaffManagementActivity)
                    val res = if (existing == null) api.createCategory(body) else api.updateCategory(existing.id, body)
                    if (res.isSuccessful) { UiHelpers.toast(this@StaffManagementActivity, "Category saved"); loadCategoriesList() }
                    else UiHelpers.toast(this@StaffManagementActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Failed"))
                }
            }
            .setNegativeButton("Cancel", null)

        if (existing != null) {
            builder.setNeutralButton("Delete") { _, _ ->
                confirmDelete("Delete category '${existing.name}'?") {
                    val res = ApiClient.getApi(this@StaffManagementActivity).deleteCategory(existing.id)
                    if (res.isSuccessful) { UiHelpers.toast(this@StaffManagementActivity, "Category deleted"); loadCategoriesList() }
                    else UiHelpers.toast(this@StaffManagementActivity, "Delete failed")
                }
            }
        }
        builder.show()
    }

    private fun confirmDelete(message: String, onConfirm: suspend () -> Unit) {
        AlertDialog.Builder(this)
            .setTitle("Confirm Delete")
            .setMessage(message)
            .setPositiveButton("Delete") { _, _ ->
                lifecycleScope.launch {
                    try { onConfirm() } catch (_: Exception) { UiHelpers.toast(this@StaffManagementActivity, "Action failed") }
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun showRows(rows: List<CardRow>) {
        adapter.submitList(rows)
        binding.tvEmptyStaff.visibility = if (rows.isEmpty()) View.VISIBLE else View.GONE
    }

    private fun setLoading(loading: Boolean) {
        binding.progressStaff.visibility = if (loading) View.VISIBLE else View.GONE
    }

    private class StaffCardAdapter(private val onClick: (CardRow) -> Unit) : RecyclerView.Adapter<StaffCardAdapter.VH>() {
        private val items = mutableListOf<CardRow>()
        fun submitList(list: List<CardRow>) { items.clear(); items.addAll(list); notifyDataSetChanged() }
        override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): VH =
            VH(ItemStaffCardBinding.inflate(LayoutInflater.from(parent.context), parent, false))
        override fun onBindViewHolder(holder: VH, position: Int) = holder.bind(items[position])
        override fun getItemCount(): Int = items.size
        inner class VH(private val b: ItemStaffCardBinding) : RecyclerView.ViewHolder(b.root) {
            fun bind(row: CardRow) {
                b.tvCardTitle.text = row.title
                b.tvCardBadge.text = row.badge
                b.tvCardSubtitle.text = row.subtitle
                b.tvCardMeta.text = row.meta
                b.root.setOnClickListener { onClick(row) }
            }
        }
    }

    companion object {
        const val EXTRA_INITIAL_TAB = "extra_initial_tab"
        const val TAB_OFFICERS = "officers"
        const val TAB_ANALYTICS = "analytics"
        const val TAB_USERS = "users"
    }
}
