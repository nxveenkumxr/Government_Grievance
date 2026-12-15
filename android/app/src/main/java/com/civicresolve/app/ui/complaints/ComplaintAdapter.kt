package com.civicresolve.app.ui.complaints

import android.content.res.ColorStateList
import android.view.LayoutInflater
import android.view.ViewGroup
import android.view.animation.AnimationUtils
import androidx.core.view.ViewCompat
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView
import com.civicresolve.app.R
import com.civicresolve.app.data.model.ComplaintItem
import com.civicresolve.app.databinding.ItemComplaintBinding
import com.civicresolve.app.util.UiHelpers

class ComplaintAdapter(
    private val onClick: (ComplaintItem) -> Unit
) : ListAdapter<ComplaintItem, ComplaintAdapter.VH>(DIFF_CALLBACK) {

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): VH {
        val binding = ItemComplaintBinding.inflate(LayoutInflater.from(parent.context), parent, false)
        return VH(binding)
    }

    override fun onBindViewHolder(holder: VH, position: Int) {
        holder.bind(getItem(position))
        holder.itemView.startAnimation(
            AnimationUtils.loadAnimation(holder.itemView.context, R.anim.item_fall_in)
        )
    }

    inner class VH(private val b: ItemComplaintBinding) : RecyclerView.ViewHolder(b.root) {
        fun bind(item: ComplaintItem) {
            val ctx = b.root.context
            val statusColor = UiHelpers.statusColor(ctx, item.status)
            ViewCompat.setBackgroundTintList(b.viewAccentStrip, ColorStateList.valueOf(statusColor))

            b.tvComplaintCode.text = item.complaintId
            b.tvTitle.text = item.title
            b.tvMeta.text = buildString {
                append(item.departmentName)
                if (!item.categoryName.isNullOrBlank()) append(" • ${item.categoryName}")
                append(" • ${item.location}")
            }
            b.tvStatusBadge.text = if (item.isOverdue) "${item.statusDisplay} !" else item.statusDisplay
            b.tvStatusBadge.setTextColor(statusColor)
            b.tvPriority.text = "● ${item.priorityDisplay} Priority"
            b.tvPriority.setTextColor(UiHelpers.priorityColor(ctx, item.priority))
            b.tvDate.text = UiHelpers.shortDate(item.createdAt)
            b.root.setOnClickListener { onClick(item) }
        }
    }

    companion object {
        private val DIFF_CALLBACK = object : DiffUtil.ItemCallback<ComplaintItem>() {
            override fun areItemsTheSame(oldItem: ComplaintItem, newItem: ComplaintItem): Boolean =
                oldItem.id == newItem.id

            override fun areContentsTheSame(oldItem: ComplaintItem, newItem: ComplaintItem): Boolean =
                oldItem == newItem
        }
    }
}
