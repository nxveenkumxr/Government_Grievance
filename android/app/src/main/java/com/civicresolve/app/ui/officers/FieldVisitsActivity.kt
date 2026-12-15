package com.civicresolve.app.ui.officers

import android.content.Intent
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import com.civicresolve.app.data.model.FieldVisitItem
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.databinding.ActivityFieldVisitsBinding
import com.civicresolve.app.databinding.ItemStaffCardBinding
import com.civicresolve.app.ui.complaints.ComplaintDetailActivity
import com.civicresolve.app.util.UiHelpers
import kotlinx.coroutines.launch

class FieldVisitsActivity : AppCompatActivity() {

    private lateinit var binding: ActivityFieldVisitsBinding
    private lateinit var adapter: VisitAdapter

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityFieldVisitsBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.toolbar.setNavigationOnClickListener { finish() }
        adapter = VisitAdapter { visit ->
            visit.complaintCode?.let { code ->
                startActivity(
                    Intent(this, ComplaintDetailActivity::class.java)
                        .putExtra(ComplaintDetailActivity.EXTRA_COMPLAINT_ID, code)
                )
            }
        }
        binding.rvVisits.layoutManager = LinearLayoutManager(this)
        binding.rvVisits.adapter = adapter
        loadVisits()
    }

    private fun loadVisits() {
        binding.progressVisits.visibility = View.VISIBLE
        lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(this@FieldVisitsActivity).getFieldVisits()
                if (res.isSuccessful && res.body() != null) {
                    val items = res.body()!!
                    adapter.submitList(items)
                    binding.tvEmptyVisits.visibility = if (items.isEmpty()) View.VISIBLE else View.GONE
                } else {
                    UiHelpers.toast(this@FieldVisitsActivity, "Failed to load field visits")
                }
            } catch (e: Exception) {
                UiHelpers.toast(this@FieldVisitsActivity, "Network error: ${e.localizedMessage}")
            } finally {
                binding.progressVisits.visibility = View.GONE
            }
        }
    }

    private class VisitAdapter(
        private val onClick: (FieldVisitItem) -> Unit
    ) : RecyclerView.Adapter<VisitAdapter.VH>() {

        private val items = mutableListOf<FieldVisitItem>()
        fun submitList(list: List<FieldVisitItem>) {
            items.clear(); items.addAll(list); notifyDataSetChanged()
        }

        override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): VH =
            VH(ItemStaffCardBinding.inflate(LayoutInflater.from(parent.context), parent, false))

        override fun onBindViewHolder(holder: VH, position: Int) = holder.bind(items[position])
        override fun getItemCount(): Int = items.size

        inner class VH(private val b: ItemStaffCardBinding) : RecyclerView.ViewHolder(b.root) {
            fun bind(v: FieldVisitItem) {
                b.tvCardTitle.text = "${v.complaintCode ?: "Complaint"} • ${v.officerName ?: "Officer"}"
                b.tvCardBadge.text = if (v.gpsVerified) "GPS Verified" else "Unverified GPS"
                b.tvCardSubtitle.text = "Check-in: ${UiHelpers.shortDate(v.checkInAt)} (${v.checkInLat ?: "-"}, ${v.checkInLng ?: "-"})"
                b.tvCardMeta.text = buildString {
                    append(if (v.checkOutAt != null) "Checked out: ${UiHelpers.shortDate(v.checkOutAt)}" else "Visit Active")
                    if (!v.notes.isNullOrBlank()) append(" • ${v.notes}")
                }
                b.root.setOnClickListener { onClick(v) }
            }
        }
    }
}
