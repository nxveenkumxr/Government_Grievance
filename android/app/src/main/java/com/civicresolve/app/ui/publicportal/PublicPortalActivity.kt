package com.civicresolve.app.ui.publicportal

import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.View
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import com.civicresolve.app.data.model.ApiErrorParser
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.data.session.SessionManager
import com.civicresolve.app.databinding.ActivityPublicPortalBinding
import com.civicresolve.app.util.UiHelpers
import kotlinx.coroutines.launch

class PublicPortalActivity : AppCompatActivity() {

    private lateinit var binding: ActivityPublicPortalBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityPublicPortalBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.toolbar.setNavigationOnClickListener { finish() }
        binding.btnTrackNow.setOnClickListener { trackComplaint() }
        binding.btnContactSupport.setOnClickListener {
            startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:1800112026")))
        }
        binding.btnPrivacy.setOnClickListener {
            showLegalDialog(
                "Privacy Policy",
                "CivicConnect collects grievance details, optional location coordinates, and contact metadata solely for public issue resolution. Public statistics and public ID tracking never expose citizen names, phone numbers, or street addresses."
            )
        }
        binding.btnTerms.setOnClickListener {
            showLegalDialog(
                "Terms & Conditions",
                "Citizens agree to report genuine civic issues without abusive media. Department Heads and Officers must process assigned grievances within configured SLA guidelines. All actions are audited."
            )
        }

        loadPublicPortal()
    }

    private fun trackComplaint() {
        val code = binding.etTrackId.text?.toString()?.trim().orEmpty().uppercase()
        if (code.isEmpty()) {
            UiHelpers.toast(this, "Enter Complaint ID")
            return
        }
        binding.btnTrackNow.isEnabled = false
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@PublicPortalActivity).publicTrack(code)
                if (res.isSuccessful && res.body() != null) {
                    val t = res.body()!!
                    binding.tvTrackResult.visibility = View.VISIBLE
                    binding.tvTrackResult.text = buildString {
                        append("${t.complaintId} — ${t.title}\n")
                        append("Status: ${t.statusDisplay} • Priority: ${t.priorityDisplay}\n")
                        append("Department: ${t.departmentName}\n\n")
                        append("Milestones:\n")
                        t.timeline.forEach { step ->
                            append("${step.symbol} ${step.name} (${UiHelpers.shortDate(step.date)})\n")
                        }
                    }.trim()
                } else {
                    binding.tvTrackResult.visibility = View.VISIBLE
                    binding.tvTrackResult.text = ApiErrorParser.parse(res.errorBody()?.string(), "Complaint ID not found.")
                }
            } catch (e: Exception) {
                UiHelpers.toast(this@PublicPortalActivity, "Network error: ${e.localizedMessage}")
            } finally {
                binding.btnTrackNow.isEnabled = true
            }
        }
    }

    private fun loadPublicPortal() {
        val lang = SessionManager(this).getLanguageCode()
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@PublicPortalActivity).getPublicPortal()
                if (res.isSuccessful && res.body() != null) {
                    val data = res.body()!!
                    binding.tvPublicStats.text = buildString {
                        append("Total: ${data.stats["total"] ?: 0} • Resolved: ${data.stats["resolved"] ?: 0} • Active: ${data.stats["in_progress"] ?: 0}\n\n")
                        data.departments.forEach { d ->
                            append("• ${d.name}: ${d.resolved}/${d.total} resolved\n")
                        }
                    }.trim()

                    binding.tvAnnouncements.text = if (data.announcements.isEmpty()) {
                        "No active announcements."
                    } else {
                        data.announcements.joinToString("\n\n") { a ->
                            "• ${a.title}\n  ${a.body}"
                        }
                    }

                    binding.tvFaqs.text = if (data.faqs.isEmpty()) {
                        "No FAQs published yet."
                    } else {
                        data.faqs.joinToString("\n\n") { f ->
                            val q = if (lang == "ta" && !f.questionTa.isNullOrBlank()) f.questionTa else f.question
                            val a = if (lang == "ta" && !f.answerTa.isNullOrBlank()) f.answerTa else f.answer
                            "Q: $q\nA: $a"
                        }
                    }
                }
            } catch (_: Exception) {
                binding.tvPublicStats.text = "Connect to the internet to load live public portal statistics."
            }
        }
    }

    private fun showLegalDialog(title: String, msg: String) {
        AlertDialog.Builder(this)
            .setTitle(title)
            .setMessage(msg)
            .setPositiveButton("OK", null)
            .show()
    }
}
