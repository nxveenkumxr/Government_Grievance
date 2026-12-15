package com.civicresolve.app.ui.complaints

import android.Manifest
import android.annotation.SuppressLint
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.location.LocationManager
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.Spinner
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import coil.load
import com.civicresolve.app.data.model.ApiErrorParser
import com.civicresolve.app.data.model.AssignOfficerRequest
import com.civicresolve.app.data.model.ComplaintDetail
import com.civicresolve.app.data.model.EscalateRequest
import com.civicresolve.app.data.model.FeedbackRequest
import com.civicresolve.app.data.model.FieldVisitRequest
import com.civicresolve.app.data.model.LinkDuplicateRequest
import com.civicresolve.app.data.model.ReopenComplaintRequest
import com.civicresolve.app.data.model.RespondAssignmentRequest
import com.civicresolve.app.data.model.ReviewResolutionRequest
import com.civicresolve.app.data.model.UserSummary
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.data.remote.WebSocketManager
import com.civicresolve.app.data.session.SessionManager
import com.civicresolve.app.databinding.ActivityComplaintDetailBinding
import com.civicresolve.app.util.FileUploadHelper
import com.civicresolve.app.util.UiHelpers
import com.google.android.material.button.MaterialButton
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch

class ComplaintDetailActivity : AppCompatActivity() {

    private lateinit var binding: ActivityComplaintDetailBinding
    private lateinit var complaintId: String
    private var currentDetail: ComplaintDetail? = null
    private var selectedProofUri: Uri? = null
    private var tvProofLabelRef: TextView? = null
    private var selectedUploadStage: String = "BEFORE_WORK"

    private val proofPicker = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) {
            selectedProofUri = uri
            tvProofLabelRef?.text = "Proof: ${FileUploadHelper.queryFileName(this, uri)}"
        }
    }

    private val stageMediaPicker = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) uploadStageAttachment(uri, selectedUploadStage)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityComplaintDetailBinding.inflate(layoutInflater)
        setContentView(binding.root)

        complaintId = intent.getStringExtra(EXTRA_COMPLAINT_ID).orEmpty()
        binding.toolbar.setNavigationOnClickListener { finish() }
        binding.toolbar.title = "Complaint #$complaintId"

        binding.btnAssignOfficer.setOnClickListener { openAssignOfficerDialog() }
        binding.btnAcceptAssignment.setOnClickListener { respondAssignment("ACCEPT", "") }
        binding.btnRejectAssignment.setOnClickListener { openReasonDialog("Reject Assignment") { respondAssignment("REJECT", it) } }
        binding.btnFieldCheckIn.setOnClickListener { sendFieldVisit("CHECK_IN") }
        binding.btnFieldCheckOut.setOnClickListener { openReasonDialog("Field Check-Out Notes") { sendFieldVisit("CHECK_OUT", it) } }
        binding.btnApproveResolution.setOnClickListener { openReasonDialog("Approve Resolution Remarks (Optional)") { reviewResolution("APPROVE", it) } }
        binding.btnRejectResolution.setOnClickListener { openReasonDialog("Rejection Reason *") { reviewResolution("REJECT", it) } }
        binding.btnUpdateStatus.setOnClickListener { openStatusUpdateDialog() }
        binding.btnSubmitFeedback.setOnClickListener { openFeedbackDialog() }
        binding.btnReopen.setOnClickListener { openReasonDialog("Reason for Reopening") { reopenComplaint(it) } }
        binding.btnMoreActions.setOnClickListener { openMoreActionsDialog() }

        lifecycleScope.launch {
            WebSocketManager.events.collectLatest { ev ->
                if (ev.complaintId == complaintId) loadDetail()
            }
        }

        loadDetail()
    }

    override fun onResume() {
        super.onResume()
        loadDetail()
    }

    private fun loadDetail() {
        binding.progressDetail.visibility = View.VISIBLE
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@ComplaintDetailActivity).getComplaintDetail(complaintId)
                if (res.isSuccessful && res.body() != null) {
                    currentDetail = res.body()!!
                    bindDetail(currentDetail!!)
                } else {
                    UiHelpers.toast(this@ComplaintDetailActivity, "Unable to load complaint")
                }
            } catch (e: Exception) {
                UiHelpers.toast(this@ComplaintDetailActivity, "Network error: ${e.localizedMessage}")
            } finally {
                binding.progressDetail.visibility = View.GONE
            }
        }
    }

    private fun bindDetail(c: ComplaintDetail) {
        binding.tvComplaintCode.text = c.complaintId
        binding.tvStatus.text = if (c.isOverdue) "${c.statusDisplay} • OVERDUE" else c.statusDisplay
        binding.tvStatus.setTextColor(UiHelpers.statusColor(this, c.status))
        binding.tvTitle.text = c.title
        binding.tvDescription.text = c.description

        binding.tvSpecs.text = buildString {
            append("Dept: ${c.departmentName}")
            if (!c.categoryName.isNullOrBlank()) append(" (${c.categoryName})")
            if (!c.subcategoryName.isNullOrBlank()) append(" / ${c.subcategoryName}")
            append("\nLocation: ${c.location}")
            val region = listOfNotNull(c.villageTown?.takeIf { it.isNotBlank() }, c.taluk?.takeIf { it.isNotBlank() }, c.district?.takeIf { it.isNotBlank() }).joinToString(", ")
            if (region.isNotBlank()) append(" ($region)")
            if (c.latitude != null && c.longitude != null) append("\nGPS: ${c.latitude}, ${c.longitude}")
            if (!c.contactPhone.isNullOrBlank()) append("\nContact Phone: ${c.contactPhone}")
            append("\nPriority: ${c.priorityDisplay} • Submitted: ${UiHelpers.shortDate(c.createdAt)}")
            if (!c.dueAt.isNullOrBlank()) append(" • SLA Due: ${UiHelpers.shortDate(c.dueAt)}")
            if (!c.assignedOfficerName.isNullOrBlank()) append("\nAssigned Officer: ${c.assignedOfficerName}")
            if (!c.duplicateOfCode.isNullOrBlank()) append("\nLinked Duplicate Of: #${c.duplicateOfCode}")
        }

        if (!c.imageUrl.isNullOrBlank()) {
            if (c.imageUrl.endsWith(".pdf", ignoreCase = true)) {
                binding.ivEvidence.visibility = View.GONE
                binding.btnOpenEvidenceDoc.visibility = View.VISIBLE
                binding.btnOpenEvidenceDoc.setOnClickListener { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(c.imageUrl))) }
            } else {
                binding.btnOpenEvidenceDoc.visibility = View.GONE
                binding.ivEvidence.visibility = View.VISIBLE
                binding.ivEvidence.load(c.imageUrl)
            }
        } else {
            binding.ivEvidence.visibility = View.GONE
            binding.btnOpenEvidenceDoc.visibility = View.GONE
        }

        if (!c.resolutionRemarks.isNullOrBlank() || !c.resolvedImageUrl.isNullOrBlank()) {
            binding.cardResolution.visibility = View.VISIBLE
            binding.tvResolutionRemarks.text = c.resolutionRemarks ?: "Proof uploaded."
            if (!c.resolvedImageUrl.isNullOrBlank()) {
                if (c.resolvedImageUrl.endsWith(".pdf", ignoreCase = true)) {
                    binding.ivResolvedProof.visibility = View.GONE
                    binding.btnOpenProofDoc.visibility = View.VISIBLE
                    binding.btnOpenProofDoc.setOnClickListener { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(c.resolvedImageUrl))) }
                } else {
                    binding.btnOpenProofDoc.visibility = View.GONE
                    binding.ivResolvedProof.visibility = View.VISIBLE
                    binding.ivResolvedProof.load(c.resolvedImageUrl)
                }
            }
        } else {
            binding.cardResolution.visibility = View.GONE
        }

        if (c.attachments.isNotEmpty() || c.fieldVisits.isNotEmpty()) {
            binding.cardMediaVisits.visibility = View.VISIBLE
            binding.layoutAttachmentButtons.removeAllViews()
            c.attachments.forEach { att ->
                val btn = MaterialButton(this, null, com.google.android.material.R.attr.materialButtonOutlinedStyle).apply {
                    text = "${att.stage} (${att.mediaType}) — ${att.caption?.takeIf { it.isNotBlank() } ?: "Open File"}"
                    setOnClickListener {
                        att.fileUrl?.let { url -> startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) }
                    }
                }
                binding.layoutAttachmentButtons.addView(btn)
            }
            binding.tvFieldVisitsLog.text = if (c.fieldVisits.isEmpty()) {
                ""
            } else {
                "Field Visits:\n" + c.fieldVisits.joinToString("\n") { v ->
                    "• ${v.officerName ?: "Officer"} (${UiHelpers.shortDate(v.checkInAt)}) " +
                        (if (v.gpsVerified) "[GPS Verified]" else "[Unverified]") +
                        if (!v.notes.isNullOrBlank()) " — ${v.notes}" else ""
                }
            }
        } else {
            binding.cardMediaVisits.visibility = View.GONE
        }

        if (c.feedbackRating != null) {
            binding.cardFeedback.visibility = View.VISIBLE
            val stars = "★".repeat(c.feedbackRating) + "☆".repeat((5 - c.feedbackRating).coerceAtLeast(0))
            binding.tvFeedbackTitle.text = "Citizen Rating: $stars (${c.feedbackRating}/5)"
            binding.tvFeedbackComment.text = c.feedbackComment?.takeIf { it.isNotBlank() } ?: "No written comment."
        } else {
            binding.cardFeedback.visibility = View.GONE
        }

        binding.tvTimeline.text = c.timeline.joinToString("\n") { step ->
            "${step.symbol} ${step.name} — ${UiHelpers.shortDate(step.date)}"
        }

        binding.tvHistory.text = if (c.history.isEmpty()) {
            "No activity entries yet."
        } else {
            c.history.joinToString("\n\n") { h ->
                "• ${h.statusDisplay} (${UiHelpers.shortDate(h.changedAt)}) by ${h.changedByName ?: "System"}\n  ${h.remarks ?: ""}"
            }
        }

        configureRoleActions(c)
    }

    private fun configureRoleActions(c: ComplaintDetail) {
        val session = SessionManager(this)
        val role = session.getRole()
        val userId = session.getUserId()

        val isSupervisor = role in listOf("ADMIN", "DEPARTMENT_HEAD")
        val isAssignedOfficer = role == "OFFICER" && c.assignedOfficer == userId

        binding.btnAssignOfficer.visibility = if (isSupervisor) View.VISIBLE else View.GONE
        binding.layoutReviewResolution.visibility =
            if (isSupervisor && c.status == "RESOLUTION_SUBMITTED") View.VISIBLE else View.GONE

        binding.layoutOfficerAcceptReject.visibility =
            if (isAssignedOfficer && c.status == "ASSIGNED") View.VISIBLE else View.GONE
        binding.layoutFieldVisitActions.visibility =
            if (isAssignedOfficer && c.status in listOf("ASSIGNED", "ACCEPTED", "IN_PROGRESS", "ON_HOLD", "REOPENED", "ESCALATED")) View.VISIBLE else View.GONE

        binding.btnUpdateStatus.visibility = if (isSupervisor || isAssignedOfficer) View.VISIBLE else View.GONE

        val isOwner = c.citizen?.id == userId || role == "CITIZEN"
        binding.btnSubmitFeedback.visibility = if (isOwner && c.status in listOf("RESOLVED", "CLOSED")) View.VISIBLE else View.GONE
        binding.btnReopen.visibility = if (isOwner && c.status in listOf("RESOLVED", "CLOSED", "REJECTED")) View.VISIBLE else View.GONE
        binding.btnMoreActions.visibility = View.VISIBLE
    }

    private fun openMoreActionsDialog() {
        val c = currentDetail ?: return
        val session = SessionManager(this)
        val role = session.getRole()
        val userId = session.getUserId()
        val isSupervisor = role in listOf("ADMIN", "DEPARTMENT_HEAD")
        val isAssignedOfficer = role == "OFFICER" && c.assignedOfficer == userId
        val isOwner = c.citizen?.id == userId || role == "CITIZEN"

        val labels = mutableListOf<String>()
        val actions = mutableListOf<() -> Unit>()

        if (c.latitude != null && c.longitude != null) {
            labels += "Open in Google Maps"
            actions += {
                val uri = Uri.parse("geo:${c.latitude},${c.longitude}?q=${c.latitude},${c.longitude}(${Uri.encode(c.complaintId)})")
                startActivity(Intent(Intent.ACTION_VIEW, uri))
            }
        }
        if (isSupervisor || isAssignedOfficer || isOwner) {
            labels += "Upload Photo / Video / Before-After"
            actions += { openStageMediaDialog() }
        }
        if ((isOwner && c.status in listOf("PENDING", "SUBMITTED")) || role == "ADMIN") {
            labels += "Edit Complaint Details"
            actions += { openEditComplaint() }
        }
        if (isSupervisor) {
            labels += "Escalate SLA"
            actions += { openReasonDialog("Escalation Reason") { escalateComplaint(it) } }
            labels += "Link Duplicate Complaint"
            actions += { openLinkDuplicateDialog() }
        }
        labels += "Download Official PDF Report"
        actions += { downloadPdf() }

        AlertDialog.Builder(this)
            .setTitle("Complaint Actions")
            .setItems(labels.toTypedArray()) { _, which -> actions[which].invoke() }
            .setNegativeButton("Close", null)
            .show()
    }

    private fun respondAssignment(decision: String, reason: String) {
        lifecycleScope.launch {
            val res = ApiClient.getApi(this@ComplaintDetailActivity)
                .respondAssignment(complaintId, RespondAssignmentRequest(decision, reason))
            if (res.isSuccessful && res.body() != null) {
                UiHelpers.toast(this@ComplaintDetailActivity, res.body()!!.message ?: "Updated")
                bindDetail(res.body()!!.complaint)
            } else {
                UiHelpers.toast(this@ComplaintDetailActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Failed"))
            }
        }
    }

    @SuppressLint("MissingPermission")
    private fun sendFieldVisit(action: String, notes: String = "") {
        var lat: Double? = null
        var lng: Double? = null
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) {
            val lm = getSystemService(Context.LOCATION_SERVICE) as LocationManager
            val loc = lm.getLastKnownLocation(LocationManager.GPS_PROVIDER) ?: lm.getLastKnownLocation(LocationManager.NETWORK_PROVIDER)
            lat = loc?.latitude
            lng = loc?.longitude
        }
        lifecycleScope.launch {
            val res = ApiClient.getApi(this@ComplaintDetailActivity)
                .recordFieldVisit(complaintId, FieldVisitRequest(action, lat, lng, notes))
            if (res.isSuccessful && res.body() != null) {
                UiHelpers.toast(this@ComplaintDetailActivity, "Field visit $action recorded")
                loadDetail()
            } else {
                UiHelpers.toast(this@ComplaintDetailActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Visit failed"))
            }
        }
    }

    private fun openStageMediaDialog() {
        val role = SessionManager(this).getRole()
        val stages = if (role in listOf("OFFICER", "DEPARTMENT_HEAD", "ADMIN")) {
            arrayOf("BEFORE_WORK", "AFTER_WORK", "RESOLUTION_DOC", "EVIDENCE")
        } else {
            arrayOf("EVIDENCE")
        }
        AlertDialog.Builder(this)
            .setTitle("Select Media Evidence Stage")
            .setItems(stages) { _, idx ->
                selectedUploadStage = stages[idx]
                stageMediaPicker.launch("*/*")
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun uploadStageAttachment(uri: Uri, stage: String) {
        lifecycleScope.launch {
            val part = FileUploadHelper.uriToMultipartPart(this@ComplaintDetailActivity, uri, "file") ?: return@launch
            val res = ApiClient.getApi(this@ComplaintDetailActivity).uploadComplaintAttachment(
                complaintId,
                FileUploadHelper.textPart(stage),
                null,
                currentDetail?.latitude?.let { FileUploadHelper.textPart(it.toString()) },
                currentDetail?.longitude?.let { FileUploadHelper.textPart(it.toString()) },
                part
            )
            if (res.isSuccessful) {
                UiHelpers.toast(this@ComplaintDetailActivity, "Evidence uploaded ($stage)")
                loadDetail()
            } else {
                UiHelpers.toast(this@ComplaintDetailActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Upload failed"))
            }
        }
    }

    private fun reviewResolution(decision: String, reason: String) {
        lifecycleScope.launch {
            val res = ApiClient.getApi(this@ComplaintDetailActivity)
                .reviewResolution(complaintId, ReviewResolutionRequest(decision, reason))
            if (res.isSuccessful && res.body() != null) {
                UiHelpers.toast(this@ComplaintDetailActivity, res.body()!!.message ?: "Reviewed")
                bindDetail(res.body()!!.complaint)
            } else {
                UiHelpers.toast(this@ComplaintDetailActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Failed"))
            }
        }
    }

    private fun escalateComplaint(reason: String) {
        lifecycleScope.launch {
            val res = ApiClient.getApi(this@ComplaintDetailActivity)
                .escalateComplaint(complaintId, EscalateRequest(reason))
            if (res.isSuccessful && res.body() != null) {
                UiHelpers.toast(this@ComplaintDetailActivity, "Complaint escalated")
                bindDetail(res.body()!!.complaint)
            } else {
                UiHelpers.toast(this@ComplaintDetailActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Failed"))
            }
        }
    }

    private fun openLinkDuplicateDialog() {
        openReasonDialog("Enter Primary Complaint ID (e.g. GRV000003)") { primaryId ->
            lifecycleScope.launch {
                val res = ApiClient.getApi(this@ComplaintDetailActivity)
                    .linkDuplicate(complaintId, LinkDuplicateRequest(primaryId))
                if (res.isSuccessful && res.body() != null) {
                    UiHelpers.toast(this@ComplaintDetailActivity, "Linked as duplicate")
                    bindDetail(res.body()!!.complaint)
                } else {
                    UiHelpers.toast(this@ComplaintDetailActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Failed"))
                }
            }
        }
    }

    private fun openEditComplaint() {
        startActivity(
            Intent(this, CreateComplaintActivity::class.java)
                .putExtra(CreateComplaintActivity.EXTRA_EDIT_COMPLAINT_ID, complaintId)
        )
    }

    private fun downloadPdf() {
        binding.btnMoreActions.isEnabled = false
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@ComplaintDetailActivity).downloadComplaintPdf(complaintId)
                if (res.isSuccessful && res.body() != null) {
                    val opened = FileUploadHelper.saveAndOpenFile(
                        this@ComplaintDetailActivity, res.body()!!, "$complaintId.pdf", "application/pdf"
                    )
                    if (!opened) UiHelpers.toast(this@ComplaintDetailActivity, "Saved, but no PDF app found to open it.")
                } else {
                    UiHelpers.toast(this@ComplaintDetailActivity, "Failed to download PDF")
                }
            } catch (e: Exception) {
                UiHelpers.toast(this@ComplaintDetailActivity, "Download error: ${e.localizedMessage}")
            } finally {
                binding.btnMoreActions.isEnabled = true
            }
        }
    }

    private fun openAssignOfficerDialog() {
        lifecycleScope.launch {
            val deptId = currentDetail?.department?.takeIf { it > 0 }
            val res = ApiClient.getApi(this@ComplaintDetailActivity).getOfficers(deptId)
            if (!res.isSuccessful || res.body().isNullOrEmpty()) {
                UiHelpers.toast(this@ComplaintDetailActivity, "No active officers available in this department")
                return@launch
            }
            val officers: List<UserSummary> = res.body()!!
            val names = officers.map { "${it.fullName ?: it.username} (${it.activeTotal ?: 0} active)" }.toTypedArray()

            AlertDialog.Builder(this@ComplaintDetailActivity)
                .setTitle("Assign Field Officer")
                .setItems(names) { _, idx ->
                    val selected = officers[idx]
                    lifecycleScope.launch {
                        val assignRes = ApiClient.getApi(this@ComplaintDetailActivity)
                            .assignOfficer(complaintId, AssignOfficerRequest(selected.id))
                        if (assignRes.isSuccessful && assignRes.body() != null) {
                            UiHelpers.toast(this@ComplaintDetailActivity, "Officer assigned")
                            bindDetail(assignRes.body()!!.complaint)
                        } else {
                            UiHelpers.toast(
                                this@ComplaintDetailActivity,
                                ApiErrorParser.parse(assignRes.errorBody()?.string(), "Assignment failed")
                            )
                        }
                    }
                }
                .setNegativeButton("Cancel", null)
                .show()
        }
    }

    private fun openStatusUpdateDialog() {
        val role = SessionManager(this).getRole()
        val statusValues = if (role in listOf("ADMIN", "DEPARTMENT_HEAD")) {
            listOf("UNDER_REVIEW", "IN_PROGRESS", "ON_HOLD", "RESOLUTION_SUBMITTED", "RESOLVED", "REJECTED", "ESCALATED", "CLOSED")
        } else {
            listOf("UNDER_REVIEW", "IN_PROGRESS", "ON_HOLD", "RESOLUTION_SUBMITTED", "RESOLVED", "REJECTED")
        }

        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 24, 48, 8)
        }
        val spinner = Spinner(this).apply {
            adapter = ArrayAdapter(this@ComplaintDetailActivity, android.R.layout.simple_spinner_dropdown_item, statusValues)
        }
        val etRemarks = EditText(this).apply {
            hint = "Investigation / resolution remarks"
            setText(currentDetail?.resolutionRemarks ?: "")
        }
        selectedProofUri = null
        val tvProofLabel = TextView(this).apply {
            text = "No proof document selected (optional)"
            setPadding(0, 8, 0, 8)
        }
        tvProofLabelRef = tvProofLabel
        val btnPickProof = Button(this).apply {
            text = "Attach Proof Photo / PDF"
            setOnClickListener { proofPicker.launch("*/*") }
        }
        container.addView(spinner)
        container.addView(etRemarks)
        container.addView(btnPickProof)
        container.addView(tvProofLabel)

        AlertDialog.Builder(this)
            .setTitle("Update Complaint Status")
            .setView(container)
            .setPositiveButton("Save") { _, _ ->
                val newStatus = statusValues[spinner.selectedItemPosition]
                val remarks = etRemarks.text.toString().trim()
                lifecycleScope.launch {
                    val proofPart = selectedProofUri?.let {
                        FileUploadHelper.uriToMultipartPart(this@ComplaintDetailActivity, it, "resolved_image")
                    }
                    val res = ApiClient.getApi(this@ComplaintDetailActivity).updateComplaintStatus(
                        complaintId,
                        FileUploadHelper.textPart(newStatus),
                        FileUploadHelper.textPart(remarks),
                        proofPart
                    )
                    if (res.isSuccessful && res.body() != null) {
                        UiHelpers.toast(this@ComplaintDetailActivity, "Status updated")
                        bindDetail(res.body()!!.complaint)
                    } else {
                        UiHelpers.toast(
                            this@ComplaintDetailActivity,
                            ApiErrorParser.parse(res.errorBody()?.string(), "Update failed")
                        )
                    }
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun openReasonDialog(title: String, onSubmit: (String) -> Unit) {
        val input = EditText(this).apply { hint = title }
        AlertDialog.Builder(this)
            .setTitle(title)
            .setView(input)
            .setPositiveButton("Submit") { _, _ -> onSubmit(input.text.toString().trim()) }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun openFeedbackDialog() {
        val ratings = arrayOf("5 - Excellent", "4 - Good", "3 - Average", "2 - Poor", "1 - Very Poor")
        val ratingNums = intArrayOf(5, 4, 3, 2, 1)
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 24, 48, 8)
        }
        val spinner = Spinner(this).apply {
            adapter = ArrayAdapter(this@ComplaintDetailActivity, android.R.layout.simple_spinner_dropdown_item, ratings)
        }
        val etComment = EditText(this).apply { hint = "Optional feedback comment" }
        container.addView(spinner)
        container.addView(etComment)

        AlertDialog.Builder(this)
            .setTitle("Rate Resolution")
            .setView(container)
            .setPositiveButton("Submit") { _, _ ->
                val rating = ratingNums[spinner.selectedItemPosition]
                val comment = etComment.text.toString().trim()
                lifecycleScope.launch {
                    val res = ApiClient.getApi(this@ComplaintDetailActivity)
                        .submitFeedback(complaintId, FeedbackRequest(rating, comment))
                    if (res.isSuccessful && res.body() != null) {
                        UiHelpers.toast(this@ComplaintDetailActivity, "Feedback saved")
                        bindDetail(res.body()!!.complaint)
                    }
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun reopenComplaint(reason: String) {
        lifecycleScope.launch {
            val res = ApiClient.getApi(this@ComplaintDetailActivity)
                .reopenComplaint(complaintId, ReopenComplaintRequest(reason))
            if (res.isSuccessful && res.body() != null) {
                UiHelpers.toast(this@ComplaintDetailActivity, "Complaint reopened")
                bindDetail(res.body()!!.complaint)
            } else {
                UiHelpers.toast(this@ComplaintDetailActivity, ApiErrorParser.parse(res.errorBody()?.string(), "Reopen failed"))
            }
        }
    }

    companion object {
        const val EXTRA_COMPLAINT_ID = "extra_complaint_id"
    }
}
