package com.civicresolve.app.ui.notifications

import android.content.Intent
import android.content.res.ColorStateList
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.view.animation.AnimationUtils
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.widget.ImageViewCompat
import androidx.fragment.app.Fragment
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import com.civicresolve.app.R
import com.civicresolve.app.data.model.NotificationItem
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.databinding.FragmentNotificationsBinding
import com.civicresolve.app.databinding.ItemNotificationBinding
import com.civicresolve.app.ui.complaints.ComplaintDetailActivity
import com.civicresolve.app.util.UiHelpers
import kotlinx.coroutines.launch

class NotificationsFragment : Fragment() {

    private var _binding: FragmentNotificationsBinding? = null
    private val binding get() = _binding!!
    private lateinit var adapter: NotificationAdapter

    override fun onCreateView(inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?): View {
        _binding = FragmentNotificationsBinding.inflate(inflater, container, false)
        return binding.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        adapter = NotificationAdapter { item -> openNotification(item) }
        binding.rvNotifications.layoutManager = LinearLayoutManager(requireContext())
        binding.rvNotifications.adapter = adapter

        binding.swipeNotifications.setOnRefreshListener { loadNotifications() }
        binding.btnMarkAllRead.setOnClickListener { markAllRead() }

        loadNotifications()
    }

    fun refreshLive() {
        if (_binding != null && isAdded) loadNotifications()
    }

    private fun loadNotifications() {
        binding.swipeNotifications.isRefreshing = true
        viewLifecycleOwner.lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(requireContext()).getNotifications()
                if (res.isSuccessful && res.body() != null) {
                    val data = res.body()!!
                    binding.tvUnreadSummary.text = "Notifications (${data.unreadCount} unread)"
                    (activity as? com.civicresolve.app.ui.main.MainActivity)?.updateNotificationBadge(data.unreadCount)
                    adapter.submitList(data.results)
                    binding.tvEmptyNotif.visibility = if (data.results.isEmpty()) View.VISIBLE else View.GONE
                }
            } catch (e: Exception) {
                UiHelpers.toast(requireContext(), "Error loading alerts")
            } finally {
                binding.swipeNotifications.isRefreshing = false
            }
        }
    }

    private fun openNotification(item: NotificationItem) {
        viewLifecycleOwner.lifecycleScope.launch {
            if (!item.isRead) {
                try {
                    ApiClient.getApi(requireContext()).markNotificationRead(item.id)
                } catch (_: Exception) {}
            }
            if (!item.complaintCode.isNullOrBlank()) {
                startActivity(
                    Intent(requireContext(), ComplaintDetailActivity::class.java)
                        .putExtra(ComplaintDetailActivity.EXTRA_COMPLAINT_ID, item.complaintCode)
                )
            } else {
                loadNotifications()
            }
        }
    }

    private fun markAllRead() {
        viewLifecycleOwner.lifecycleScope.launch {
            val res = ApiClient.getApi(requireContext()).markAllNotificationsRead()
            if (res.isSuccessful) {
                UiHelpers.toast(requireContext(), "All notifications marked read")
                loadNotifications()
            }
        }
    }

    override fun onDestroyView() {
        super.onDestroyView()
        _binding = null
    }

    private class NotificationAdapter(
        private val onClick: (NotificationItem) -> Unit
    ) : RecyclerView.Adapter<NotificationAdapter.VH>() {

        private val items = mutableListOf<NotificationItem>()

        fun submitList(list: List<NotificationItem>) {
            items.clear()
            items.addAll(list)
            notifyDataSetChanged()
        }

        override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): VH {
            val b = ItemNotificationBinding.inflate(LayoutInflater.from(parent.context), parent, false)
            return VH(b)
        }

        override fun onBindViewHolder(holder: VH, position: Int) {
            holder.bind(items[position])
            holder.itemView.startAnimation(
                AnimationUtils.loadAnimation(holder.itemView.context, R.anim.item_fall_in)
            )
        }
        override fun getItemCount(): Int = items.size

        inner class VH(private val b: ItemNotificationBinding) : RecyclerView.ViewHolder(b.root) {
            fun bind(item: NotificationItem) {
                val ctx = b.root.context
                b.tvNotifMessage.text = item.message
                b.tvNotifDate.text = UiHelpers.shortDate(item.createdAt)
                if (item.isRead) {
                    val muted = ContextCompat.getColor(ctx, R.color.civic_text_muted)
                    b.tvNotifBadge.text = item.complaintCode ?: "Read"
                    b.tvNotifBadge.setTextColor(muted)
                    ViewCompat.setBackgroundTintList(b.viewNotifStrip, ColorStateList.valueOf(ContextCompat.getColor(ctx, R.color.civic_border)))
                    ImageViewCompat.setImageTintList(b.ivNotifBell, ColorStateList.valueOf(muted))
                } else {
                    val active = ContextCompat.getColor(ctx, R.color.civic_secondary)
                    b.tvNotifBadge.text = "● NEW ${item.complaintCode ?: ""}".trim()
                    b.tvNotifBadge.setTextColor(active)
                    ViewCompat.setBackgroundTintList(b.viewNotifStrip, ColorStateList.valueOf(active))
                    ImageViewCompat.setImageTintList(b.ivNotifBell, ColorStateList.valueOf(active))
                }
                b.root.setOnClickListener { onClick(item) }
            }
        }
    }
}
