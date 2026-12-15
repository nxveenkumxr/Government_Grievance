import csv
import math
import os
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from reportlab.pdfgen import canvas
from rest_framework import generics, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from complaints.models import Complaint, ComplaintAttachment, ComplaintHistory, OfficerAssignment
from complaints.views import compute_complaint_timeline
from complaints.workflow import compute_sla_deadlines, find_similar_complaints
from departments.models import ComplaintCategory, Department
from notifications.models import Notification
from notifications.realtime import broadcast_realtime_event, notify_and_broadcast
from officers.models import FieldVisit
from reports.models import Announcement, HelpFAQ, SystemAuditLog
from .permissions import CanAccessComplaint, IsStaffOrAdminRole, IsSupervisorRole
from .serializers import (
    AssignOfficerSerializer,
    ComplaintAttachmentSerializer,
    ComplaintCreateSerializer,
    ComplaintDetailSerializer,
    ComplaintFeedbackSerializer,
    ComplaintListSerializer,
    ComplaintStatusUpdateSerializer,
    FieldVisitSerializer,
    NotificationSerializer,
)

User = get_user_model()


def _scoped_complaints_for_user(user):
    """Return complaints queryset restricted to the user's role jurisdiction."""
    base = Complaint.objects.select_related(
        "citizen", "department", "category", "subcategory", "assigned_officer"
    )
    if user.role == "ADMIN":
        return base.all()
    if user.role == "CITIZEN":
        return base.filter(citizen=user)
    if user.role == "OFFICER":
        return base.filter(assigned_officer=user)
    if user.role == "DEPARTMENT_HEAD":
        return base.filter(department=user.department)
    return base.none()


def _detect_media_type(filename):
    ext = os.path.splitext(filename or "")[1].lower()
    if ext in {".mp4", ".mov", ".webm"}:
        return "VIDEO"
    if ext == ".pdf":
        return "DOCUMENT"
    return "PHOTO"


def _haversine_meters(lat1, lng1, lat2, lng2):
    """Return distance in meters between two GPS coordinates."""
    if None in (lat1, lng1, lat2, lng2):
        return None
    r = 6371000.0
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    dp = math.radians(float(lat2) - float(lat1))
    dl = math.radians(float(lng2) - float(lng1))
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _notify_email(subject, body, recipient):
    if not recipient:
        return
    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            fail_silently=True,
        )
    except Exception:
        pass


class ComplaintListCreateAPIView(generics.ListCreateAPIView):
    """List role-scoped complaints with filtering/sorting or create a new complaint."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ComplaintCreateSerializer
        return ComplaintListSerializer

    def get_queryset(self):
        params = self.request.query_params
        if params.get("mine") == "1":
            qs = Complaint.objects.select_related(
                "citizen", "department", "category", "assigned_officer"
            ).filter(citizen=self.request.user)
        else:
            qs = _scoped_complaints_for_user(self.request.user)

        q = params.get("q", "").strip() or params.get("search", "").strip()
        status_val = params.get("status", "").strip()
        priority_val = params.get("priority", "").strip()
        dept_val = params.get("department", "").strip()
        cat_val = params.get("category", "").strip()
        ordering = params.get("ordering", "-created_at").strip()

        if q:
            qs = qs.filter(
                Q(complaint_id__icontains=q)
                | Q(title__icontains=q)
                | Q(location__icontains=q)
            )
        if status_val:
            qs = qs.filter(status=status_val)
        if priority_val:
            qs = qs.filter(priority=priority_val)
        if dept_val:
            qs = qs.filter(department_id=dept_val)
        if cat_val:
            qs = qs.filter(category_id=cat_val)
        subcat_val = params.get("subcategory", "").strip()
        if subcat_val:
            qs = qs.filter(subcategory_id=subcat_val)
        district_val = params.get("district", "").strip()
        if district_val:
            qs = qs.filter(district__icontains=district_val)
        if params.get("overdue") == "1":
            qs = qs.filter(
                Q(is_overdue=True) | Q(due_at__lt=timezone.now())
            ).exclude(status__in=["RESOLVED", "CLOSED", "REJECTED"])

        allowed_ordering = {"-created_at", "created_at", "-updated_at", "priority", "-priority", "status"}
        if ordering in allowed_ordering:
            qs = qs.order_by(ordering)
        else:
            qs = qs.order_by("-created_at")
        return qs

    def create(self, request, *args, **kwargs):
        client_uuid = str(request.data.get("client_uuid", "")).strip() or None
        if client_uuid:
            existing = Complaint.objects.filter(client_uuid=client_uuid, citizen=request.user).first()
            if existing:
                return Response(
                    {
                        "success": True,
                        "duplicate_prevented": True,
                        "complaint": ComplaintDetailSerializer(existing, context={"request": request}).data,
                    },
                    status=status.HTTP_200_OK,
                )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data
        contact_phone = validated.get("contact_phone") or request.user.phone

        # Automatic subcategory department routing if configured
        target_dept = validated["department"]
        subcat = validated.get("subcategory")
        if subcat and subcat.routed_department_id:
            target_dept = subcat.routed_department

        priority = validated.get("priority", "MEDIUM")
        due_at, _ = compute_sla_deadlines(target_dept, priority)
        custom_cat_name = str(request.data.get("custom_category", "")).strip()[:100]

        with transaction.atomic():
            resolved_category = validated.get("category")
            if not resolved_category and custom_cat_name:
                resolved_category = ComplaintCategory.objects.filter(
                    department=target_dept, name__iexact=custom_cat_name
                ).first() or ComplaintCategory.objects.create(
                    department=target_dept, name=custom_cat_name, is_active=True
                )

            complaint = serializer.save(
                citizen=request.user,
                department=target_dept,
                category=resolved_category,
                contact_phone=contact_phone,
                status="PENDING",
                due_at=due_at,
                client_uuid=client_uuid,
            )

            for f in request.FILES.getlist("attachments"):
                ComplaintAttachment.objects.create(
                    complaint=complaint,
                    file=f,
                    media_type=_detect_media_type(f.name),
                    stage="EVIDENCE",
                    uploaded_by=request.user,
                    latitude=complaint.latitude,
                    longitude=complaint.longitude,
                )

            ComplaintHistory.objects.create(
                complaint=complaint,
                status="PENDING",
                changed_by=request.user,
                remarks="Grievance submitted by citizen via API.",
            )

        heads = list(
            User.objects.filter(
                role="DEPARTMENT_HEAD",
                department=complaint.department,
                is_active=True,
            )
        )
        notify_and_broadcast(
            [request.user],
            complaint,
            f"Complaint #{complaint.complaint_id} has been submitted successfully.",
            event_type="COMPLAINT_SUBMITTED",
            title="Complaint Registered",
        )
        if heads:
            notify_and_broadcast(
                heads,
                complaint,
                f"New complaint #{complaint.complaint_id} received for {complaint.department.department_name}.",
                event_type="COMPLAINT_SUBMITTED",
                title="New Department Grievance",
            )

        _notify_email(
            subject=f"CivicConnect: Complaint Registered [{complaint.complaint_id}]",
            body=(
                f"Dear {request.user.first_name or request.user.username},\n\n"
                f"Your civic complaint {complaint.complaint_id} ({complaint.title}) has been registered."
            ),
            recipient=request.user.email,
        )

        similar = find_similar_complaints(
            Complaint,
            complaint.department_id,
            complaint.title,
            complaint.location,
            district=complaint.district,
            exclude_pk=complaint.pk,
        )

        detail_data = ComplaintDetailSerializer(complaint, context={"request": request}).data
        return Response(
            {
                "success": True,
                "complaint": detail_data,
                "similar_complaints": similar,
            },
            status=status.HTTP_201_CREATED,
        )


class ComplaintDetailAPIView(generics.RetrieveUpdateAPIView):
    """Retrieve complaint dossier or allow complainant/Admin to edit a PENDING complaint."""

    permission_classes = [IsAuthenticated, CanAccessComplaint]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    lookup_field = "complaint_id"
    queryset = Complaint.objects.select_related(
        "citizen", "department", "category", "assigned_officer"
    ).prefetch_related("history__changed_by")

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return ComplaintCreateSerializer
        return ComplaintDetailSerializer

    def update(self, request, *args, **kwargs):
        complaint = self.get_object()
        is_owner = complaint.citizen_id == request.user.id
        is_admin = request.user.role == "ADMIN"
        if not (is_owner or is_admin):
            return Response(
                {"success": False, "message": "Only the complainant or Admin can edit this complaint."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if complaint.status != "PENDING" and not is_admin:
            return Response(
                {"success": False, "message": "Only PENDING complaints can be edited."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ComplaintCreateSerializer(complaint, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()

        ComplaintHistory.objects.create(
            complaint=obj,
            status=obj.status,
            changed_by=request.user,
            remarks="Complaint details updated.",
        )

        return Response(
            {
                "success": True,
                "message": "Complaint updated successfully.",
                "complaint": ComplaintDetailSerializer(obj, context={"request": request}).data,
            }
        )


class ComplaintTrackAPIView(APIView):
    """Retrieve milestone tracking timeline for a complaint."""

    permission_classes = [IsAuthenticated, CanAccessComplaint]

    def get(self, request, complaint_id):
        complaint = get_object_or_404(
            Complaint.objects.select_related("department", "category", "assigned_officer"),
            complaint_id=complaint_id,
        )
        self.check_object_permissions(request, complaint)
        timeline, _, _ = compute_complaint_timeline(complaint)
        return Response(
            {
                "complaint_id": complaint.complaint_id,
                "title": complaint.title,
                "status": complaint.status,
                "status_display": complaint.get_status_display(),
                "department_name": complaint.department.department_name,
                "timeline": timeline,
                "resolution_remarks": complaint.resolution_remarks,
            }
        )


class AssignOfficerAPIView(APIView):
    """Assign an active department officer to a complaint (Admin or Dept Head)."""

    permission_classes = [IsSupervisorRole]

    def post(self, request, complaint_id):
        complaint = get_object_or_404(Complaint, complaint_id=complaint_id)
        if request.user.role == "DEPARTMENT_HEAD" and complaint.department_id != request.user.department_id:
            return Response(
                {"success": False, "message": "You can only assign complaints in your department."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = AssignOfficerSerializer(data=request.data, context={"complaint": complaint})
        serializer.is_valid(raise_exception=True)
        officer = serializer.validated_data["assigned_officer"]

        complaint.assigned_officer = officer
        complaint.status = "ASSIGNED"
        complaint.assigned_date = timezone.now()
        if serializer.validated_data.get("priority"):
            complaint.priority = serializer.validated_data["priority"]
        if serializer.validated_data.get("due_hours"):
            complaint.due_at = timezone.now() + timedelta(hours=serializer.validated_data["due_hours"])
        elif not complaint.due_at:
            complaint.due_at, _ = compute_sla_deadlines(complaint.department, complaint.priority)
        complaint.save()

        OfficerAssignment.objects.create(
            complaint=complaint,
            officer=officer,
            assigned_by=request.user,
            status="PENDING_ACCEPTANCE",
        )

        officer_name = officer.get_full_name() or officer.username
        ComplaintHistory.objects.create(
            complaint=complaint,
            status="ASSIGNED",
            changed_by=request.user,
            remarks=f"Assigned to Officer {officer_name}.",
        )
        SystemAuditLog.objects.create(
            actor=request.user,
            action="OFFICER_ASSIGNED",
            target_type="Complaint",
            target_id=complaint.complaint_id,
            detail=f"Assigned {officer.username}",
        )
        notify_and_broadcast(
            [officer],
            complaint,
            f"Complaint #{complaint.complaint_id} has been assigned to you.",
            event_type="COMPLAINT_ASSIGNED",
            title="New Field Assignment",
        )
        notify_and_broadcast(
            [complaint.citizen],
            complaint,
            f"Officer {officer_name} has been assigned to your complaint #{complaint.complaint_id}.",
            event_type="COMPLAINT_ASSIGNED",
            title="Officer Assigned",
        )
        _notify_email(
            subject=f"CivicConnect: Complaint Assigned [{complaint.complaint_id}]",
            body=f"Complaint {complaint.complaint_id} ({complaint.title}) has been assigned to you.",
            recipient=officer.email,
        )

        return Response(
            {
                "success": True,
                "message": "Officer assigned successfully.",
                "complaint": ComplaintDetailSerializer(complaint, context={"request": request}).data,
            }
        )


class UpdateComplaintStatusAPIView(APIView):
    """Update complaint status, remarks, and resolution document."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def _handle(self, request, complaint_id):
        complaint = get_object_or_404(Complaint, complaint_id=complaint_id)
        is_assigned_officer = (
            request.user.role == "OFFICER" and complaint.assigned_officer_id == request.user.id
        )
        is_dept_head = (
            request.user.role == "DEPARTMENT_HEAD"
            and complaint.department_id == request.user.department_id
        )
        is_admin = request.user.role == "ADMIN"

        if not (is_assigned_officer or is_dept_head or is_admin):
            return Response(
                {"success": False, "message": "You do not have permission to update this complaint."},
                status=status.HTTP_403_FORBIDDEN,
            )

        old_status = complaint.status
        serializer = ComplaintStatusUpdateSerializer(
            complaint,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        update_fields = []
        if obj.status == "ACCEPTED" and not obj.accepted_at:
            obj.accepted_at = timezone.now()
            update_fields.append("accepted_at")
        if obj.status in ("RESOLVED", "CLOSED") and not obj.resolved_at:
            obj.resolved_at = timezone.now()
            update_fields.append("resolved_at")
        if obj.status == "ESCALATED" and not obj.escalated_at:
            obj.escalated_at = timezone.now()
            update_fields.append("escalated_at")
        if update_fields:
            obj.save(update_fields=update_fields)

        remarks = (serializer.validated_data.get("resolution_remarks") or "").strip()
        ComplaintHistory.objects.create(
            complaint=obj,
            status=obj.status,
            changed_by=request.user,
            remarks=remarks or f"Status changed from {old_status} to {obj.get_status_display()}.",
        )
        recipients = [obj.citizen]
        if obj.status == "RESOLUTION_SUBMITTED":
            recipients.extend(
                list(User.objects.filter(role="DEPARTMENT_HEAD", department=obj.department, is_active=True))
            )
        notify_and_broadcast(
            recipients,
            obj,
            f"Complaint #{obj.complaint_id} status updated to {obj.get_status_display()}.",
            event_type="STATUS_CHANGED",
            title="Complaint Status Updated",
        )
        _notify_email(
            subject=f"CivicConnect: Status Update [{obj.complaint_id}]",
            body=f"Your complaint {obj.complaint_id} is now {obj.get_status_display()}.\nRemarks: {obj.resolution_remarks}",
            recipient=obj.citizen.email,
        )

        return Response(
            {
                "success": True,
                "message": f"Status updated to {obj.get_status_display()}.",
                "complaint": ComplaintDetailSerializer(obj, context={"request": request}).data,
            }
        )

    def post(self, request, complaint_id):
        return self._handle(request, complaint_id)

    def patch(self, request, complaint_id):
        return self._handle(request, complaint_id)


class SubmitFeedbackAPIView(APIView):
    """Citizen rating and comment after resolution."""

    permission_classes = [IsAuthenticated]

    def post(self, request, complaint_id):
        complaint = get_object_or_404(Complaint, complaint_id=complaint_id)
        if complaint.citizen_id != request.user.id:
            return Response(
                {"success": False, "message": "Only the complainant can submit feedback."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if complaint.status not in ("RESOLVED", "CLOSED"):
            return Response(
                {"success": False, "message": "Feedback can only be submitted after resolution."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ComplaintFeedbackSerializer(complaint, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "success": True,
                "message": "Thank you for your feedback.",
                "complaint": ComplaintDetailSerializer(complaint, context={"request": request}).data,
            }
        )


class ReopenComplaintAPIView(APIView):
    """Citizen requests reopening of a resolved, closed, or rejected complaint."""

    permission_classes = [IsAuthenticated]

    def post(self, request, complaint_id):
        complaint = get_object_or_404(Complaint, complaint_id=complaint_id)
        if complaint.citizen_id != request.user.id:
            return Response(
                {"success": False, "message": "Only the complainant can reopen this complaint."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if complaint.status not in ("RESOLVED", "CLOSED", "REJECTED"):
            return Response(
                {"success": False, "message": "Only resolved, closed, or rejected complaints can be reopened."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        reason = str(request.data.get("reason", "")).strip()
        old_status = complaint.status
        complaint.status = "REOPENED"
        complaint.save(update_fields=["status", "updated_at"])

        remark_msg = f"Citizen reopened after {old_status}: {reason}" if reason else f"Citizen requested reopening after {old_status}."
        ComplaintHistory.objects.create(
            complaint=complaint,
            status="REOPENED",
            changed_by=request.user,
            remarks=remark_msg,
        )
        heads = list(User.objects.filter(role="DEPARTMENT_HEAD", department=complaint.department, is_active=True))
        notify_and_broadcast(
            [request.user, complaint.assigned_officer, *heads],
            complaint,
            f"Grievance #{complaint.complaint_id} was reopened: {reason or 'Review requested.'}",
            event_type="COMPLAINT_REOPENED",
            title="Complaint Reopened",
        )

        return Response(
            {
                "success": True,
                "message": "Complaint reopened for review.",
                "complaint": ComplaintDetailSerializer(complaint, context={"request": request}).data,
            }
        )


class NotificationListAPIView(generics.ListAPIView):
    """List current user's notifications with unread count."""

    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).select_related("complaint").order_by("-created_at")

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
        if isinstance(response.data, dict):
            response.data["unread_count"] = unread_count
        return response


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_notification_read_api(request, pk):
    notification = get_object_or_404(Notification, pk=pk, user=request.user)
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])
    return Response({"success": True, "notification": NotificationSerializer(notification).data})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_all_notifications_read_api(request):
    updated = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return Response({"success": True, "marked_read": updated})


class DashboardAPIView(APIView):
    """Role-specific dashboard summary KPIs and recent complaints."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        scoped = _scoped_complaints_for_user(user)
        stats = {
            "total": scoped.count(),
            "pending": scoped.filter(status__in=["PENDING", "SUBMITTED"]).count(),
            "under_review": scoped.filter(status="UNDER_REVIEW").count(),
            "assigned": scoped.filter(status__in=["ASSIGNED", "ACCEPTED"]).count(),
            "in_progress": scoped.filter(status__in=["IN_PROGRESS", "ON_HOLD", "RESOLUTION_SUBMITTED"]).count(),
            "resolved": scoped.filter(status="RESOLVED").count(),
            "rejected": scoped.filter(status="REJECTED").count(),
            "closed": scoped.filter(status="CLOSED").count(),
            "overdue": scoped.filter(
                Q(is_overdue=True) | Q(due_at__lt=timezone.now())
            ).exclude(status__in=["RESOLVED", "CLOSED", "REJECTED"]).count(),
            "escalated": scoped.filter(status="ESCALATED").count(),
            "unread_notifications": Notification.objects.filter(user=user, is_read=False).count(),
        }

        recent = ComplaintListSerializer(
            scoped.order_by("-created_at")[:5],
            many=True,
            context={"request": request},
        ).data

        payload = {
            "role": user.role,
            "stats": stats,
            "recent_complaints": recent,
        }

        if user.role == "ADMIN":
            payload["total_users"] = User.objects.count()
            payload["total_departments"] = Department.objects.count()
            dept_rows = Department.objects.annotate(
                total_count=Count("complaints"),
                pending_count=Count("complaints", filter=Q(complaints__status="PENDING")),
                resolved_count=Count("complaints", filter=Q(complaints__status__in=["RESOLVED", "CLOSED"])),
            )
            payload["department_summary"] = [
                {
                    "id": d.id,
                    "name": d.department_name,
                    "total": d.total_count,
                    "pending": d.pending_count,
                    "resolved": d.resolved_count,
                }
                for d in dept_rows
            ]
        elif user.role == "DEPARTMENT_HEAD" and user.department:
            payload["department"] = {
                "id": user.department.id,
                "name": user.department.department_name,
            }
            payload["officer_count"] = User.objects.filter(
                role="OFFICER", department=user.department, is_active=True
            ).count()

        return Response(payload)


class ReportsSummaryAPIView(APIView):
    """Filtered analytics summary for Admins and Department Heads."""

    permission_classes = [IsSupervisorRole]

    def get(self, request):
        if request.user.role == "DEPARTMENT_HEAD":
            qs = Complaint.objects.filter(department=request.user.department)
            departments = Department.objects.filter(pk=request.user.department_id)
        else:
            qs = Complaint.objects.all()
            departments = Department.objects.all()

        params = request.query_params
        if params.get("department") and request.user.role == "ADMIN":
            qs = qs.filter(department_id=params["department"])
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("priority"):
            qs = qs.filter(priority=params["priority"])
        if params.get("from_date"):
            qs = qs.filter(created_at__date__gte=params["from_date"])
        if params.get("to_date"):
            qs = qs.filter(created_at__date__lte=params["to_date"])

        avg_rating = qs.filter(feedback_rating__isnull=False).aggregate(avg=Avg("feedback_rating"))["avg"]

        return Response(
            {
                "total": qs.count(),
                "by_status": {
                    key: qs.filter(status=key).count()
                    for key, _ in Complaint.STATUS_CHOICES
                },
                "by_priority": {
                    key: qs.filter(priority=key).count()
                    for key, _ in Complaint.PRIORITY_CHOICES
                },
                "average_rating": round(avg_rating, 2) if avg_rating is not None else None,
                "department_breakdown": [
                    {
                        "id": d.id,
                        "name": d.department_name,
                        "total": qs.filter(department=d).count(),
                        "resolved": qs.filter(department=d, status__in=["RESOLVED", "CLOSED"]).count(),
                    }
                    for d in departments
                ],
            }
        )


class ComplaintPdfAPIView(APIView):
    """Generate and download certified grievance summary PDF for authorized user."""

    permission_classes = [IsAuthenticated, CanAccessComplaint]

    def get(self, request, complaint_id):
        complaint = get_object_or_404(
            Complaint.objects.select_related("citizen", "department", "category", "assigned_officer"),
            complaint_id=complaint_id,
        )
        self.check_object_permissions(request, complaint)

        response = HttpResponse(content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{complaint.complaint_id}.pdf"'

        p = canvas.Canvas(response)
        p.setTitle(f"CivicResolve Report - {complaint.complaint_id}")
        p.setFont("Helvetica-Bold", 16)
        p.drawString(160, 800, "CivicResolve")
        p.setFont("Helvetica", 11)
        p.drawString(175, 782, "Public Grievance & Resolution Portal Dossier")
        p.line(50, 770, 550, 770)

        p.setFont("Helvetica", 11)
        y = 740
        fields = [
            f"Complaint ID: {complaint.complaint_id}",
            f"Citizen: {complaint.citizen.get_full_name() or complaint.citizen.username} ({complaint.citizen.email})",
            f"Contact Phone: {complaint.contact_phone or complaint.citizen.phone or '-'}",
            f"Department: {complaint.department.department_name}",
            f"Subject: {complaint.title}",
            f"Location: {complaint.location}",
            f"Priority: {complaint.get_priority_display()}",
            f"Current Status: {complaint.get_status_display()}",
            f"Lodged Date: {complaint.created_at.strftime('%d-%m-%Y %I:%M %p')}",
            f"Last Updated: {complaint.updated_at.strftime('%d-%m-%Y %I:%M %p')}",
        ]
        if complaint.assigned_officer:
            fields.append(
                f"Designated Officer: {complaint.assigned_officer.get_full_name() or complaint.assigned_officer.username}"
            )
        if complaint.resolved_at:
            fields.append(f"Resolution Date: {complaint.resolved_at.strftime('%d-%m-%Y %I:%M %p')}")
        if complaint.resolution_remarks:
            fields.append(f"Resolution Remarks: {complaint.resolution_remarks[:90]}")

        for line in fields:
            p.drawString(50, y, line)
            y -= 24

        p.line(50, y - 10, 550, y - 10)
        p.setFont("Helvetica-Oblique", 9)
        p.drawString(50, y - 30, "Generated via CivicResolve Portal - System Verified Record")
        p.save()
        return response


class ReportsExportCsvAPIView(APIView):
    """Export scoped grievances to formula-safe CSV for Admins and Department Heads."""

    permission_classes = [IsSupervisorRole]

    @staticmethod
    def _safe_cell(val):
        text = str(val or "")
        return "'" + text if text and text[0] in ("=", "+", "-", "@") else text

    def get(self, request):
        if request.user.role == "DEPARTMENT_HEAD":
            qs = Complaint.objects.filter(department=request.user.department)
        else:
            qs = Complaint.objects.all()

        params = request.query_params
        if params.get("department") and request.user.role == "ADMIN":
            qs = qs.filter(department_id=params["department"])
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("priority"):
            qs = qs.filter(priority=params["priority"])

        qs = qs.select_related("department", "assigned_officer", "citizen").order_by("-created_at")

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="complaints_report.csv"'
        writer = csv.writer(response)
        writer.writerow(["Complaint ID", "Title", "Department", "Citizen", "Officer", "Status", "Priority", "Created Date"])
        for c in qs:
            officer_name = (c.assigned_officer.get_full_name() or c.assigned_officer.username) if c.assigned_officer else "Unassigned"
            writer.writerow([
                self._safe_cell(c.complaint_id),
                self._safe_cell(c.title),
                self._safe_cell(c.department.department_name),
                self._safe_cell(c.citizen.get_full_name() or c.citizen.username),
                self._safe_cell(officer_name),
                self._safe_cell(c.status),
                self._safe_cell(c.priority),
                c.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            ])
        return response


class PublicTrackAPIView(APIView):
    """Public anonymous complaint lookup by complaint_id with zero citizen PII."""

    permission_classes = [AllowAny]

    def get(self, request, complaint_id):
        complaint = get_object_or_404(
            Complaint.objects.select_related("department", "category"),
            complaint_id=complaint_id.strip().upper(),
        )
        timeline, _, _ = compute_complaint_timeline(complaint)
        return Response(
            {
                "complaint_id": complaint.complaint_id,
                "title": complaint.title,
                "department_name": complaint.department.department_name,
                "category_name": complaint.category.name if complaint.category else None,
                "status": complaint.status,
                "status_display": complaint.get_status_display(),
                "priority": complaint.priority,
                "priority_display": complaint.get_priority_display(),
                "created_at": complaint.created_at,
                "updated_at": complaint.updated_at,
                "resolved_at": complaint.resolved_at,
                "timeline": timeline,
            }
        )


class PublicPortalDataAPIView(APIView):
    """Anonymous transparency statistics, public announcements, and Help FAQs."""

    permission_classes = [AllowAny]

    def get(self, request):
        total = Complaint.objects.count()
        resolved = Complaint.objects.filter(status__in=["RESOLVED", "CLOSED"]).count()
        in_progress = Complaint.objects.filter(status__in=["ASSIGNED", "IN_PROGRESS", "UNDER_REVIEW"]).count()
        dept_stats = [
            {
                "id": d.id,
                "name": d.department_name,
                "total": Complaint.objects.filter(department=d).count(),
                "resolved": Complaint.objects.filter(department=d, status__in=["RESOLVED", "CLOSED"]).count(),
            }
            for d in Department.objects.filter(is_active=True)
        ]
        announcements = list(
            Announcement.objects.filter(is_active=True).values("id", "title", "body", "target_role", "created_at")[:10]
        )
        faqs = list(
            HelpFAQ.objects.filter(is_active=True).values("id", "question", "answer", "question_ta", "answer_ta")
        )
        return Response(
            {
                "stats": {
                    "total": total,
                    "resolved": resolved,
                    "in_progress": in_progress,
                },
                "departments": dept_stats,
                "announcements": announcements,
                "faqs": faqs,
            }
        )


class RespondAssignmentAPIView(APIView):
    """Assigned Officer accepts or rejects a complaint assignment with reason."""

    permission_classes = [IsAuthenticated]

    def post(self, request, complaint_id):
        complaint = get_object_or_404(Complaint, complaint_id=complaint_id)
        if complaint.assigned_officer_id != request.user.id:
            return Response(
                {"success": False, "message": "Only the currently assigned officer can respond."},
                status=status.HTTP_403_FORBIDDEN,
            )

        decision = str(request.data.get("decision", "")).strip().upper()
        reason = str(request.data.get("reason", "")).strip()
        if decision not in ("ACCEPT", "REJECT"):
            return Response({"success": False, "message": "Decision must be ACCEPT or REJECT."}, status=status.HTTP_400_BAD_REQUEST)
        if decision == "REJECT" and not reason:
            return Response({"success": False, "message": "Rejection reason is required."}, status=status.HTTP_400_BAD_REQUEST)

        latest_assign = complaint.assignments.filter(officer=request.user).first()
        heads = list(User.objects.filter(role="DEPARTMENT_HEAD", department=complaint.department, is_active=True))

        if decision == "ACCEPT":
            complaint.status = "ACCEPTED"
            complaint.accepted_at = timezone.now()
            complaint.save(update_fields=["status", "accepted_at", "updated_at"])
            if latest_assign:
                latest_assign.status = "ACCEPTED"
                latest_assign.responded_at = timezone.now()
                latest_assign.save(update_fields=["status", "responded_at"])
            ComplaintHistory.objects.create(
                complaint=complaint,
                status="ACCEPTED",
                changed_by=request.user,
                remarks=f"Officer accepted assignment. {reason}".strip(),
            )
            notify_and_broadcast(
                [complaint.citizen, *heads],
                complaint,
                f"Officer {request.user.get_full_name() or request.user.username} accepted complaint #{complaint.complaint_id}.",
                event_type="ASSIGNMENT_ACCEPTED",
                title="Assignment Accepted",
            )
        else:
            if latest_assign:
                latest_assign.status = "REJECTED"
                latest_assign.reason = reason
                latest_assign.responded_at = timezone.now()
                latest_assign.save(update_fields=["status", "reason", "responded_at"])
            complaint.assigned_officer = None
            complaint.status = "UNDER_REVIEW"
            complaint.save(update_fields=["assigned_officer", "status", "updated_at"])
            ComplaintHistory.objects.create(
                complaint=complaint,
                status="UNDER_REVIEW",
                changed_by=request.user,
                remarks=f"Officer rejected assignment: {reason}",
            )
            notify_and_broadcast(
                heads,
                complaint,
                f"Officer rejected assignment for #{complaint.complaint_id}: {reason}",
                event_type="ASSIGNMENT_REJECTED",
                title="Assignment Rejected",
            )

        return Response({
            "success": True,
            "message": f"Assignment {decision.lower()}ed.",
            "complaint": ComplaintDetailSerializer(complaint, context={"request": request}).data,
        })


class ReviewResolutionAPIView(APIView):
    """Department Head or Admin approves or rejects a resolution report."""

    permission_classes = [IsSupervisorRole]

    def post(self, request, complaint_id):
        complaint = get_object_or_404(Complaint, complaint_id=complaint_id)
        if request.user.role == "DEPARTMENT_HEAD" and complaint.department_id != request.user.department_id:
            return Response({"success": False, "message": "Forbidden outside your department."}, status=status.HTTP_403_FORBIDDEN)

        decision = str(request.data.get("decision", "")).strip().upper()
        reason = str(request.data.get("reason", "")).strip()
        if decision not in ("APPROVE", "REJECT"):
            return Response({"success": False, "message": "Decision must be APPROVE or REJECT."}, status=status.HTTP_400_BAD_REQUEST)
        if complaint.status not in ("RESOLUTION_SUBMITTED", "IN_PROGRESS", "RESOLVED"):
            return Response({"success": False, "message": "Complaint has no pending resolution to review."}, status=status.HTTP_400_BAD_REQUEST)
        if decision == "REJECT" and not reason:
            return Response({"success": False, "message": "Rejection reason is required."}, status=status.HTTP_400_BAD_REQUEST)

        if decision == "APPROVE":
            complaint.status = "RESOLVED"
            if not complaint.resolved_at:
                complaint.resolved_at = timezone.now()
            complaint.save(update_fields=["status", "resolved_at", "updated_at"])
            ComplaintHistory.objects.create(
                complaint=complaint,
                status="RESOLVED",
                changed_by=request.user,
                remarks=reason or "Resolution verified and approved by supervisor.",
            )
            notify_and_broadcast(
                [complaint.citizen, complaint.assigned_officer],
                complaint,
                f"Resolution approved for complaint #{complaint.complaint_id}.",
                event_type="RESOLUTION_APPROVED",
                title="Resolution Approved",
            )
        else:
            complaint.status = "IN_PROGRESS"
            complaint.save(update_fields=["status", "updated_at"])
            ComplaintHistory.objects.create(
                complaint=complaint,
                status="IN_PROGRESS",
                changed_by=request.user,
                remarks=f"Resolution rejected: {reason}",
            )
            notify_and_broadcast(
                [complaint.assigned_officer, complaint.citizen],
                complaint,
                f"Resolution rejected for #{complaint.complaint_id}: {reason}",
                event_type="RESOLUTION_REJECTED",
                title="Resolution Returned for Work",
            )

        return Response({
            "success": True,
            "message": f"Resolution {decision.lower()}ed.",
            "complaint": ComplaintDetailSerializer(complaint, context={"request": request}).data,
        })


class ComplaintAttachmentAPIView(APIView):
    """Upload additional photo, video (up to 20 MB), or before/after evidence."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, complaint_id):
        complaint = get_object_or_404(Complaint, complaint_id=complaint_id)
        user = request.user
        allowed = (
            user.role == "ADMIN"
            or complaint.citizen_id == user.id
            or complaint.assigned_officer_id == user.id
            or (user.role == "DEPARTMENT_HEAD" and complaint.department_id == user.department_id)
        )
        if not allowed:
            return Response({"success": False, "message": "Permission denied."}, status=status.HTTP_403_FORBIDDEN)

        file_obj = request.FILES.get("file")
        if not file_obj:
            return Response({"success": False, "message": "Attachment file is required."}, status=status.HTTP_400_BAD_REQUEST)

        stage = str(request.data.get("stage", "EVIDENCE")).strip().upper()
        if stage not in {"EVIDENCE", "BEFORE_WORK", "AFTER_WORK", "RESOLUTION_DOC"}:
            stage = "EVIDENCE"

        att = ComplaintAttachment(
            complaint=complaint,
            file=file_obj,
            media_type=_detect_media_type(file_obj.name),
            stage=stage,
            uploaded_by=user,
            latitude=request.data.get("latitude") or None,
            longitude=request.data.get("longitude") or None,
            caption=str(request.data.get("caption", "")).strip()[:200],
        )
        att.full_clean()
        att.save()
        return Response(
            {
                "success": True,
                "attachment": ComplaintAttachmentSerializer(att, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )


class FieldVisitAPIView(APIView):
    """GPS check-in and check-out for field officers on assigned complaints."""

    permission_classes = [IsStaffOrAdminRole]

    def get(self, request, complaint_id=None):
        if complaint_id:
            complaint = get_object_or_404(Complaint, complaint_id=complaint_id)
            qs = FieldVisit.objects.filter(complaint=complaint).select_related("officer", "complaint")
        elif request.user.role == "OFFICER":
            qs = FieldVisit.objects.filter(officer=request.user).select_related("officer", "complaint")
        elif request.user.role == "DEPARTMENT_HEAD":
            qs = FieldVisit.objects.filter(complaint__department=request.user.department).select_related("officer", "complaint")
        else:
            qs = FieldVisit.objects.all().select_related("officer", "complaint")
        return Response(FieldVisitSerializer(qs[:50], many=True).data)

    def post(self, request, complaint_id):
        complaint = get_object_or_404(Complaint, complaint_id=complaint_id)
        if request.user.role == "OFFICER" and complaint.assigned_officer_id != request.user.id:
            return Response({"success": False, "message": "Not assigned to this complaint."}, status=status.HTTP_403_FORBIDDEN)

        action = str(request.data.get("action", "CHECK_IN")).strip().upper()
        lat = request.data.get("latitude")
        lng = request.data.get("longitude")
        notes = str(request.data.get("notes", "")).strip()

        if action == "CHECK_IN":
            dist = _haversine_meters(complaint.latitude, complaint.longitude, lat, lng)
            gps_verified = dist is None or dist <= 500.0
            visit = FieldVisit.objects.create(
                complaint=complaint,
                officer=request.user,
                check_in_lat=lat or None,
                check_in_lng=lng or None,
                gps_verified=gps_verified,
                notes=notes,
            )
            if complaint.status in ("ASSIGNED", "ACCEPTED"):
                complaint.status = "IN_PROGRESS"
                complaint.save(update_fields=["status", "updated_at"])
            ComplaintHistory.objects.create(
                complaint=complaint,
                status=complaint.status,
                changed_by=request.user,
                remarks=f"Field visit check-in recorded (GPS verified={gps_verified}). {notes}".strip(),
            )
            broadcast_realtime_event(
                [complaint.citizen_id, request.user.id],
                "FIELD_VISIT",
                {"complaint_id": complaint.complaint_id, "action": "CHECK_IN", "gps_verified": gps_verified},
                department_id=complaint.department_id,
                include_admins=True,
            )
            return Response({"success": True, "visit": FieldVisitSerializer(visit).data}, status=status.HTTP_201_CREATED)

        if action == "CHECK_OUT":
            visit = FieldVisit.objects.filter(complaint=complaint, officer=request.user, check_out_at__isnull=True).first()
            if not visit:
                return Response({"success": False, "message": "No open field visit check-in found."}, status=status.HTTP_400_BAD_REQUEST)
            visit.check_out_at = timezone.now()
            visit.check_out_lat = lat or None
            visit.check_out_lng = lng or None
            if notes:
                visit.notes = f"{visit.notes}\nCheck-out: {notes}".strip()
            visit.save()
            return Response({"success": True, "visit": FieldVisitSerializer(visit).data})

        return Response({"success": False, "message": "Invalid action (use CHECK_IN or CHECK_OUT)."}, status=status.HTTP_400_BAD_REQUEST)


class LinkDuplicateAPIView(APIView):
    """Link a duplicate grievance to a primary complaint without deleting records."""

    permission_classes = [IsSupervisorRole]

    def post(self, request, complaint_id):
        complaint = get_object_or_404(Complaint, complaint_id=complaint_id)
        primary_code = str(request.data.get("primary_complaint_id", "")).strip().upper()
        primary = get_object_or_404(Complaint, complaint_id=primary_code)
        if primary.pk == complaint.pk:
            return Response({"success": False, "message": "Cannot link a complaint to itself."}, status=status.HTTP_400_BAD_REQUEST)

        complaint.duplicate_of = primary
        complaint.save(update_fields=["duplicate_of", "updated_at"])
        ComplaintHistory.objects.create(
            complaint=complaint,
            status=complaint.status,
            changed_by=request.user,
            remarks=f"Marked as duplicate of #{primary.complaint_id}.",
        )
        return Response({
            "success": True,
            "message": f"Linked to #{primary.complaint_id}.",
            "complaint": ComplaintDetailSerializer(complaint, context={"request": request}).data,
        })


class EscalateOverdueAPIView(APIView):
    """Detect overdue complaints, escalate, and alert Department Head & Admin."""

    permission_classes = [IsSupervisorRole]

    def post(self, request, complaint_id=None):
        now = timezone.now()
        if complaint_id:
            complaint = get_object_or_404(Complaint, complaint_id=complaint_id)
            if request.user.role == "DEPARTMENT_HEAD" and complaint.department_id != request.user.department_id:
                return Response({"success": False, "message": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)
            complaint.status = "ESCALATED"
            complaint.is_overdue = True
            complaint.escalated_at = now
            complaint.save(update_fields=["status", "is_overdue", "escalated_at", "updated_at"])
            ComplaintHistory.objects.create(
                complaint=complaint,
                status="ESCALATED",
                changed_by=request.user,
                remarks=str(request.data.get("reason", "Escalated for overdue SLA.")),
            )
            admins = list(User.objects.filter(role="ADMIN", is_active=True))
            heads = list(User.objects.filter(role="DEPARTMENT_HEAD", department=complaint.department, is_active=True))
            notify_and_broadcast(
                [*admins, *heads, complaint.assigned_officer],
                complaint,
                f"SLA Escalation: Complaint #{complaint.complaint_id} escalated.",
                event_type="COMPLAINT_ESCALATED",
                title="SLA Escalation Alert",
            )
            return Response({
                "success": True,
                "message": "Complaint escalated.",
                "complaint": ComplaintDetailSerializer(complaint, context={"request": request}).data,
            })

        # Bulk check overdue open complaints
        qs = Complaint.objects.filter(due_at__lt=now).exclude(status__in=["RESOLVED", "CLOSED", "REJECTED"])
        if request.user.role == "DEPARTMENT_HEAD":
            qs = qs.filter(department=request.user.department)
        escalated_ids = []
        for c in qs:
            c.is_overdue = True
            if c.status != "ESCALATED":
                c.status = "ESCALATED"
                c.escalated_at = now
                c.save(update_fields=["is_overdue", "status", "escalated_at", "updated_at"])
                ComplaintHistory.objects.create(
                    complaint=c,
                    status="ESCALATED",
                    changed_by=request.user,
                    remarks="Automatically escalated due to SLA breach.",
                )
                escalated_ids.append(c.complaint_id)
            else:
                c.save(update_fields=["is_overdue"])
        return Response({"success": True, "escalated_count": len(escalated_ids), "escalated_ids": escalated_ids})


class ReportsExportPdfAPIView(APIView):
    """Export analytical summary PDF report for Admin and Department Head."""

    permission_classes = [IsSupervisorRole]

    def get(self, request):
        if request.user.role == "DEPARTMENT_HEAD":
            qs = Complaint.objects.filter(department=request.user.department)
            scope_label = request.user.department.department_name if request.user.department else "Department"
        else:
            qs = Complaint.objects.all()
            scope_label = "All Departments"

        response = HttpResponse(content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="civicconnect_analytics.pdf"'
        p = canvas.Canvas(response)
        p.setFont("Helvetica-Bold", 16)
        p.drawString(50, 800, "CivicConnect Grievance Analytics Report")
        p.setFont("Helvetica", 11)
        p.drawString(50, 780, f"Scope: {scope_label} | Generated: {timezone.now().strftime('%Y-%m-%d %H:%M UTC')}")
        p.line(50, 770, 550, 770)

        y = 740
        summary_lines = [
            f"Total Grievances: {qs.count()}",
            f"Resolved / Closed: {qs.filter(status__in=['RESOLVED', 'CLOSED']).count()}",
            f"In Progress / Assigned: {qs.filter(status__in=['ASSIGNED', 'ACCEPTED', 'IN_PROGRESS', 'RESOLUTION_SUBMITTED']).count()}",
            f"Pending / Under Review: {qs.filter(status__in=['PENDING', 'SUBMITTED', 'UNDER_REVIEW']).count()}",
            f"Overdue / Escalated: {qs.filter(Q(is_overdue=True) | Q(status='ESCALATED')).count()}",
        ]
        for line in summary_lines:
            p.drawString(50, y, line)
            y -= 22
        p.save()
        return response
