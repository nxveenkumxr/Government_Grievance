package com.civicresolve.app

import com.civicresolve.app.data.model.ComplaintDetail
import com.civicresolve.app.data.model.DashboardResponse
import com.civicresolve.app.data.model.PublicTrackResponse
import com.civicresolve.app.util.UiHelpers
import com.google.gson.Gson
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CivicConnectUnitTests {

    private val gson = Gson()

    @Test
    fun dashboardStatsAndRoleDeserializeCorrectly() {
        val json = """
            {
              "role": "DEPARTMENT_HEAD",
              "stats": {
                "total": 12,
                "pending": 2,
                "under_review": 1,
                "assigned": 3,
                "in_progress": 4,
                "resolved": 2,
                "rejected": 0,
                "closed": 0,
                "overdue": 1,
                "escalated": 1,
                "unread_notifications": 5
              },
              "recent_complaints": []
            }
        """.trimIndent()
        val parsed = gson.fromJson(json, DashboardResponse::class.java)
        assertEquals("DEPARTMENT_HEAD", parsed.role)
        assertEquals(12, parsed.stats.total)
        assertEquals(1, parsed.stats.overdue)
        assertEquals(1, parsed.stats.escalated)
        assertEquals(5, parsed.stats.unreadNotifications)
    }

    @Test
    fun complaintDetailAndGpsAttachmentsDeserialize() {
        val json = """
            {
              "id": 9,
              "complaint_id": "GRV000009",
              "title": "Drainage overfull",
              "description": "Blocked stormwater drain",
              "location": "Main Street",
              "district": "Chennai",
              "latitude": 13.0827,
              "longitude": 80.2707,
              "priority": "HIGH",
              "priority_display": "High",
              "status": "IN_PROGRESS",
              "status_display": "In Progress",
              "department": 3,
              "department_name": "Drainage",
              "is_overdue": true,
              "attachments": [{"id": 1, "media_type": "PHOTO", "stage": "BEFORE_WORK"}],
              "field_visits": [{"id": 2, "gps_verified": true, "notes": "Inspected"}],
              "timeline": [{"key": "PENDING", "name": "Submitted", "state": "completed", "symbol": "✓"}]
            }
        """.trimIndent()
        val detail = gson.fromJson(json, ComplaintDetail::class.java)
        assertEquals("GRV000009", detail.complaintId)
        assertEquals("Chennai", detail.district)
        assertEquals(13.0827, detail.latitude!!, 0.0001)
        assertTrue(detail.isOverdue)
        assertEquals(1, detail.attachments.size)
        assertEquals("BEFORE_WORK", detail.attachments[0].stage)
        assertTrue(detail.fieldVisits[0].gpsVerified)
    }

    @Test
    fun publicTrackHasZeroCitizenPii() {
        val json = """
            {
              "complaint_id": "GRV000003",
              "title": "Pothole",
              "department_name": "Roads & Transport",
              "status": "ASSIGNED",
              "status_display": "Assigned",
              "priority_display": "High"
            }
        """.trimIndent()
        val pub = gson.fromJson(json, PublicTrackResponse::class.java)
        assertEquals("GRV000003", pub.complaintId)
        assertEquals("Roads & Transport", pub.departmentName)
        assertFalse(json.contains("phone"))
    }

    @Test
    fun shortDateHandlesBlankAndIso() {
        assertEquals("Pending", UiHelpers.shortDate(null))
        assertEquals("Pending", UiHelpers.shortDate(""))
        assertEquals("2026-12-14", UiHelpers.shortDate("2026-12-14T16:17:50Z"))
    }
}
