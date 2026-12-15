package com.civicresolve.app.data.model

import com.google.gson.Gson
import com.google.gson.annotations.SerializedName

data class LoginRequest(
    val username: String,
    val password: String
)

data class RegisterRequest(
    @SerializedName("first_name") val firstName: String,
    @SerializedName("last_name") val lastName: String,
    val username: String,
    val email: String,
    val phone: String,
    val password: String,
    @SerializedName("password_confirm") val passwordConfirm: String
)

data class ForgotPasswordRequest(val identifier: String)

data class ResetPasswordRequest(
    val identifier: String,
    val otp: String,
    @SerializedName("new_password") val newPassword: String,
    @SerializedName("confirm_password") val confirmPassword: String
)

data class VerifyOtpRequest(val otp: String)

data class RefreshRequest(val refresh: String)
data class RefreshResponse(val access: String)

data class AuthResponse(
    val success: Boolean = true,
    val message: String? = null,
    val access: String,
    val refresh: String,
    val user: UserSummary
)

data class UserSummary(
    val id: Int,
    val username: String,
    @SerializedName("first_name") val firstName: String? = null,
    @SerializedName("last_name") val lastName: String? = null,
    @SerializedName("full_name") val fullName: String? = null,
    val email: String? = null,
    val phone: String? = null,
    val role: String = "CITIZEN",
    @SerializedName("role_display") val roleDisplay: String? = null,
    val department: Int? = null,
    @SerializedName("department_name") val departmentName: String? = null,
    @SerializedName("is_active") val isActive: Boolean = true,
    @SerializedName("photo_url") val photoUrl: String? = null,
    @SerializedName("address_line") val addressLine: String? = null,
    val district: String? = null,
    val taluk: String? = null,
    @SerializedName("village_town") val villageTown: String? = null,
    val pincode: String? = null,
    @SerializedName("preferred_language") val preferredLanguage: String? = null,
    @SerializedName("badge_number") val badgeNumber: String? = null,
    val designation: String? = null,
    @SerializedName("is_verified") val isVerified: Boolean = false,
    @SerializedName("assigned_total") val assignedTotal: Int? = null,
    @SerializedName("resolved_total") val resolvedTotal: Int? = null,
    @SerializedName("active_total") val activeTotal: Int? = null,
    @SerializedName("overdue_total") val overdueTotal: Int? = null
)

data class ProfileUpdateRequest(
    @SerializedName("first_name") val firstName: String,
    @SerializedName("last_name") val lastName: String,
    val email: String,
    val phone: String,
    @SerializedName("address_line") val addressLine: String = "",
    val district: String = "",
    val taluk: String = "",
    @SerializedName("village_town") val villageTown: String = "",
    val pincode: String = "",
    @SerializedName("preferred_language") val preferredLanguage: String = "en",
    @SerializedName("badge_number") val badgeNumber: String = "",
    val designation: String = ""
)

data class ProfileResponse(
    val success: Boolean = true,
    val message: String? = null,
    val user: UserSummary
)

data class ChangePasswordRequest(
    @SerializedName("old_password") val oldPassword: String,
    @SerializedName("new_password") val newPassword: String,
    @SerializedName("confirm_password") val confirmPassword: String
)

data class ApiMessageResponse(
    val success: Boolean = true,
    val message: String? = null
)

data class AdminCreateUserRequest(
    val username: String,
    @SerializedName("first_name") val firstName: String,
    @SerializedName("last_name") val lastName: String,
    val email: String,
    val phone: String,
    val role: String,
    val department: Int?,
    @SerializedName("is_active") val isActive: Boolean = true,
    val password: String
)

data class AdminUserUpdateRequest(
    val role: String,
    val department: Int?,
    @SerializedName("is_active") val isActive: Boolean
)

data class CreateDepartmentRequest(
    @SerializedName("department_name") val departmentName: String,
    val description: String = "",
    @SerializedName("is_active") val isActive: Boolean = true
)

data class CreateCategoryRequest(
    val department: Int,
    val name: String,
    val description: String = "",
    @SerializedName("is_active") val isActive: Boolean = true
)

data class CreateSubcategoryRequest(
    val category: Int,
    val name: String,
    val description: String = "",
    @SerializedName("routed_department") val routedDepartment: Int? = null,
    @SerializedName("is_active") val isActive: Boolean = true
)

data class SLAPolicyDto(
    val id: Int = 0,
    val department: Int,
    @SerializedName("department_name") val departmentName: String? = null,
    val priority: String,
    @SerializedName("resolution_hours") val resolutionHours: Int,
    @SerializedName("escalation_hours") val escalationHours: Int,
    @SerializedName("is_active") val isActive: Boolean = true
)

data class AnnouncementDto(
    val id: Int = 0,
    val title: String,
    val body: String,
    @SerializedName("target_role") val targetRole: String = "ALL",
    @SerializedName("is_active") val isActive: Boolean = true,
    @SerializedName("created_at") val createdAt: String? = null
)

data class HelpFAQDto(
    val id: Int = 0,
    val question: String,
    val answer: String,
    @SerializedName("question_ta") val questionTa: String? = null,
    @SerializedName("answer_ta") val answerTa: String? = null
)

data class AuditLogItem(
    val id: Int,
    @SerializedName("actor_name") val actorName: String? = null,
    val action: String,
    @SerializedName("target_type") val targetType: String? = null,
    @SerializedName("target_id") val targetId: String? = null,
    val detail: String? = null,
    @SerializedName("created_at") val createdAt: String? = null
)

data class SystemHealthResponse(
    val status: String,
    @SerializedName("channels_enabled") val channelsEnabled: Boolean = false,
    @SerializedName("fcm_configured") val fcmConfigured: Boolean = false,
    val counts: Map<String, Int> = emptyMap()
)

data class DepartmentBreakdownItem(
    val id: Int,
    val name: String,
    val total: Int,
    val resolved: Int
)

data class ReportsSummaryResponse(
    val total: Int = 0,
    @SerializedName("by_status") val byStatus: Map<String, Int> = emptyMap(),
    @SerializedName("by_priority") val byPriority: Map<String, Int> = emptyMap(),
    @SerializedName("average_rating") val averageRating: Double? = null,
    @SerializedName("department_breakdown") val departmentBreakdown: List<DepartmentBreakdownItem> = emptyList()
)

data class DepartmentDto(
    val id: Int,
    @SerializedName("department_name") val departmentName: String,
    val description: String? = null,
    @SerializedName("is_active") val isActive: Boolean = true,
    @SerializedName("category_count") val categoryCount: Int = 0
) {
    override fun toString(): String = departmentName
}

data class CategoryDto(
    val id: Int,
    val department: Int,
    @SerializedName("department_name") val departmentName: String? = null,
    val name: String,
    val description: String? = null,
    @SerializedName("is_active") val isActive: Boolean = true
) {
    override fun toString(): String = name
}

data class SubcategoryDto(
    val id: Int,
    val category: Int,
    @SerializedName("category_name") val categoryName: String? = null,
    val name: String,
    @SerializedName("routed_department") val routedDepartment: Int? = null,
    @SerializedName("routed_department_name") val routedDepartmentName: String? = null
) {
    override fun toString(): String = name
}

data class PaginatedResponse<T>(
    val count: Int = 0,
    val next: String? = null,
    val previous: String? = null,
    val results: List<T> = emptyList()
)

data class ComplaintItem(
    val id: Int,
    @SerializedName("complaint_id") val complaintId: String,
    val title: String,
    val location: String,
    val district: String? = null,
    val latitude: Double? = null,
    val longitude: Double? = null,
    val priority: String,
    @SerializedName("priority_display") val priorityDisplay: String,
    val status: String,
    @SerializedName("status_display") val statusDisplay: String,
    val department: Int,
    @SerializedName("department_name") val departmentName: String,
    val category: Int? = null,
    @SerializedName("category_name") val categoryName: String? = null,
    @SerializedName("citizen_name") val citizenName: String? = null,
    @SerializedName("assigned_officer") val assignedOfficer: Int? = null,
    @SerializedName("assigned_officer_name") val assignedOfficerName: String? = null,
    @SerializedName("image_url") val imageUrl: String? = null,
    @SerializedName("due_at") val dueAt: String? = null,
    @SerializedName("is_overdue") val isOverdue: Boolean = false,
    @SerializedName("created_at") val createdAt: String? = null
)

data class TimelineStep(
    val key: String,
    val name: String,
    val date: String? = null,
    val state: String,
    val symbol: String
)

data class ComplaintHistoryItem(
    val id: Int,
    val status: String,
    @SerializedName("status_display") val statusDisplay: String,
    @SerializedName("changed_by_name") val changedByName: String? = null,
    @SerializedName("changed_at") val changedAt: String? = null,
    val remarks: String? = null
)

data class AttachmentItem(
    val id: Int,
    @SerializedName("file_url") val fileUrl: String? = null,
    @SerializedName("media_type") val mediaType: String = "PHOTO",
    val stage: String = "EVIDENCE",
    @SerializedName("uploaded_by_name") val uploadedByName: String? = null,
    val latitude: Double? = null,
    val longitude: Double? = null,
    val caption: String? = null,
    @SerializedName("created_at") val createdAt: String? = null
)

data class FieldVisitItem(
    val id: Int,
    val complaint: Int = 0,
    @SerializedName("complaint_code") val complaintCode: String? = null,
    @SerializedName("officer_name") val officerName: String? = null,
    @SerializedName("check_in_at") val checkInAt: String? = null,
    @SerializedName("check_in_lat") val checkInLat: Double? = null,
    @SerializedName("check_in_lng") val checkInLng: Double? = null,
    @SerializedName("check_out_at") val checkOutAt: String? = null,
    @SerializedName("gps_verified") val gpsVerified: Boolean = false,
    val notes: String? = null
)

data class AssignmentItem(
    val id: Int,
    val officer: Int,
    @SerializedName("officer_name") val officerName: String? = null,
    val status: String,
    val reason: String? = null,
    @SerializedName("created_at") val createdAt: String? = null
)

data class ComplaintDetail(
    val id: Int,
    @SerializedName("complaint_id") val complaintId: String,
    val title: String,
    val description: String,
    val location: String,
    val district: String? = null,
    val taluk: String? = null,
    @SerializedName("village_town") val villageTown: String? = null,
    val latitude: Double? = null,
    val longitude: Double? = null,
    @SerializedName("contact_phone") val contactPhone: String? = null,
    val priority: String,
    @SerializedName("priority_display") val priorityDisplay: String,
    val status: String,
    @SerializedName("status_display") val statusDisplay: String,
    val department: Int = 0,
    @SerializedName("department_name") val departmentName: String,
    val category: Int? = null,
    @SerializedName("category_name") val categoryName: String? = null,
    val subcategory: Int? = null,
    @SerializedName("subcategory_name") val subcategoryName: String? = null,
    val citizen: UserSummary? = null,
    @SerializedName("citizen_name") val citizenName: String? = null,
    @SerializedName("assigned_officer") val assignedOfficer: Int? = null,
    @SerializedName("assigned_officer_name") val assignedOfficerName: String? = null,
    @SerializedName("image_url") val imageUrl: String? = null,
    @SerializedName("resolved_image_url") val resolvedImageUrl: String? = null,
    @SerializedName("resolution_remarks") val resolutionRemarks: String? = null,
    @SerializedName("feedback_rating") val feedbackRating: Int? = null,
    @SerializedName("feedback_comment") val feedbackComment: String? = null,
    @SerializedName("due_at") val dueAt: String? = null,
    @SerializedName("is_overdue") val isOverdue: Boolean = false,
    @SerializedName("duplicate_of_code") val duplicateOfCode: String? = null,
    @SerializedName("created_at") val createdAt: String? = null,
    @SerializedName("resolved_at") val resolvedAt: String? = null,
    val attachments: List<AttachmentItem> = emptyList(),
    @SerializedName("field_visits") val fieldVisits: List<FieldVisitItem> = emptyList(),
    val assignments: List<AssignmentItem> = emptyList(),
    val history: List<ComplaintHistoryItem> = emptyList(),
    val timeline: List<TimelineStep> = emptyList()
)

data class SimilarComplaintItem(
    @SerializedName("complaint_id") val complaintId: String,
    val title: String,
    val location: String,
    val status: String
)

data class ComplaintMutationResponse(
    val success: Boolean = true,
    val message: String? = null,
    @SerializedName("duplicate_prevented") val duplicatePrevented: Boolean = false,
    @SerializedName("similar_complaints") val similarComplaints: List<SimilarComplaintItem> = emptyList(),
    val complaint: ComplaintDetail
)

data class AssignOfficerRequest(
    @SerializedName("assigned_officer") val assignedOfficer: Int,
    val priority: String? = null,
    @SerializedName("due_hours") val dueHours: Int? = null
)

data class RespondAssignmentRequest(val decision: String, val reason: String = "")
data class ReviewResolutionRequest(val decision: String, val reason: String = "")
data class ReopenComplaintRequest(val reason: String = "")
data class LinkDuplicateRequest(@SerializedName("primary_complaint_id") val primaryComplaintId: String)
data class EscalateRequest(val reason: String = "")

data class FieldVisitRequest(
    val action: String,
    val latitude: Double? = null,
    val longitude: Double? = null,
    val notes: String = ""
)

data class FieldVisitResponse(
    val success: Boolean = true,
    val visit: FieldVisitItem
)

data class AttachmentMutationResponse(
    val success: Boolean = true,
    val attachment: AttachmentItem
)

data class EscalationSummaryResponse(
    val success: Boolean = true,
    @SerializedName("escalated_count") val escalatedCount: Int = 0
)

data class DeviceTokenRequest(
    val token: String,
    val platform: String = "ANDROID",
    @SerializedName("device_name") val deviceName: String = ""
)

data class PublicTrackResponse(
    @SerializedName("complaint_id") val complaintId: String,
    val title: String,
    @SerializedName("department_name") val departmentName: String,
    @SerializedName("category_name") val categoryName: String? = null,
    val status: String,
    @SerializedName("status_display") val statusDisplay: String,
    @SerializedName("priority_display") val priorityDisplay: String,
    @SerializedName("created_at") val createdAt: String? = null,
    val timeline: List<TimelineStep> = emptyList()
)

data class PublicPortalResponse(
    val stats: Map<String, Int> = emptyMap(),
    val departments: List<DepartmentBreakdownItem> = emptyList(),
    val announcements: List<AnnouncementDto> = emptyList(),
    val faqs: List<HelpFAQDto> = emptyList()
)

data class FeedbackRequest(
    @SerializedName("feedback_rating") val feedbackRating: Int,
    @SerializedName("feedback_comment") val feedbackComment: String
)

data class NotificationItem(
    val id: Int,
    val complaint: Int? = null,
    @SerializedName("complaint_code") val complaintCode: String? = null,
    val message: String,
    @SerializedName("is_read") val isRead: Boolean,
    @SerializedName("created_at") val createdAt: String? = null
)

data class NotificationListResponse(
    val count: Int = 0,
    @SerializedName("unread_count") val unreadCount: Int = 0,
    val results: List<NotificationItem> = emptyList()
)

data class DashboardStats(
    val total: Int = 0,
    val pending: Int = 0,
    @SerializedName("under_review") val underReview: Int = 0,
    val assigned: Int = 0,
    @SerializedName("in_progress") val inProgress: Int = 0,
    val resolved: Int = 0,
    val rejected: Int = 0,
    val closed: Int = 0,
    val overdue: Int = 0,
    val escalated: Int = 0,
    @SerializedName("unread_notifications") val unreadNotifications: Int = 0
)

data class DashboardResponse(
    val role: String,
    val stats: DashboardStats,
    @SerializedName("recent_complaints") val recentComplaints: List<ComplaintItem> = emptyList(),
    @SerializedName("total_users") val totalUsers: Int? = null,
    @SerializedName("total_departments") val totalDepartments: Int? = null,
    @SerializedName("officer_count") val officerCount: Int? = null
)

data class ApiErrorBody(
    val success: Boolean? = null,
    val message: String? = null,
    val detail: String? = null
)

object ApiErrorParser {
    private val gson = Gson()
    fun parse(rawJson: String?, fallback: String = "Request failed"): String {
        if (rawJson.isNullOrBlank()) return fallback
        return try {
            val err = gson.fromJson(rawJson, ApiErrorBody::class.java)
            err?.message ?: err?.detail ?: fallback
        } catch (_: Exception) {
            fallback
        }
    }
}
