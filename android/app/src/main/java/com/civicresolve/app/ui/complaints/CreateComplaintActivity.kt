package com.civicresolve.app.ui.complaints

import android.Manifest
import android.annotation.SuppressLint
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.location.Geocoder
import android.location.LocationManager
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.EditText
import android.widget.LinearLayout
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import com.civicresolve.app.data.local.CivicDatabase
import com.civicresolve.app.data.local.ComplaintDraftEntity
import com.civicresolve.app.data.local.OfflineSyncWorker
import com.civicresolve.app.data.model.ApiErrorParser
import com.civicresolve.app.data.model.CategoryDto
import com.civicresolve.app.data.model.CreateCategoryRequest
import com.civicresolve.app.data.model.DepartmentDto
import com.civicresolve.app.data.model.SubcategoryDto
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.data.session.SessionManager
import com.civicresolve.app.databinding.ActivityCreateComplaintBinding
import com.civicresolve.app.util.FileUploadHelper
import com.civicresolve.app.util.UiHelpers
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import com.google.android.material.textfield.TextInputEditText
import com.google.android.material.textfield.TextInputLayout
import kotlinx.coroutines.launch
import java.util.Locale
import java.util.UUID

class CreateComplaintActivity : AppCompatActivity() {

    private lateinit var binding: ActivityCreateComplaintBinding
    private var departments: List<DepartmentDto> = emptyList()
    private var categories: List<CategoryDto> = emptyList()
    private var subcategories: List<SubcategoryDto> = emptyList()

    private var selectedFileUri: Uri? = null
    private val extraMediaUris = mutableListOf<Uri>()
    private var capturedLat: Double? = null
    private var capturedLng: Double? = null

    private var editComplaintId: String? = null
    private var draftLocalId: Long = 0L
    private var pendingEditCategoryId: Int? = null
    private var pendingEditSubcatId: Int? = null

    private val priorityValues = listOf("LOW", "MEDIUM", "HIGH", "EMERGENCY")
    private val priorityLabels = listOf("Low", "Medium", "High", "Emergency")

    private val filePicker = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) {
            selectedFileUri = uri
            binding.tvSelectedFile.text = "Primary: ${FileUploadHelper.queryFileName(this, uri)}"
        }
    }

    private val extraMediaPicker = registerForActivityResult(ActivityResultContracts.GetMultipleContents()) { uris ->
        if (!uris.isNullOrEmpty()) {
            extraMediaUris.clear()
            extraMediaUris.addAll(uris.take(5))
            binding.tvExtraMedia.text = "${extraMediaUris.size} additional photo/video file(s) attached"
        }
    }

    private val locationPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) captureCurrentGps() else UiHelpers.toast(this, "Location permission denied")
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityCreateComplaintBinding.inflate(layoutInflater)
        setContentView(binding.root)

        editComplaintId = intent.getStringExtra(EXTRA_EDIT_COMPLAINT_ID)
        draftLocalId = intent.getLongExtra(EXTRA_DRAFT_LOCAL_ID, 0L)
        binding.toolbar.setNavigationOnClickListener { finish() }

        binding.spPriority.adapter = ArrayAdapter(
            this, android.R.layout.simple_spinner_dropdown_item, priorityLabels
        )
        binding.spPriority.setSelection(1)

        if (editComplaintId != null) {
            binding.toolbar.title = "Edit Complaint #$editComplaintId"
            binding.btnSubmit.text = "Save Changes"
            binding.btnSaveDraft.visibility = View.GONE
        } else {
            val savedPhone = SessionManager(this).getPhone()
            if (savedPhone.isNotBlank()) binding.etContactPhone.setText(savedPhone)
        }

        binding.btnCaptureGps.setOnClickListener { requestOrCaptureGps() }
        binding.btnManualCoords.setOnClickListener { openManualCoordinatesDialog() }
        binding.btnAddCustomCategory.setOnClickListener { openAddCustomCategoryDialog() }
        binding.btnPickAttachment.setOnClickListener { filePicker.launch("*/*") }
        binding.btnPickExtraMedia.setOnClickListener { extraMediaPicker.launch("*/*") }
        binding.btnSaveDraft.setOnClickListener { saveAsLocalDraft("DRAFT") }
        binding.btnSubmit.setOnClickListener { submitComplaint() }

        loadDepartments()
    }

    private fun requestOrCaptureGps() {
        val granted = ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_FINE_LOCATION) ==
            PackageManager.PERMISSION_GRANTED
        if (granted) captureCurrentGps() else locationPermissionLauncher.launch(Manifest.permission.ACCESS_FINE_LOCATION)
    }

    @SuppressLint("MissingPermission")
    private fun captureCurrentGps() {
        try {
            val lm = getSystemService(Context.LOCATION_SERVICE) as LocationManager
            val loc = lm.getLastKnownLocation(LocationManager.GPS_PROVIDER)
                ?: lm.getLastKnownLocation(LocationManager.NETWORK_PROVIDER)
            if (loc != null) {
                capturedLat = loc.latitude
                capturedLng = loc.longitude
                binding.tvGpsStatus.text = "GPS Captured: ${String.format(Locale.US, "%.5f, %.5f", loc.latitude, loc.longitude)}"
                try {
                    @Suppress("DEPRECATION")
                    val addrs = Geocoder(this, Locale.getDefault()).getFromLocation(loc.latitude, loc.longitude, 1)
                    addrs?.firstOrNull()?.let { a ->
                        if (binding.etLocation.text.isNullOrBlank()) {
                            binding.etLocation.setText(a.getAddressLine(0) ?: "")
                        }
                        if (binding.etDistrict.text.isNullOrBlank() && !a.subAdminArea.isNullOrBlank()) {
                            binding.etDistrict.setText(a.subAdminArea)
                        }
                        if (binding.etVillage.text.isNullOrBlank() && !a.locality.isNullOrBlank()) {
                            binding.etVillage.setText(a.locality)
                        }
                    }
                } catch (_: Exception) {}
            } else {
                UiHelpers.toast(this, "Turn on GPS or enter coordinates manually")
            }
        } catch (e: Exception) {
            UiHelpers.toast(this, "GPS error: ${e.localizedMessage}")
        }
    }

    private fun openManualCoordinatesDialog() {
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 24, 48, 8)
        }
        val etLat = EditText(this).apply {
            hint = "Latitude (e.g. 13.0827)"
            capturedLat?.let { setText(it.toString()) }
        }
        val etLng = EditText(this).apply {
            hint = "Longitude (e.g. 80.2707)"
            capturedLng?.let { setText(it.toString()) }
        }
        container.addView(etLat)
        container.addView(etLng)

        AlertDialog.Builder(this)
            .setTitle("Pin GPS Coordinates")
            .setMessage("Enter coordinates manually or preview on map after saving.")
            .setView(container)
            .setPositiveButton("Set Location") { _, _ ->
                val lat = etLat.text.toString().toDoubleOrNull()
                val lng = etLng.text.toString().toDoubleOrNull()
                if (lat != null && lng != null) {
                    capturedLat = lat
                    capturedLng = lng
                    binding.tvGpsStatus.text = "GPS Set: $lat, $lng"
                } else {
                    UiHelpers.toast(this, "Invalid numeric coordinates")
                }
            }
            .setNeutralButton("Open Map App") { _, _ ->
                val uri = Uri.parse("geo:${capturedLat ?: 13.0827},${capturedLng ?: 80.2707}")
                startActivity(Intent(Intent.ACTION_VIEW, uri))
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun openAddCustomCategoryDialog() {
        val dept = departments.getOrNull(binding.spDepartment.selectedItemPosition)
        if (dept == null) {
            UiHelpers.toast(this, "Select a department first")
            return
        }
        val wrapper = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 24, 48, 8)
        }
        val til = TextInputLayout(this, null, com.google.android.material.R.attr.textInputOutlinedStyle).apply {
            hint = "Category Name (e.g., Broken Street Mirror)"
        }
        val input = TextInputEditText(this)
        til.addView(input)
        wrapper.addView(til)

        MaterialAlertDialogBuilder(this)
            .setTitle("Add Category in ${dept.departmentName}")
            .setMessage("Create a new issue category so everyone in this department can select it.")
            .setView(wrapper)
            .setPositiveButton("Add Category") { _, _ ->
                val catName = input.text?.toString()?.trim().orEmpty()
                if (catName.isEmpty()) return@setPositiveButton
                lifecycleScope.launch {
                    try {
                        val res = ApiClient.getApi(this@CreateComplaintActivity)
                            .createCustomCategory(CreateCategoryRequest(dept.id, catName))
                        if (res.isSuccessful && res.body() != null) {
                            val created = res.body()!!
                            pendingEditCategoryId = created.id
                            UiHelpers.toast(this@CreateComplaintActivity, "Category '${created.name}' added")
                            loadCategories(dept.id)
                        } else {
                            UiHelpers.toast(
                                this@CreateComplaintActivity,
                                ApiErrorParser.parse(res.errorBody()?.string(), "Could not add category")
                            )
                        }
                    } catch (e: Exception) {
                        UiHelpers.toast(this@CreateComplaintActivity, "Error: ${e.localizedMessage}")
                    }
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun loadDepartments() {
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@CreateComplaintActivity).getDepartments()
                if (res.isSuccessful && res.body() != null) {
                    departments = res.body()!!
                    binding.spDepartment.adapter = ArrayAdapter(
                        this@CreateComplaintActivity,
                        android.R.layout.simple_spinner_dropdown_item,
                        departments
                    )
                    binding.spDepartment.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
                        override fun onItemSelected(parent: AdapterView<*>?, view: View?, pos: Int, id: Long) {
                            departments.getOrNull(pos)?.let { loadCategories(it.id) }
                        }
                        override fun onNothingSelected(parent: AdapterView<*>?) {}
                    }
                    when {
                        editComplaintId != null -> loadExistingComplaint(editComplaintId!!)
                        draftLocalId > 0L -> loadDraftFromRoom(draftLocalId)
                    }
                }
            } catch (_: Exception) {
                if (draftLocalId > 0L) loadDraftFromRoom(draftLocalId)
                UiHelpers.toast(this@CreateComplaintActivity, "Offline or server unavailable")
            }
        }
    }

    private fun loadDraftFromRoom(localId: Long) {
        lifecycleScope.launch {
            val draft = CivicDatabase.getInstance(this@CreateComplaintActivity).draftDao().getAll()
                .find { it.localId == localId } ?: return@launch
            binding.etTitle.setText(draft.title)
            binding.etLocation.setText(draft.location)
            binding.etDistrict.setText(draft.district)
            binding.etTaluk.setText(draft.taluk)
            binding.etVillage.setText(draft.villageTown)
            binding.etContactPhone.setText(draft.contactPhone)
            binding.etDescription.setText(draft.description)
            capturedLat = draft.latitude
            capturedLng = draft.longitude
            if (capturedLat != null && capturedLng != null) {
                binding.tvGpsStatus.text = "GPS Restored: $capturedLat, $capturedLng"
            }
            val pIdx = priorityValues.indexOf(draft.priority)
            if (pIdx >= 0) binding.spPriority.setSelection(pIdx)
            val dIdx = departments.indexOfFirst { it.id == draft.departmentId }
            if (dIdx >= 0) binding.spDepartment.setSelection(dIdx)
            pendingEditCategoryId = draft.categoryId
            pendingEditSubcatId = draft.subcategoryId
        }
    }

    private fun loadExistingComplaint(id: String) {
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@CreateComplaintActivity).getComplaintDetail(id)
                if (res.isSuccessful && res.body() != null) {
                    val c = res.body()!!
                    binding.etTitle.setText(c.title)
                    binding.etLocation.setText(c.location)
                    binding.etDistrict.setText(c.district ?: "")
                    binding.etTaluk.setText(c.taluk ?: "")
                    binding.etVillage.setText(c.villageTown ?: "")
                    binding.etContactPhone.setText(c.contactPhone ?: "")
                    binding.etDescription.setText(c.description)
                    capturedLat = c.latitude
                    capturedLng = c.longitude
                    if (capturedLat != null && capturedLng != null) {
                        binding.tvGpsStatus.text = "GPS: $capturedLat, $capturedLng"
                    }
                    val pIdx = priorityValues.indexOf(c.priority)
                    if (pIdx >= 0) binding.spPriority.setSelection(pIdx)
                    pendingEditCategoryId = c.category
                    pendingEditSubcatId = c.subcategory
                    val dIdx = departments.indexOfFirst { it.id == c.department }
                    if (dIdx >= 0) binding.spDepartment.setSelection(dIdx)
                }
            } catch (_: Exception) {}
        }
    }

    private fun loadCategories(departmentId: Int) {
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@CreateComplaintActivity).getCategories(departmentId)
                if (res.isSuccessful && res.body() != null) {
                    categories = res.body()!!
                    val labels = listOf("-- Optional Category --") + categories.map { it.name }
                    binding.spCategory.adapter = ArrayAdapter(
                        this@CreateComplaintActivity,
                        android.R.layout.simple_spinner_dropdown_item,
                        labels
                    )
                    binding.spCategory.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
                        override fun onItemSelected(parent: AdapterView<*>?, view: View?, pos: Int, id: Long) {
                            if (pos > 0) categories.getOrNull(pos - 1)?.let { loadSubcategories(it.id) }
                            else loadSubcategories(null)
                        }
                        override fun onNothingSelected(parent: AdapterView<*>?) {}
                    }
                    pendingEditCategoryId?.let { target ->
                        val cIdx = categories.indexOfFirst { it.id == target }
                        if (cIdx >= 0) binding.spCategory.setSelection(cIdx + 1)
                        pendingEditCategoryId = null
                    }
                }
            } catch (_: Exception) {
                categories = emptyList()
            }
        }
    }

    private fun loadSubcategories(categoryId: Int?) {
        if (categoryId == null) {
            subcategories = emptyList()
            binding.spSubcategory.adapter = ArrayAdapter(
                this, android.R.layout.simple_spinner_dropdown_item, listOf("-- Optional Subcategory --")
            )
            return
        }
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@CreateComplaintActivity).getSubcategories(categoryId)
                if (res.isSuccessful && res.body() != null) {
                    subcategories = res.body()!!
                    val labels = listOf("-- Optional Subcategory --") + subcategories.map { it.name }
                    binding.spSubcategory.adapter = ArrayAdapter(
                        this@CreateComplaintActivity,
                        android.R.layout.simple_spinner_dropdown_item,
                        labels
                    )
                    pendingEditSubcatId?.let { target ->
                        val idx = subcategories.indexOfFirst { it.id == target }
                        if (idx >= 0) binding.spSubcategory.setSelection(idx + 1)
                        pendingEditSubcatId = null
                    }
                }
            } catch (_: Exception) {
                subcategories = emptyList()
            }
        }
    }

    private fun saveAsLocalDraft(syncStatus: String) {
        val dept = departments.getOrNull(binding.spDepartment.selectedItemPosition)
        val catPos = binding.spCategory.selectedItemPosition
        val cat = if (catPos > 0) categories.getOrNull(catPos - 1) else null
        val subPos = binding.spSubcategory.selectedItemPosition
        val subcat = if (subPos > 0) subcategories.getOrNull(subPos - 1) else null
        val title = binding.etTitle.text?.toString()?.trim().orEmpty()
        val location = binding.etLocation.text?.toString()?.trim().orEmpty()
        val desc = binding.etDescription.text?.toString()?.trim().orEmpty()

        if (title.isEmpty() && desc.isEmpty()) {
            UiHelpers.toast(this, "Enter at least a title or description to save draft.")
            return
        }

        lifecycleScope.launch {
            CivicDatabase.getInstance(this@CreateComplaintActivity).draftDao().upsert(
                ComplaintDraftEntity(
                    localId = draftLocalId,
                    clientUuid = UUID.randomUUID().toString(),
                    departmentId = dept?.id ?: 1,
                    departmentName = dept?.departmentName ?: "Pending Dept",
                    categoryId = cat?.id,
                    subcategoryId = subcat?.id,
                    title = title,
                    location = location,
                    district = binding.etDistrict.text?.toString()?.trim().orEmpty(),
                    taluk = binding.etTaluk.text?.toString()?.trim().orEmpty(),
                    villageTown = binding.etVillage.text?.toString()?.trim().orEmpty(),
                    latitude = capturedLat,
                    longitude = capturedLng,
                    contactPhone = binding.etContactPhone.text?.toString()?.trim().orEmpty(),
                    description = desc,
                    priority = priorityValues.getOrElse(binding.spPriority.selectedItemPosition) { "MEDIUM" },
                    attachmentUri = selectedFileUri?.toString(),
                    syncStatus = syncStatus
                )
            )
            if (syncStatus == "QUEUED") {
                OfflineSyncWorker.enqueue(this@CreateComplaintActivity)
                UiHelpers.toast(
                    this@CreateComplaintActivity,
                    "Offline: Queued locally for sync when internet returns (NOT yet submitted)."
                )
            } else {
                UiHelpers.toast(this@CreateComplaintActivity, "Saved as offline draft")
            }
            finish()
        }
    }

    private fun submitComplaint() {
        val dept = departments.getOrNull(binding.spDepartment.selectedItemPosition)
        val catPos = binding.spCategory.selectedItemPosition
        val cat = if (catPos > 0) categories.getOrNull(catPos - 1) else null
        val subPos = binding.spSubcategory.selectedItemPosition
        val subcat = if (subPos > 0) subcategories.getOrNull(subPos - 1) else null
        val title = binding.etTitle.text?.toString()?.trim().orEmpty()
        val location = binding.etLocation.text?.toString()?.trim().orEmpty()
        val district = binding.etDistrict.text?.toString()?.trim().orEmpty()
        val taluk = binding.etTaluk.text?.toString()?.trim().orEmpty()
        val village = binding.etVillage.text?.toString()?.trim().orEmpty()
        val contactPhone = binding.etContactPhone.text?.toString()?.trim().orEmpty()
        val desc = binding.etDescription.text?.toString()?.trim().orEmpty()
        val priority = priorityValues.getOrElse(binding.spPriority.selectedItemPosition) { "MEDIUM" }

        if (dept == null || title.isEmpty() || location.isEmpty() || desc.isEmpty()) {
            UiHelpers.toast(this, "Please fill all required fields.")
            return
        }

        binding.progressSubmit.visibility = View.VISIBLE
        binding.btnSubmit.isEnabled = false

        lifecycleScope.launch {
            try {
                val filePart = selectedFileUri?.let {
                    FileUploadHelper.uriToMultipartPart(this@CreateComplaintActivity, it, "image")
                }
                val extraParts = extraMediaUris.mapNotNull { uri ->
                    FileUploadHelper.uriToMultipartPart(this@CreateComplaintActivity, uri, "attachments")
                }

                val api = ApiClient.getApi(this@CreateComplaintActivity)
                val deptPart = FileUploadHelper.textPart(dept.id.toString())
                val catPart = cat?.let { FileUploadHelper.textPart(it.id.toString()) }
                val titlePart = FileUploadHelper.textPart(title)
                val locPart = FileUploadHelper.textPart(location)
                val phonePart = contactPhone.takeIf { it.isNotEmpty() }?.let { FileUploadHelper.textPart(it) }
                val descPart = FileUploadHelper.textPart(desc)
                val priorityPart = FileUploadHelper.textPart(priority)

                val res = if (editComplaintId != null) {
                    api.updateComplaint(editComplaintId!!, deptPart, catPart, titlePart, locPart, phonePart, descPart, priorityPart, filePart)
                } else {
                    api.createComplaint(
                        department = deptPart,
                        category = catPart,
                        subcategory = subcat?.let { FileUploadHelper.textPart(it.id.toString()) },
                        title = titlePart,
                        location = locPart,
                        district = district.takeIf { it.isNotEmpty() }?.let { FileUploadHelper.textPart(it) },
                        taluk = taluk.takeIf { it.isNotEmpty() }?.let { FileUploadHelper.textPart(it) },
                        villageTown = village.takeIf { it.isNotEmpty() }?.let { FileUploadHelper.textPart(it) },
                        latitude = capturedLat?.let { FileUploadHelper.textPart(it.toString()) },
                        longitude = capturedLng?.let { FileUploadHelper.textPart(it.toString()) },
                        contactPhone = phonePart,
                        description = descPart,
                        priority = priorityPart,
                        clientUuid = FileUploadHelper.textPart(UUID.randomUUID().toString()),
                        image = filePart,
                        attachments = extraParts
                    )
                }

                if (res.isSuccessful && res.body() != null) {
                    val body = res.body()!!
                    val savedId = body.complaint.complaintId
                    if (draftLocalId > 0L) {
                        CivicDatabase.getInstance(this@CreateComplaintActivity).draftDao().deleteById(draftLocalId)
                    }
                    if (body.similarComplaints.isNotEmpty()) {
                        val similarText = body.similarComplaints.joinToString("\n") { "• ${it.complaintId}: ${it.title} (${it.status})" }
                        AlertDialog.Builder(this@CreateComplaintActivity)
                            .setTitle("Submitted #$savedId (Similar Issues Detected)")
                            .setMessage("Your complaint is submitted. Note these similar active complaints nearby:\n\n$similarText")
                            .setPositiveButton("View Complaint") { _, _ -> openDetailAndFinish(savedId) }
                            .setCancelable(false)
                            .show()
                    } else {
                        UiHelpers.toast(this@CreateComplaintActivity, if (editComplaintId != null) "Updated: $savedId" else "Submitted: $savedId")
                        if (editComplaintId == null) openDetailAndFinish(savedId) else finish()
                    }
                } else {
                    UiHelpers.toast(
                        this@CreateComplaintActivity,
                        ApiErrorParser.parse(res.errorBody()?.string(), "Save failed")
                    )
                }
            } catch (_: Exception) {
                if (editComplaintId == null) {
                    saveAsLocalDraft("QUEUED")
                } else {
                    UiHelpers.toast(this@CreateComplaintActivity, "Network error while saving edit")
                }
            } finally {
                binding.progressSubmit.visibility = View.GONE
                binding.btnSubmit.isEnabled = true
            }
        }
    }

    private fun openDetailAndFinish(savedId: String) {
        startActivity(
            Intent(this, ComplaintDetailActivity::class.java)
                .putExtra(ComplaintDetailActivity.EXTRA_COMPLAINT_ID, savedId)
        )
        finish()
    }

    companion object {
        const val EXTRA_EDIT_COMPLAINT_ID = "extra_edit_complaint_id"
        const val EXTRA_DRAFT_LOCAL_ID = "extra_draft_local_id"
    }
}
