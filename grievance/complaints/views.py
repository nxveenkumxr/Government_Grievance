from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.conf import settings
from django.core.mail import send_mail, EmailMultiAlternatives

from reportlab.pdfgen import canvas

from accounts.models import CustomUser
from departments.models import ComplaintCategory, Department
from notifications.models import Notification
from grivance.pagination import paginate_queryset
from .models import Complaint, ComplaintHistory
from .forms import (
    ComplaintForm,
    ComplaintAssignForm,
    ComplaintStatusForm,
    ComplaintFeedbackForm
)


@login_required
def complaint_create(request):
    """Citizen lodge public grievance view."""
    if request.method == "POST":
        form = ComplaintForm(request.POST, request.FILES)
        if form.is_valid():
            complaint = form.save(commit=False)
            complaint.citizen = request.user
            if not complaint.contact_phone:
                complaint.contact_phone = request.user.phone
            complaint.status = "PENDING"
            complaint.save()

            # Create initial audit history entry
            ComplaintHistory.objects.create(
                complaint=complaint,
                status="PENDING",
                changed_by=request.user,
                remarks="Grievance submitted by citizen via portal."
            )

            # In-app notification for the citizen
            Notification.objects.create(
                user=request.user,
                complaint=complaint,
                message=f"Complaint #{complaint.complaint_id} has been submitted successfully."
            )

            # Notify Department Head(s)
            department_heads = CustomUser.objects.filter(
                role="DEPARTMENT_HEAD",
                department=complaint.department,
                is_active=True
            )
            for head in department_heads:
                Notification.objects.create(
                    user=head,
                    complaint=complaint,
                    message=f"New complaint #{complaint.complaint_id} received for {complaint.department.department_name}."
                )

            # Send Email Confirmation (fails safely if SMTP is not configured)
            try:
                send_mail(
                    subject=f"CivicResolve: Complaint Registered [{complaint.complaint_id}]",
                    message=(
                        f"Dear {request.user.first_name or request.user.username},\n\n"
                        f"Your civic complaint has been successfully registered on CivicResolve.\n\n"
                        f"Complaint Reference: {complaint.complaint_id}\n"
                        f"Title: {complaint.title}\n"
                        f"Department: {complaint.department.department_name}\n"
                        f"Priority: {complaint.get_priority_display()}\n"
                        f"Location: {complaint.location}\n\n"
                        f"You can track the progress of your complaint at any time by logging in to the portal.\n\n"
                        f"Regards,\n"
                        f"CivicResolve Resolution Team"
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[request.user.email] if request.user.email else [],
                    fail_silently=True,
                )
            except Exception as e:
                print("Email dispatch notice:", e)

            messages.success(
                request,
                f"Complaint submitted successfully. Complaint Reference: {complaint.complaint_id}"
            )
            return redirect("track_complaint", complaint_id=complaint.complaint_id)
        else:
            messages.error(request, "Unable to submit the complaint. Please correct the errors below.")
    else:
        form = ComplaintForm(initial={"contact_phone": request.user.phone})

    return render(
        request,
        "complaints/complaint_create.html",
        {
            "form": form,
            "categories": ComplaintCategory.objects.filter(
                is_active=True, department__is_active=True
            ).select_related("department"),
        },
    )


def _apply_complaint_filters(request, queryset):
    """Shared search, status, priority, category, sorting, and pagination helper."""
    search = request.GET.get("search", "").strip()
    status = request.GET.get("status", "").strip()
    category = request.GET.get("category", "").strip()
    priority = request.GET.get("priority", "").strip()
    sort = request.GET.get("sort", "newest").strip()

    if search:
        queryset = queryset.filter(
            Q(complaint_id__icontains=search)
            | Q(title__icontains=search)
            | Q(location__icontains=search)
        )
    if status:
        if status == "PENDING":
            queryset = queryset.filter(status__in=["PENDING", "UNDER_REVIEW"])
        else:
            queryset = queryset.filter(status=status)
    if category:
        queryset = queryset.filter(department_id=category)
    if priority:
        queryset = queryset.filter(priority=priority)

    sort_map = {
        "newest": "-created_at",
        "oldest": "created_at",
        "priority": "priority",
        "status": "status",
    }
    queryset = queryset.order_by(sort_map.get(sort, "-created_at"))
    page_obj, query_string = paginate_queryset(request, queryset, per_page=10)
    return page_obj, {
        "search": search,
        "selected_status": status,
        "selected_category": category,
        "selected_priority": priority,
        "selected_sort": sort,
        "query_string": query_string,
    }


@login_required
def my_complaints(request):
    """Citizen view of their own lodged complaints."""
    base_qs = Complaint.objects.filter(citizen=request.user).select_related(
        "department", "category", "assigned_officer"
    )
    page_obj, filter_ctx = _apply_complaint_filters(request, base_qs)
    return render(
        request,
        "complaints/my_complaints.html",
        {
            "complaints": page_obj,
            "departments": Department.objects.filter(is_active=True),
            **filter_ctx,
        },
    )


def compute_complaint_timeline(complaint):
    """Computes state progression milestones with real historical database dates."""
    history_records = complaint.history.all().order_by("changed_at")
    history_map = {}
    for h in history_records:
        history_map[h.status] = h.changed_at

    stages = [
        {"key": "PENDING", "name": "Submitted", "date": complaint.created_at},
        {"key": "UNDER_REVIEW", "name": "Under Review", "date": history_map.get("UNDER_REVIEW")},
        {"key": "ASSIGNED", "name": "Assigned", "date": complaint.assigned_date or history_map.get("ASSIGNED")},
        {"key": "IN_PROGRESS", "name": "In Progress", "date": history_map.get("IN_PROGRESS") or history_map.get("ACCEPTED")},
        {"key": "RESOLUTION_SUBMITTED", "name": "Verification", "date": history_map.get("RESOLUTION_SUBMITTED")},
        {"key": "RESOLVED", "name": "Resolved", "date": complaint.resolved_at or history_map.get("RESOLVED")},
    ]

    status_keys = [s["key"] for s in stages]
    cur_status = complaint.status
    if cur_status == "SUBMITTED":
        cur_status = "PENDING"
    elif cur_status in ("ACCEPTED", "ON_HOLD"):
        cur_status = "IN_PROGRESS"
    elif cur_status in ("REOPENED", "ESCALATED"):
        cur_status = "UNDER_REVIEW"

    if cur_status == "REJECTED":
        timeline = []
        for s in stages[:5]:
            if s["date"]:
                timeline.append({**s, "state": "completed", "symbol": "✓"})
            else:
                timeline.append({**s, "state": "upcoming", "symbol": "○"})
        timeline.append({
            "key": "REJECTED",
            "name": "Rejected",
            "date": history_map.get("REJECTED") or complaint.updated_at,
            "state": "rejected",
            "symbol": "✗"
        })
    elif cur_status in ["RESOLVED", "CLOSED"]:
        timeline = [{**s, "state": "completed", "symbol": "✓"} for s in stages]
    elif cur_status in status_keys:
        cur_idx = status_keys.index(cur_status)
        timeline = []
        for idx, s in enumerate(stages):
            if idx < cur_idx:
                timeline.append({**s, "state": "completed", "symbol": "✓"})
            elif idx == cur_idx:
                timeline.append({**s, "state": "current", "symbol": "●"})
            else:
                timeline.append({**s, "state": "upcoming", "symbol": "○"})
    else:
        timeline = [
            {**s, "state": "completed" if idx == 0 else "upcoming", "symbol": "✓" if idx == 0 else "○"}
            for idx, s in enumerate(stages)
        ]

    return timeline, history_map, history_records


def _can_view_complaint(user, complaint):
    """Return (allowed, back_url_name) for viewing, tracking, or exporting a complaint."""
    if user.role == "CITIZEN":
        return complaint.citizen_id == user.id, "my_complaints"
    if user.role == "OFFICER":
        allowed = (
            complaint.assigned_officer_id == user.id
            or (user.department_id is not None and complaint.department_id == user.department_id)
        )
        return allowed, "officer_complaints"
    if user.role == "DEPARTMENT_HEAD":
        allowed = user.department_id is not None and complaint.department_id == user.department_id
        return allowed, "department_complaints"
    if user.role == "ADMIN":
        return True, "admin_dashboard"
    return False, "dashboard"


@login_required
def complaint_detail(request, complaint_id):
    """Detailed dossier view with role-based authorization check."""
    complaint = get_object_or_404(
        Complaint.objects.select_related("citizen", "department", "category", "assigned_officer"),
        complaint_id=complaint_id
    )

    allowed, back_url = _can_view_complaint(request.user, complaint)
    if not allowed:
        messages.error(request, "Access denied. You do not have permission to view this complaint.")
        return render(request, "403.html", status=403)

    history = complaint.history.select_related("changed_by").order_by("-changed_at")
    timeline, history_map, history_records = compute_complaint_timeline(complaint)

    return render(
        request,
        "complaints/complaint_detail.html",
        {
            "complaint": complaint,
            "history": history,
            "timeline": timeline,
            "history_map": history_map,
            "back_url": back_url,
        }
    )


@login_required
def track_complaint(request, complaint_id):
    """Audit timeline tracker with actual historical database milestones."""
    complaint = get_object_or_404(
        Complaint.objects.select_related("citizen", "department", "category", "assigned_officer"),
        complaint_id=complaint_id
    )

    allowed, _ = _can_view_complaint(request.user, complaint)
    if not allowed:
        messages.error(request, "Access denied. You do not have permission to track this grievance.")
        return render(request, "403.html", status=403)

    timeline, history_map, history_records = compute_complaint_timeline(complaint)

    return render(
        request,
        "complaints/track_complaint.html",
        {
            "complaint": complaint,
            "timeline": timeline,
            "history_map": history_map,
            "history_records": history_records,
        }
    )


@login_required
def update_status(request, pk):
    """Officer status update view with remarks and proof attachment."""
    complaint = get_object_or_404(Complaint, pk=pk)

    # Authorization: assigned officer, department head of same department, or admin
    is_assigned_officer = (request.user.role == "OFFICER" and complaint.assigned_officer == request.user)
    is_dept_head = (request.user.role == "DEPARTMENT_HEAD" and complaint.department == request.user.department)
    is_admin = (request.user.role == "ADMIN")

    if not (is_assigned_officer or is_dept_head or is_admin):
        messages.error(request, "You do not have permission to update this complaint.")
        return render(request, "403.html", status=403)

    allow_close = is_dept_head or is_admin

    if request.method == "POST":
        old_status = complaint.status
        form = ComplaintStatusForm(
            request.POST,
            request.FILES,
            instance=complaint,
            allow_close=allow_close,
        )

        if form.is_valid():
            obj = form.save(commit=False)

            if obj.status in ("RESOLVED", "CLOSED") and not obj.resolved_at:
                obj.resolved_at = timezone.now()

            obj.save()

            # Record in history if status changed or remarks were provided
            remarks_text = form.cleaned_data.get("resolution_remarks", "").strip()
            ComplaintHistory.objects.create(
                complaint=obj,
                status=obj.status,
                changed_by=request.user,
                remarks=remarks_text or f"Status changed from {old_status} to {obj.get_status_display()}."
            )

            # Notify Citizen
            Notification.objects.create(
                user=obj.citizen,
                complaint=obj,
                message=f"Complaint #{obj.complaint_id} status updated to {obj.get_status_display()}."
            )

            # Send Email Notification
            try:
                send_mail(
                    subject=f"CivicResolve – Complaint Status Update [{obj.complaint_id}]",
                    message=(
                        f"Dear {obj.citizen.first_name or obj.citizen.username},\n\n"
                        f"Your complaint reference {obj.complaint_id} has been updated.\n\n"
                        f"Complaint Reference: {obj.complaint_id}\n"
                        f"Title: {obj.title}\n"
                        f"Department: {obj.department.department_name}\n"
                        f"Status: {obj.get_status_display()}\n"
                        f"Officer Remarks: {obj.resolution_remarks or 'No additional remarks provided.'}\n\n"
                        f"CivicResolve Resolution Team"
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[obj.citizen.email] if obj.citizen.email else [],
                    fail_silently=True,
                )
            except Exception as e:
                print("Email dispatch notice:", e)

            messages.success(request, f"Complaint status updated to {obj.get_status_display()} successfully.")
            return redirect("complaint_detail", complaint_id=obj.complaint_id)
        else:
            messages.error(request, "Unable to update status. Please check the form errors.")
    else:
        form = ComplaintStatusForm(instance=complaint, allow_close=allow_close)

    return render(
        request,
        "complaints/update_status.html",
        {
            "form": form,
            "complaint": complaint,
        }
    )


@login_required
def resolve_complaint(request, pk):
    """Shortcut view to directly resolve complaint with remarks and proof."""
    return update_status(request, pk)


@login_required
def assign_officer(request, pk):
    """Department Head or Admin assigns grievance to a field officer."""
    complaint = get_object_or_404(Complaint, pk=pk)

    if request.user.role not in ["ADMIN", "DEPARTMENT_HEAD"]:
        messages.error(request, "Only department heads or administrators can assign complaints.")
        return render(request, "403.html", status=403)

    if request.user.role == "DEPARTMENT_HEAD" and complaint.department != request.user.department:
        return render(request, "403.html", status=403)

    if request.method == "POST":
        form = ComplaintAssignForm(request.POST, instance=complaint)
        form.fields["assigned_officer"].queryset = CustomUser.objects.filter(
            role="OFFICER",
            department=complaint.department,
            is_active=True
        )

        if form.is_valid():
            obj = form.save(commit=False)
            obj.status = "ASSIGNED"
            obj.assigned_date = timezone.now()
            obj.save()

            ComplaintHistory.objects.create(
                complaint=obj,
                status="ASSIGNED",
                changed_by=request.user,
                remarks=f"Assigned to Officer {obj.assigned_officer.get_full_name() or obj.assigned_officer.username}."
            )

            Notification.objects.create(
                user=obj.assigned_officer,
                complaint=obj,
                message=f"Complaint #{obj.complaint_id} has been assigned to you."
            )
            Notification.objects.create(
                user=obj.citizen,
                complaint=obj,
                message=(
                    f"Officer {obj.assigned_officer.get_full_name() or obj.assigned_officer.username} "
                    f"has been assigned to your complaint #{obj.complaint_id}."
                )
            )

            try:
                send_mail(
                    subject=f"CivicResolve: Complaint Assigned [{obj.complaint_id}]",
                    message=(
                        f"Dear Officer {obj.assigned_officer.first_name or obj.assigned_officer.username},\n\n"
                        f"A new civic complaint has been assigned to you for inspection and resolution.\n\n"
                        f"Complaint Reference: {obj.complaint_id}\n"
                        f"Title: {obj.title}\n"
                        f"Department: {obj.department.department_name}\n"
                        f"Priority: {obj.get_priority_display()}\n\n"
                        f"Please investigate and take necessary action.\n\n"
                        f"CivicResolve Portal"
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[obj.assigned_officer.email] if obj.assigned_officer.email else [],
                    fail_silently=True,
                )
            except Exception as e:
                print("Email dispatch notice:", e)

            messages.success(request, f"Officer assigned successfully to Complaint #{obj.complaint_id}.")
            return redirect("complaint_detail", complaint_id=obj.complaint_id)
    else:
        form = ComplaintAssignForm(instance=complaint)
        form.fields["assigned_officer"].queryset = CustomUser.objects.filter(
            role="OFFICER",
            department=complaint.department,
            is_active=True
        )

    return render(
        request,
        "complaints/assign_officer.html",
        {
            "form": form,
            "complaint": complaint,
        }
    )


@login_required
def department_complaints(request):
    """Department head view of all grievances in their department."""
    if request.user.role not in ["DEPARTMENT_HEAD", "ADMIN"]:
        return render(request, "403.html", status=403)

    if request.user.role == "DEPARTMENT_HEAD":
        base_qs = Complaint.objects.filter(
            department=request.user.department
        ).select_related("citizen", "category", "assigned_officer")
    else:
        base_qs = Complaint.objects.all().select_related(
            "citizen", "department", "category", "assigned_officer"
        )

    page_obj, filter_ctx = _apply_complaint_filters(request, base_qs)
    return render(
        request,
        "complaints/department_complaints.html",
        {"complaints": page_obj, **filter_ctx},
    )


@login_required
def officer_complaints(request):
    """Officer worklist of grievances assigned to them."""
    if request.user.role != "OFFICER":
        return redirect("dashboard")

    base_qs = Complaint.objects.filter(
        assigned_officer=request.user
    ).select_related("citizen", "department", "category")
    page_obj, filter_ctx = _apply_complaint_filters(request, base_qs)
    return render(
        request,
        "complaints/officer_complaints.html",
        {"complaints": page_obj, **filter_ctx},
    )


@login_required
def submit_feedback(request, complaint_id):
    """Citizen rating and feedback for resolved or closed grievances."""
    complaint = get_object_or_404(
        Complaint,
        complaint_id=complaint_id,
        citizen=request.user,
        status__in=["RESOLVED", "CLOSED"],
    )

    if request.method == "POST":
        form = ComplaintFeedbackForm(request.POST, instance=complaint)
        if form.is_valid():
            form.save()
            messages.success(request, "Thank you for your feedback! Your rating helps improve civic service quality.")
            return redirect("complaint_detail", complaint_id=complaint.complaint_id)
    else:
        form = ComplaintFeedbackForm(instance=complaint)

    return render(
        request,
        "complaints/feedback.html",
        {
            "form": form,
            "complaint": complaint,
        }
    )


@login_required
def reopen_complaint(request, pk):
    """Citizen can request reopening via POST if unsatisfied with resolution."""
    complaint = get_object_or_404(
        Complaint,
        pk=pk,
        citizen=request.user
    )

    if request.method != "POST":
        messages.warning(request, "Please use the reopen action button to submit a reopen request.")
        return redirect("complaint_detail", complaint_id=complaint.complaint_id)

    if complaint.status in ["RESOLVED", "CLOSED", "REJECTED"]:
        old_status = complaint.status
        complaint.status = "UNDER_REVIEW"
        complaint.save()

        ComplaintHistory.objects.create(
            complaint=complaint,
            status="UNDER_REVIEW",
            changed_by=request.user,
            remarks=f"Citizen requested reopening after {old_status}."
        )

        Notification.objects.create(
            user=request.user,
            complaint=complaint,
            message=f"Grievance #{complaint.complaint_id} has been reopened for further review."
        )
        if complaint.assigned_officer:
            Notification.objects.create(
                user=complaint.assigned_officer,
                complaint=complaint,
                message=f"Grievance #{complaint.complaint_id} was reopened by the citizen for further review."
            )
        for head in CustomUser.objects.filter(role="DEPARTMENT_HEAD", department=complaint.department, is_active=True):
            Notification.objects.create(
                user=head,
                complaint=complaint,
                message=f"Grievance #{complaint.complaint_id} was reopened by the citizen."
            )

        messages.info(request, f"Grievance #{complaint.complaint_id} has been reopened for review.")

    return redirect("complaint_detail", complaint_id=complaint.complaint_id)


@login_required
def complaint_pdf(request, complaint_id):
    """Generate and download certified grievance summary report as PDF."""
    complaint = get_object_or_404(
        Complaint.objects.select_related("citizen", "department", "category", "assigned_officer"),
        complaint_id=complaint_id
    )

    allowed, _ = _can_view_complaint(request.user, complaint)
    if not allowed:
        messages.error(request, "Access denied. You do not have permission to download this dossier.")
        return render(request, "403.html", status=403)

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
        f"Department: {complaint.department.department_name}",
        f"Subject: {complaint.title}",
        f"Location: {complaint.location}",
        f"Urgency / Priority: {complaint.get_priority_display()}",
        f"Current Status: {complaint.get_status_display()}",
        f"Lodged Date: {complaint.created_at.strftime('%d-%m-%Y %I:%M %p')}",
        f"Last Updated: {complaint.updated_at.strftime('%d-%m-%Y %I:%M %p')}",
    ]

    if complaint.assigned_officer:
        fields.append(f"Designated Officer: {complaint.assigned_officer.get_full_name() or complaint.assigned_officer.username}")

    if complaint.resolved_at:
        fields.append(f"Resolution Date: {complaint.resolved_at.strftime('%d-%m-%Y %I:%M %p')}")

    if complaint.resolution_remarks:
        fields.append(f"Resolution Remarks: {complaint.resolution_remarks}")

    for line in fields:
        p.drawString(50, y, line)
        y -= 24

    p.line(50, y - 10, 550, y - 10)
    p.setFont("Helvetica-Oblique", 9)
    p.drawString(50, y - 30, "Generated via CivicResolve Portal • System Verified Record")

    p.save()
    return response