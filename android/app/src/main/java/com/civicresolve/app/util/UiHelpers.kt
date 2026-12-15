package com.civicresolve.app.util

import android.content.Context
import android.widget.Toast
import androidx.appcompat.app.AppCompatDelegate
import androidx.core.content.ContextCompat
import androidx.core.os.LocaleListCompat
import com.civicresolve.app.R
import com.civicresolve.app.data.session.SessionManager

object UiHelpers {

    fun applyUserPreferences(context: Context) {
        val session = SessionManager(context)
        val nightMode = when (session.getDarkMode()) {
            1 -> AppCompatDelegate.MODE_NIGHT_NO
            2 -> AppCompatDelegate.MODE_NIGHT_YES
            else -> AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM
        }
        AppCompatDelegate.setDefaultNightMode(nightMode)
        val lang = session.getLanguageCode()
        AppCompatDelegate.setApplicationLocales(LocaleListCompat.forLanguageTags(lang))
    }

    fun statusColor(context: Context, status: String): Int = when (status) {
        "RESOLVED", "CLOSED" -> ContextCompat.getColor(context, R.color.civic_success)
        "REJECTED", "ESCALATED" -> ContextCompat.getColor(context, R.color.civic_danger)
        "IN_PROGRESS", "UNDER_REVIEW", "ACCEPTED", "RESOLUTION_SUBMITTED" ->
            ContextCompat.getColor(context, R.color.civic_info)
        "ASSIGNED" -> ContextCompat.getColor(context, R.color.civic_secondary)
        "ON_HOLD", "REOPENED" -> ContextCompat.getColor(context, R.color.civic_warning)
        else -> ContextCompat.getColor(context, R.color.civic_warning)
    }

    fun priorityColor(context: Context, priority: String): Int = when (priority) {
        "EMERGENCY", "HIGH" -> ContextCompat.getColor(context, R.color.civic_danger)
        "MEDIUM" -> ContextCompat.getColor(context, R.color.civic_warning)
        else -> ContextCompat.getColor(context, R.color.civic_success)
    }

    fun shortDate(isoDate: String?): String {
        if (isoDate.isNullOrBlank()) return "Pending"
        return if (isoDate.length >= 10) isoDate.substring(0, 10) else isoDate
    }

    fun toast(context: Context, message: String) {
        Toast.makeText(context, message, Toast.LENGTH_SHORT).show()
    }
}
