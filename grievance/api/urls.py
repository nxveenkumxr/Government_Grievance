from django.urls import include, path
from django.views.generic import TemplateView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .schema import OpenAPISchemaView

from .views_auth import (
    AdminUserViewSet,
    AnnouncementViewSet,
    ChangePasswordAPIView,
    ComplaintCategoryViewSet,
    ComplaintSubcategoryViewSet,
    CustomCategoryCreateAPIView,
    DepartmentViewSet,
    DeviceRegisterAPIView,
    DeviceUnregisterAPIView,
    ForgotPasswordAPIView,
    HelpFAQViewSet,
    LoginAPIView,
    OfficerListAPIView,
    ProfileAPIView,
    RegisterAPIView,
    RequestAccountOTPAPIView,
    ResetPasswordAPIView,
    SLAPolicyViewSet,
    SystemAuditLogListAPIView,
    SystemHealthAPIView,
    PublicHealthAPIView,
    VerifyAccountOTPAPIView,
)
from .views_complaints import (
    AssignOfficerAPIView,
    ComplaintAttachmentAPIView,
    ComplaintDetailAPIView,
    ComplaintListCreateAPIView,
    ComplaintPdfAPIView,
    ComplaintTrackAPIView,
    DashboardAPIView,
    EscalateOverdueAPIView,
    FieldVisitAPIView,
    LinkDuplicateAPIView,
    NotificationListAPIView,
    PublicPortalDataAPIView,
    PublicTrackAPIView,
    ReopenComplaintAPIView,
    ReportsExportCsvAPIView,
    ReportsExportPdfAPIView,
    ReportsSummaryAPIView,
    RespondAssignmentAPIView,
    ReviewResolutionAPIView,
    SubmitFeedbackAPIView,
    UpdateComplaintStatusAPIView,
    mark_all_notifications_read_api,
    mark_notification_read_api,
)

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="api-departments")
router.register("categories", ComplaintCategoryViewSet, basename="api-categories")
router.register("subcategories", ComplaintSubcategoryViewSet, basename="api-subcategories")
router.register("sla-policies", SLAPolicyViewSet, basename="api-sla-policies")
router.register("users", AdminUserViewSet, basename="api-users")
router.register("announcements", AnnouncementViewSet, basename="api-announcements")
router.register("faqs", HelpFAQViewSet, basename="api-faqs")

urlpatterns = [
    # Authentication & Profile
    path("auth/register/", RegisterAPIView.as_view(), name="api-register"),
    path("auth/login/", LoginAPIView.as_view(), name="api-login"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="api-token-refresh"),
    path("auth/profile/", ProfileAPIView.as_view(), name="api-profile"),
    path("auth/change-password/", ChangePasswordAPIView.as_view(), name="api-change-password"),
    path("auth/forgot-password/", ForgotPasswordAPIView.as_view(), name="api-forgot-password"),
    path("auth/reset-password/", ResetPasswordAPIView.as_view(), name="api-reset-password"),
    path("auth/otp/request/", RequestAccountOTPAPIView.as_view(), name="api-otp-request"),
    path("auth/otp/verify/", VerifyAccountOTPAPIView.as_view(), name="api-otp-verify"),

    # Public Transparency Portal (Zero PII)
    path("public/track/<str:complaint_id>/", PublicTrackAPIView.as_view(), name="api-public-track"),
    path("public/portal/", PublicPortalDataAPIView.as_view(), name="api-public-portal"),

    # Officers & Metadata Routers
    path("officers/", OfficerListAPIView.as_view(), name="api-officers"),
    path("categories/custom/", CustomCategoryCreateAPIView.as_view(), name="api-custom-category"),
    path("", include(router.urls)),

    # Complaints & Workflow
    path("complaints/", ComplaintListCreateAPIView.as_view(), name="api-complaints"),
    path("complaints/<str:complaint_id>/", ComplaintDetailAPIView.as_view(), name="api-complaint-detail"),
    path("complaints/<str:complaint_id>/pdf/", ComplaintPdfAPIView.as_view(), name="api-complaint-pdf"),
    path("complaints/<str:complaint_id>/track/", ComplaintTrackAPIView.as_view(), name="api-complaint-track"),
    path("complaints/<str:complaint_id>/attachments/", ComplaintAttachmentAPIView.as_view(), name="api-complaint-attachments"),
    path("complaints/<str:complaint_id>/assign/", AssignOfficerAPIView.as_view(), name="api-complaint-assign"),
    path("complaints/<str:complaint_id>/respond-assignment/", RespondAssignmentAPIView.as_view(), name="api-complaint-respond-assignment"),
    path("complaints/<str:complaint_id>/status/", UpdateComplaintStatusAPIView.as_view(), name="api-complaint-status"),
    path("complaints/<str:complaint_id>/review-resolution/", ReviewResolutionAPIView.as_view(), name="api-complaint-review-resolution"),
    path("complaints/<str:complaint_id>/field-visits/", FieldVisitAPIView.as_view(), name="api-complaint-field-visits"),
    path("complaints/<str:complaint_id>/link-duplicate/", LinkDuplicateAPIView.as_view(), name="api-complaint-link-duplicate"),
    path("complaints/<str:complaint_id>/escalate/", EscalateOverdueAPIView.as_view(), name="api-complaint-escalate"),
    path("complaints/<str:complaint_id>/feedback/", SubmitFeedbackAPIView.as_view(), name="api-complaint-feedback"),
    path("complaints/<str:complaint_id>/reopen/", ReopenComplaintAPIView.as_view(), name="api-complaint-reopen"),

    # Field Visits & SLA
    path("field-visits/", FieldVisitAPIView.as_view(), name="api-field-visits"),
    path("sla/check-escalations/", EscalateOverdueAPIView.as_view(), name="api-sla-escalate"),

    # Push Device Tokens & Admin Telemetry
    path("devices/register/", DeviceRegisterAPIView.as_view(), name="api-device-register"),
    path("devices/unregister/", DeviceUnregisterAPIView.as_view(), name="api-device-unregister"),
    path("audit-logs/", SystemAuditLogListAPIView.as_view(), name="api-audit-logs"),
    path("health/", PublicHealthAPIView.as_view(), name="api-health"),
    path("system-health/", SystemHealthAPIView.as_view(), name="api-system-health"),

    # Notifications
    path("notifications/", NotificationListAPIView.as_view(), name="api-notifications"),
    path("notifications/mark-all-read/", mark_all_notifications_read_api, name="api-notifications-mark-all"),
    path("notifications/<int:pk>/read/", mark_notification_read_api, name="api-notification-read"),

    # Dashboard & Analytics
    path("dashboard/", DashboardAPIView.as_view(), name="api-dashboard"),
    path("reports/summary/", ReportsSummaryAPIView.as_view(), name="api-reports-summary"),
    path("reports/export-csv/", ReportsExportCsvAPIView.as_view(), name="api-reports-export-csv"),
    path("reports/export-pdf/", ReportsExportPdfAPIView.as_view(), name="api-reports-export-pdf"),

    # OpenAPI Schema & Interactive Swagger Documentation
    path("schema/", OpenAPISchemaView.as_view(), name="api-schema"),
    path(
        "docs/",
        TemplateView.as_view(template_name="api/swagger_ui.html"),
        name="api-docs",
    ),
]
