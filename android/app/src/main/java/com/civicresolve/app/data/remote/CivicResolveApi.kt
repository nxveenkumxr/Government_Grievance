package com.civicresolve.app.data.remote

import com.civicresolve.app.data.model.*
import okhttp3.MultipartBody
import okhttp3.RequestBody
import okhttp3.ResponseBody
import retrofit2.Response
import retrofit2.http.*

interface CivicResolveApi {

    @POST("auth/login/")
    suspend fun login(@Body body: LoginRequest): Response<AuthResponse>

    @POST("auth/register/")
    suspend fun register(@Body body: RegisterRequest): Response<AuthResponse>

    @POST("auth/token/refresh/")
    fun refreshTokenSync(@Body body: RefreshRequest): retrofit2.Call<RefreshResponse>

    @POST("auth/forgot-password/")
    suspend fun forgotPassword(@Body body: ForgotPasswordRequest): Response<ApiMessageResponse>

    @POST("auth/reset-password/")
    suspend fun resetPassword(@Body body: ResetPasswordRequest): Response<ApiMessageResponse>

    @POST("auth/otp/request/")
    suspend fun requestOtp(): Response<ApiMessageResponse>

    @POST("auth/otp/verify/")
    suspend fun verifyOtp(@Body body: VerifyOtpRequest): Response<ProfileResponse>

    @GET("auth/profile/")
    suspend fun getProfile(): Response<UserSummary>

    @PATCH("auth/profile/")
    suspend fun updateProfile(@Body body: ProfileUpdateRequest): Response<ProfileResponse>

    @Multipart
    @PATCH("auth/profile/")
    suspend fun updateProfilePhoto(@Part photo: MultipartBody.Part): Response<ProfileResponse>

    @POST("auth/change-password/")
    suspend fun changePassword(@Body body: ChangePasswordRequest): Response<ApiMessageResponse>

    // Public Transparency Portal
    @GET("public/track/{complaintId}/")
    suspend fun publicTrack(@Path("complaintId") complaintId: String): Response<PublicTrackResponse>

    @GET("public/portal/")
    suspend fun getPublicPortal(): Response<PublicPortalResponse>

    // Metadata & Configuration
    @GET("departments/")
    suspend fun getDepartments(@Query("include_inactive") includeInactive: Int? = null): Response<List<DepartmentDto>>

    @POST("departments/")
    suspend fun createDepartment(@Body body: CreateDepartmentRequest): Response<DepartmentDto>

    @PATCH("departments/{id}/")
    suspend fun updateDepartment(@Path("id") id: Int, @Body body: CreateDepartmentRequest): Response<DepartmentDto>

    @DELETE("departments/{id}/")
    suspend fun deleteDepartment(@Path("id") id: Int): Response<Unit>

    @GET("categories/")
    suspend fun getCategories(
        @Query("department") departmentId: Int? = null,
        @Query("include_inactive") includeInactive: Int? = null
    ): Response<List<CategoryDto>>

    @POST("categories/")
    suspend fun createCategory(@Body body: CreateCategoryRequest): Response<CategoryDto>

    @POST("categories/custom/")
    suspend fun createCustomCategory(@Body body: CreateCategoryRequest): Response<CategoryDto>

    @PATCH("categories/{id}/")
    suspend fun updateCategory(@Path("id") id: Int, @Body body: CreateCategoryRequest): Response<CategoryDto>

    @DELETE("categories/{id}/")
    suspend fun deleteCategory(@Path("id") id: Int): Response<Unit>

    @GET("subcategories/")
    suspend fun getSubcategories(@Query("category") categoryId: Int? = null): Response<List<SubcategoryDto>>

    @POST("subcategories/")
    suspend fun createSubcategory(@Body body: CreateSubcategoryRequest): Response<SubcategoryDto>

    @GET("sla-policies/")
    suspend fun getSlaPolicies(): Response<List<SLAPolicyDto>>

    @POST("sla-policies/")
    suspend fun createSlaPolicy(@Body body: SLAPolicyDto): Response<SLAPolicyDto>

    @GET("announcements/")
    suspend fun getAnnouncements(): Response<List<AnnouncementDto>>

    @POST("announcements/")
    suspend fun createAnnouncement(@Body body: AnnouncementDto): Response<AnnouncementDto>

    @GET("faqs/")
    suspend fun getFaqs(): Response<List<HelpFAQDto>>

    @POST("faqs/")
    suspend fun createFaq(@Body body: HelpFAQDto): Response<HelpFAQDto>

    // Staff & Users
    @GET("officers/")
    suspend fun getOfficers(@Query("department") departmentId: Int? = null): Response<List<UserSummary>>

    @GET("users/")
    suspend fun getUsers(
        @Query("search") search: String? = null,
        @Query("role") role: String? = null,
        @Query("page") page: Int = 1
    ): Response<PaginatedResponse<UserSummary>>

    @POST("users/")
    suspend fun createUser(@Body body: AdminCreateUserRequest): Response<UserSummary>

    @PATCH("users/{id}/")
    suspend fun updateUserRole(@Path("id") userId: Int, @Body body: AdminUserUpdateRequest): Response<UserSummary>

    @DELETE("users/{id}/")
    suspend fun deleteUser(@Path("id") userId: Int): Response<Unit>

    @GET("audit-logs/")
    suspend fun getAuditLogs(@Query("page") page: Int = 1): Response<PaginatedResponse<AuditLogItem>>

    @GET("system-health/")
    suspend fun getSystemHealth(): Response<SystemHealthResponse>

    // Reports & Dashboard
    @GET("dashboard/")
    suspend fun getDashboard(): Response<DashboardResponse>

    @GET("reports/summary/")
    suspend fun getReportsSummary(): Response<ReportsSummaryResponse>

    @Streaming
    @GET("reports/export-csv/")
    suspend fun exportReportsCsv(): Response<ResponseBody>

    @Streaming
    @GET("reports/export-pdf/")
    suspend fun exportReportsPdf(): Response<ResponseBody>

    // Complaints & Workflow
    @GET("complaints/")
    suspend fun getComplaints(
        @Query("q") query: String? = null,
        @Query("status") status: String? = null,
        @Query("priority") priority: String? = null,
        @Query("department") department: Int? = null,
        @Query("district") district: String? = null,
        @Query("overdue") overdue: Int? = null,
        @Query("ordering") ordering: String? = null,
        @Query("mine") mine: Int? = null,
        @Query("page") page: Int = 1
    ): Response<PaginatedResponse<ComplaintItem>>

    @Multipart
    @POST("complaints/")
    suspend fun createComplaint(
        @Part("department") department: RequestBody,
        @Part("category") category: RequestBody?,
        @Part("subcategory") subcategory: RequestBody?,
        @Part("title") title: RequestBody,
        @Part("location") location: RequestBody,
        @Part("district") district: RequestBody?,
        @Part("taluk") taluk: RequestBody?,
        @Part("village_town") villageTown: RequestBody?,
        @Part("latitude") latitude: RequestBody?,
        @Part("longitude") longitude: RequestBody?,
        @Part("contact_phone") contactPhone: RequestBody?,
        @Part("description") description: RequestBody,
        @Part("priority") priority: RequestBody,
        @Part("client_uuid") clientUuid: RequestBody?,
        @Part image: MultipartBody.Part?,
        @Part attachments: List<MultipartBody.Part> = emptyList()
    ): Response<ComplaintMutationResponse>

    @Multipart
    @PATCH("complaints/{complaintId}/")
    suspend fun updateComplaint(
        @Path("complaintId") complaintId: String,
        @Part("department") department: RequestBody,
        @Part("category") category: RequestBody?,
        @Part("title") title: RequestBody,
        @Part("location") location: RequestBody,
        @Part("contact_phone") contactPhone: RequestBody?,
        @Part("description") description: RequestBody,
        @Part("priority") priority: RequestBody,
        @Part image: MultipartBody.Part?
    ): Response<ComplaintMutationResponse>

    @GET("complaints/{complaintId}/")
    suspend fun getComplaintDetail(@Path("complaintId") complaintId: String): Response<ComplaintDetail>

    @Streaming
    @GET("complaints/{complaintId}/pdf/")
    suspend fun downloadComplaintPdf(@Path("complaintId") complaintId: String): Response<ResponseBody>

    @Multipart
    @POST("complaints/{complaintId}/attachments/")
    suspend fun uploadComplaintAttachment(
        @Path("complaintId") complaintId: String,
        @Part("stage") stage: RequestBody,
        @Part("caption") caption: RequestBody?,
        @Part("latitude") latitude: RequestBody?,
        @Part("longitude") longitude: RequestBody?,
        @Part file: MultipartBody.Part
    ): Response<AttachmentMutationResponse>

    @POST("complaints/{complaintId}/assign/")
    suspend fun assignOfficer(
        @Path("complaintId") complaintId: String,
        @Body body: AssignOfficerRequest
    ): Response<ComplaintMutationResponse>

    @POST("complaints/{complaintId}/respond-assignment/")
    suspend fun respondAssignment(
        @Path("complaintId") complaintId: String,
        @Body body: RespondAssignmentRequest
    ): Response<ComplaintMutationResponse>

    @Multipart
    @PATCH("complaints/{complaintId}/status/")
    suspend fun updateComplaintStatus(
        @Path("complaintId") complaintId: String,
        @Part("status") status: RequestBody,
        @Part("resolution_remarks") resolutionRemarks: RequestBody,
        @Part resolvedImage: MultipartBody.Part?
    ): Response<ComplaintMutationResponse>

    @POST("complaints/{complaintId}/review-resolution/")
    suspend fun reviewResolution(
        @Path("complaintId") complaintId: String,
        @Body body: ReviewResolutionRequest
    ): Response<ComplaintMutationResponse>

    @POST("complaints/{complaintId}/link-duplicate/")
    suspend fun linkDuplicate(
        @Path("complaintId") complaintId: String,
        @Body body: LinkDuplicateRequest
    ): Response<ComplaintMutationResponse>

    @POST("complaints/{complaintId}/escalate/")
    suspend fun escalateComplaint(
        @Path("complaintId") complaintId: String,
        @Body body: EscalateRequest
    ): Response<ComplaintMutationResponse>

    @POST("complaints/{complaintId}/feedback/")
    suspend fun submitFeedback(
        @Path("complaintId") complaintId: String,
        @Body body: FeedbackRequest
    ): Response<ComplaintMutationResponse>

    @POST("complaints/{complaintId}/reopen/")
    suspend fun reopenComplaint(
        @Path("complaintId") complaintId: String,
        @Body body: ReopenComplaintRequest
    ): Response<ComplaintMutationResponse>

    // Field Visits & SLA Checks
    @GET("field-visits/")
    suspend fun getFieldVisits(): Response<List<FieldVisitItem>>

    @POST("complaints/{complaintId}/field-visits/")
    suspend fun recordFieldVisit(
        @Path("complaintId") complaintId: String,
        @Body body: FieldVisitRequest
    ): Response<FieldVisitResponse>

    @POST("sla/check-escalations/")
    suspend fun checkSlaEscalations(): Response<EscalationSummaryResponse>

    // Notifications & FCM Device Registration
    @GET("notifications/")
    suspend fun getNotifications(@Query("page") page: Int = 1): Response<NotificationListResponse>

    @POST("notifications/{id}/read/")
    suspend fun markNotificationRead(@Path("id") id: Int): Response<ApiMessageResponse>

    @POST("notifications/mark-all-read/")
    suspend fun markAllNotificationsRead(): Response<ApiMessageResponse>

    @POST("devices/register/")
    suspend fun registerDeviceToken(@Body body: DeviceTokenRequest): Response<ApiMessageResponse>

    @POST("devices/unregister/")
    suspend fun unregisterDeviceToken(@Body body: DeviceTokenRequest): Response<ApiMessageResponse>
}
