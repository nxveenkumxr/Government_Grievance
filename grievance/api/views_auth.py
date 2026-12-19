import hashlib
import os
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import connection
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics, status, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import PasswordResetOTP
from citizens.models import CitizenProfile
from departments.models import ComplaintCategory, ComplaintSubcategory, Department, SLAPolicy
from notifications.models import DeviceToken
from notifications.realtime import broadcast_realtime_event
from officers.models import OfficerProfile
from reports.models import Announcement, HelpFAQ, SystemAuditLog
from .permissions import IsAdminRole, IsSupervisorRole
from .serializers import (
    AdminCreateUserSerializer,
    AdminUserUpdateSerializer,
    AnnouncementSerializer,
    ChangePasswordSerializer,
    ComplaintCategorySerializer,
    ComplaintSubcategorySerializer,
    DepartmentSerializer,
    DeviceTokenSerializer,
    ForgotPasswordRequestSerializer,
    HelpFAQSerializer,
    LoginSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    ResetPasswordConfirmSerializer,
    SLAPolicySerializer,
    SystemAuditLogSerializer,
    UserSummarySerializer,
)

User = get_user_model()


class RegisterAPIView(APIView):
    """Public citizen registration endpoint returning JWT tokens and profile."""

    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        from rest_framework_simplejwt.tokens import RefreshToken

        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "success": True,
                "message": "Account created successfully.",
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSummarySerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginAPIView(APIView):
    """Authenticate by username or email and return JWT access/refresh tokens."""

    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return Response(
            {
                "success": True,
                "access": data["access"],
                "refresh": data["refresh"],
                "user": UserSummarySerializer(data["user"]).data,
            }
        )


class ProfileAPIView(APIView):
    """Retrieve or update the authenticated user's profile and extended metadata."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        return Response(UserSummarySerializer(request.user, context={"request": request}).data)

    def patch(self, request):
        user_fields = {k: v for k, v in request.data.items() if k in ("first_name", "last_name", "email", "phone")}
        if user_fields:
            serializer = ProfileUpdateSerializer(request.user, data=user_fields, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()

        photo = request.FILES.get("profile_photo")
        if request.user.role == "CITIZEN" or any(
            k in request.data for k in ("address_line", "district", "taluk", "village_town", "pincode", "preferred_language")
        ):
            prof, _ = CitizenProfile.objects.get_or_create(user=request.user)
            for attr in ("address_line", "district", "taluk", "village_town", "pincode", "preferred_language"):
                if attr in request.data:
                    setattr(prof, attr, str(request.data.get(attr, "")).strip())
            if photo and request.user.role == "CITIZEN":
                prof.profile_photo = photo
            prof.save()

        if request.user.role in ("OFFICER", "DEPARTMENT_HEAD", "ADMIN") and (
            photo or any(k in request.data for k in ("badge_number", "designation", "district", "is_available"))
        ):
            op, _ = OfficerProfile.objects.get_or_create(user=request.user)
            for attr in ("badge_number", "designation", "district"):
                if attr in request.data:
                    setattr(op, attr, str(request.data.get(attr, "")).strip())
            if "is_available" in request.data:
                op.is_available = str(request.data.get("is_available")).lower() in ("true", "1", "yes")
            if photo:
                op.profile_photo = photo
            op.save()

        return Response(
            {
                "success": True,
                "message": "Profile updated successfully.",
                "user": UserSummarySerializer(request.user, context={"request": request}).data,
            }
        )


def _find_user_by_identifier(identifier):
    ident = (identifier or "").strip()
    if "@" in ident:
        return User.objects.filter(email__iexact=ident, is_active=True).first()
    return User.objects.filter(username__iexact=ident, is_active=True).first()


def _send_otp_email(user, otp_code, purpose_label):
    if not user.email:
        return False
    try:
        send_mail(
            subject=f"CivicConnect: Your {purpose_label} OTP",
            message=(
                f"Dear {user.get_full_name() or user.username},\n\n"
                f"Your one-time verification code is: {otp_code}\n"
                f"This code expires in 10 minutes. Do not share it with anyone.\n\n"
                f"CivicConnect Security Team"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=True,
        )
        return True
    except Exception:
        return False


class ForgotPasswordAPIView(APIView):
    """Send a time-limited hashed OTP via email for password recovery."""

    permission_classes = [AllowAny]
    throttle_scope = "otp"

    def post(self, request):
        serializer = ForgotPasswordRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = _find_user_by_identifier(serializer.validated_data["identifier"])
        if user and user.email:
            PasswordResetOTP.objects.filter(user=user, purpose="RESET", is_used=False).update(is_used=True)
            otp_code = f"{secrets.randbelow(900000) + 100000}"
            PasswordResetOTP.objects.create(
                user=user,
                otp_hash=make_password(otp_code),
                purpose="RESET",
                channel="EMAIL",
                expires_at=timezone.now() + timedelta(minutes=10),
            )
            _send_otp_email(user, otp_code, "Password Reset")

        return Response(
            {
                "success": True,
                "message": "If an active account exists, a 6-digit OTP has been sent to the registered email.",
            }
        )


class ResetPasswordAPIView(APIView):
    """Validate recovery OTP and update account password."""

    permission_classes = [AllowAny]
    throttle_scope = "otp"

    def post(self, request):
        serializer = ResetPasswordConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = _find_user_by_identifier(serializer.validated_data["identifier"])
        if not user:
            return Response({"success": False, "message": "Invalid OTP or account."}, status=status.HTTP_400_BAD_REQUEST)

        record = PasswordResetOTP.objects.filter(
            user=user, purpose="RESET", is_used=False, expires_at__gte=timezone.now()
        ).order_by("-created_at").first()
        if not record or record.attempts >= 5:
            return Response(
                {"success": False, "message": "OTP expired or exceeded maximum attempts."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not check_password(serializer.validated_data["otp"].strip(), record.otp_hash):
            record.attempts += 1
            if record.attempts >= 5:
                record.is_used = True
            record.save(update_fields=["attempts", "is_used"])
            return Response({"success": False, "message": "Incorrect OTP code."}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        record.is_used = True
        record.save(update_fields=["is_used"])
        return Response({"success": True, "message": "Password reset successful. Please sign in."})


class RequestAccountOTPAPIView(APIView):
    """Send OTP to verify authenticated user's registered email address."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "otp"

    def post(self, request):
        if not request.user.email:
            return Response({"success": False, "message": "No email configured on profile."}, status=status.HTTP_400_BAD_REQUEST)
        PasswordResetOTP.objects.filter(user=request.user, purpose="VERIFY", is_used=False).update(is_used=True)
        otp_code = f"{secrets.randbelow(900000) + 100000}"
        PasswordResetOTP.objects.create(
            user=request.user,
            otp_hash=make_password(otp_code),
            purpose="VERIFY",
            channel="EMAIL",
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        _send_otp_email(request.user, otp_code, "Account Verification")
        return Response({"success": True, "message": "Verification OTP sent to your registered email."})


class VerifyAccountOTPAPIView(APIView):
    """Confirm OTP code and mark CitizenProfile verified."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "otp"

    def post(self, request):
        otp = str(request.data.get("otp", "")).strip()
        record = PasswordResetOTP.objects.filter(
            user=request.user, purpose="VERIFY", is_used=False, expires_at__gte=timezone.now()
        ).order_by("-created_at").first()
        if not record or record.attempts >= 5:
            return Response({"success": False, "message": "OTP expired or locked."}, status=status.HTTP_400_BAD_REQUEST)
        if not check_password(otp, record.otp_hash):
            record.attempts += 1
            record.save(update_fields=["attempts"])
            return Response({"success": False, "message": "Incorrect verification OTP."}, status=status.HTTP_400_BAD_REQUEST)

        record.is_used = True
        record.save(update_fields=["is_used"])
        prof, _ = CitizenProfile.objects.get_or_create(user=request.user)
        prof.is_verified = True
        prof.verified_at = timezone.now()
        prof.save(update_fields=["is_verified", "verified_at"])
        return Response(
            {
                "success": True,
                "message": "Account verified successfully.",
                "user": UserSummarySerializer(request.user, context={"request": request}).data,
            }
        )


class ChangePasswordAPIView(APIView):
    """Allow an authenticated user to change their own password."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        return Response({"success": True, "message": "Password changed successfully."})


class DepartmentViewSet(viewsets.ModelViewSet):
    """Public/authenticated read and Admin-only CRUD for departments."""

    serializer_class = DepartmentSerializer
    pagination_class = None

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        return [IsAdminRole()]

    def get_queryset(self):
        qs = Department.objects.all()
        user = self.request.user
        include_inactive = self.request.query_params.get("include_inactive") == "1"
        if not (user.is_authenticated and user.role == "ADMIN" and include_inactive):
            qs = qs.filter(is_active=True)
        return qs.order_by("department_name")


class ComplaintCategoryViewSet(viewsets.ModelViewSet):
    """Public/authenticated read and Admin-only CRUD for complaint categories."""

    serializer_class = ComplaintCategorySerializer
    pagination_class = None

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        return [IsAdminRole()]

    def get_queryset(self):
        qs = ComplaintCategory.objects.select_related("department").all()
        user = self.request.user
        include_inactive = self.request.query_params.get("include_inactive") == "1"
        if not (user.is_authenticated and user.role == "ADMIN" and include_inactive):
            qs = qs.filter(is_active=True, department__is_active=True)
        department_id = self.request.query_params.get("department")
        if department_id:
            qs = qs.filter(department_id=department_id)
        return qs.order_by("name")


class CustomCategoryCreateAPIView(APIView):
    """Allow any authenticated user to add a missing category inside an active department."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        dept_id = request.data.get("department")
        name = str(request.data.get("name", "")).strip()[:100]
        if not dept_id or not name:
            return Response(
                {"success": False, "message": "Department and category name are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        dept = Department.objects.filter(pk=dept_id, is_active=True).first()
        if not dept:
            return Response(
                {"success": False, "message": "Selected department is not active."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        existing = ComplaintCategory.objects.filter(department=dept, name__iexact=name).first()
        if existing:
            if not existing.is_active:
                existing.is_active = True
                existing.save(update_fields=["is_active"])
            return Response(ComplaintCategorySerializer(existing).data, status=status.HTTP_200_OK)

        created = ComplaintCategory.objects.create(department=dept, name=name, is_active=True)
        return Response(ComplaintCategorySerializer(created).data, status=status.HTTP_201_CREATED)


class AdminUserViewSet(viewsets.ModelViewSet):
    """Admin-only user listing, creation, role/department assignment, and deletion."""

    permission_classes = [IsAdminRole]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_serializer_class(self):
        if self.action == "create":
            return AdminCreateUserSerializer
        if self.action in ("partial_update", "update"):
            return AdminUserUpdateSerializer
        return UserSummarySerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        SystemAuditLog.objects.create(
            actor=request.user,
            action="USER_CREATED",
            target_type="User",
            target_id=str(user.id),
            detail=f"Created user @{user.username} with role {user.role}.",
        )
        return Response(UserSummarySerializer(user, context={"request": request}).data, status=status.HTTP_201_CREATED)

    def get_queryset(self):
        qs = User.objects.select_related("department").all().order_by("-date_joined")
        search = self.request.query_params.get("search", "").strip()
        role = self.request.query_params.get("role", "").strip()
        department = self.request.query_params.get("department", "").strip()
        status_param = self.request.query_params.get("status", "").strip()

        if search:
            qs = qs.filter(
                Q(username__icontains=search)
                | Q(email__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
            )
        if role:
            qs = qs.filter(role=role)
        if department:
            qs = qs.filter(department_id=department)
        if status_param == "active":
            qs = qs.filter(is_active=True)
        elif status_param == "inactive":
            qs = qs.filter(is_active=False)
        return qs

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.pk == request.user.pk:
            return Response(
                {"success": False, "message": "You cannot delete your own account."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class OfficerListAPIView(generics.ListAPIView):
    """List active field officers with workload/resolution metrics for Admins and Dept Heads."""

    permission_classes = [IsSupervisorRole]
    pagination_class = None

    def list(self, request, *args, **kwargs):
        qs = User.objects.filter(role="OFFICER", is_active=True).select_related("department")
        if request.user.role == "DEPARTMENT_HEAD":
            qs = qs.filter(department=request.user.department)
        else:
            dept_id = request.query_params.get("department")
            if dept_id:
                qs = qs.filter(department_id=dept_id)

        qs = qs.annotate(
            assigned_total=Count("assigned_complaints"),
            resolved_total=Count(
                "assigned_complaints",
                filter=Q(assigned_complaints__status__in=["RESOLVED", "CLOSED"]),
            ),
            active_total=Count(
                "assigned_complaints",
                filter=Q(assigned_complaints__status__in=[
                    "ASSIGNED", "ACCEPTED", "UNDER_REVIEW", "IN_PROGRESS", "ON_HOLD", "RESOLUTION_SUBMITTED", "ESCALATED"
                ]),
            ),
            overdue_total=Count(
                "assigned_complaints",
                filter=Q(assigned_complaints__is_overdue=True) & ~Q(assigned_complaints__status__in=["RESOLVED", "CLOSED", "REJECTED"]),
            ),
        ).order_by("first_name", "username")

        results = []
        for officer in qs:
            data = UserSummarySerializer(officer, context={"request": request}).data
            data["assigned_total"] = officer.assigned_total
            data["resolved_total"] = officer.resolved_total
            data["active_total"] = officer.active_total
            data["overdue_total"] = officer.overdue_total
            results.append(data)
        return Response(results)


class AnnouncementViewSet(viewsets.ModelViewSet):
    """Announcements: readable publicly or per role; manageable by Admin."""

    serializer_class = AnnouncementSerializer
    pagination_class = None

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        return [IsAdminRole()]

    def get_queryset(self):
        qs = Announcement.objects.all()
        user = self.request.user
        if not (user.is_authenticated and user.role == "ADMIN" and self.request.query_params.get("include_inactive") == "1"):
            qs = qs.filter(is_active=True)
        return qs

    def perform_create(self, serializer):
        obj = serializer.save(created_by=self.request.user)
        broadcast_realtime_event([], "ANNOUNCEMENT", {"title": obj.title, "body": obj.body}, include_admins=True)


class HelpFAQViewSet(viewsets.ModelViewSet):
    """Bilingual Help & FAQ items: readable publicly; manageable by Admin."""

    serializer_class = HelpFAQSerializer
    pagination_class = None

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        return [IsAdminRole()]

    def get_queryset(self):
        qs = HelpFAQ.objects.all()
        user = self.request.user
        if not (user.is_authenticated and user.role == "ADMIN" and self.request.query_params.get("include_inactive") == "1"):
            qs = qs.filter(is_active=True)
        return qs


class ComplaintSubcategoryViewSet(viewsets.ModelViewSet):
    """Subcategories under categories with optional routing overrides."""

    serializer_class = ComplaintSubcategorySerializer
    pagination_class = None

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        return [IsAdminRole()]

    def get_queryset(self):
        qs = ComplaintSubcategory.objects.select_related("category", "routed_department").all()
        user = self.request.user
        if not (user.is_authenticated and user.role == "ADMIN" and self.request.query_params.get("include_inactive") == "1"):
            qs = qs.filter(is_active=True)
        category_id = self.request.query_params.get("category")
        if category_id:
            qs = qs.filter(category_id=category_id)
        return qs


class SLAPolicyViewSet(viewsets.ModelViewSet):
    """SLA deadline configuration per department & priority."""

    serializer_class = SLAPolicySerializer
    pagination_class = None

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsSupervisorRole()]
        return [IsAdminRole()]

    def get_queryset(self):
        qs = SLAPolicy.objects.select_related("department").all()
        if self.request.user.role == "DEPARTMENT_HEAD":
            qs = qs.filter(department=self.request.user.department)
        return qs


class DeviceRegisterAPIView(APIView):
    """Register or refresh an authenticated user's Android FCM device token."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        token = str(request.data.get("token", "")).strip()
        if not token:
            return Response({"success": False, "message": "Device token is required."}, status=status.HTTP_400_BAD_REQUEST)
        platform = str(request.data.get("platform", "ANDROID")).strip().upper()[:16]
        device_name = str(request.data.get("device_name", "")).strip()[:120]
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

        obj, _ = DeviceToken.objects.update_or_create(
            token_hash=token_hash,
            defaults={
                "user": request.user,
                "token": token,
                "platform": platform or "ANDROID",
                "device_name": device_name,
                "is_active": True,
            },
        )
        return Response({"success": True, "device": DeviceTokenSerializer(obj).data})


class DeviceUnregisterAPIView(APIView):
    """Deactivate device token cleanly upon user logout."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        token = str(request.data.get("token", "")).strip()
        if token:
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            DeviceToken.objects.filter(user=request.user, token_hash=token_hash).update(is_active=False)
        else:
            DeviceToken.objects.filter(user=request.user).update(is_active=False)
        return Response({"success": True, "message": "Device unregistered."})


class SystemAuditLogListAPIView(generics.ListAPIView):
    """Admin-only immutable audit history."""

    permission_classes = [IsAdminRole]
    serializer_class = SystemAuditLogSerializer
    queryset = SystemAuditLog.objects.select_related("actor").all()


class SystemHealthAPIView(APIView):
    """Admin-only server health, MySQL check, FCM & Channels readiness telemetry."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        from complaints.models import Complaint
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            db_ok = cursor.fetchone()[0] == 1
        fcm_configured = bool(os.getenv("FCM_CREDENTIALS_FILE", "").strip() and os.path.exists(os.getenv("FCM_CREDENTIALS_FILE", "").strip()))
        return Response(
            {
                "status": "HEALTHY" if db_ok else "DEGRADED",
                "database": {"connected": db_ok, "vendor": connection.vendor},
                "channels_enabled": bool(getattr(settings, "ASGI_APPLICATION", "")),
                "fcm_configured": fcm_configured,
                "counts": {
                    "users": User.objects.count(),
                    "departments": Department.objects.count(),
                    "complaints": Complaint.objects.count(),
                    "overdue_complaints": Complaint.objects.filter(is_overdue=True).exclude(status__in=["RESOLVED", "CLOSED", "REJECTED"]).count(),
                    "active_devices": DeviceToken.objects.filter(is_active=True).count(),
                },
            }
        )


class PublicHealthAPIView(APIView):
    """Lightweight public readiness probe verifying Django and TiDB/MySQL connectivity."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                db_ok = cursor.fetchone()[0] == 1
            return Response(
                {"status": "ok" if db_ok else "degraded", "database": "connected"},
                status=status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except Exception as exc:
            return Response(
                {"status": "error", "database": "unavailable", "detail": str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
