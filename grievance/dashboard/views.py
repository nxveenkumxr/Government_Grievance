import csv
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.http import HttpResponse
from django.db.models import Q

from complaints.models import Complaint
from departments.models import Department
from grivance.pagination import paginate_queryset


User = get_user_model()


def _sanitize_csv_cell(value):
    """Prevent CSV formula injection in spreadsheet exports."""
    text = str(value or "")
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


def home_page(request):
    """Public CivicResolve Landing Page"""
    total_complaints = Complaint.objects.count()
    resolved_complaints = Complaint.objects.filter(status="RESOLVED").count()
    in_progress_complaints = Complaint.objects.filter(status__in=["ASSIGNED", "IN_PROGRESS"]).count()
    return render(request, "home.html", {
        "is_home_page": True,
        "total_complaints": total_complaints,
        "resolved_complaints": resolved_complaints,
        "in_progress_complaints": in_progress_complaints,
    })


@login_required
def citizen_dashboard(request):
    """Citizen Service Console"""
    if request.user.role != "CITIZEN":
        return redirect("dashboard")

    total = Complaint.objects.filter(citizen=request.user).count()
    pending = Complaint.objects.filter(citizen=request.user, status__in=["PENDING", "UNDER_REVIEW"]).count()
    assigned = Complaint.objects.filter(citizen=request.user, status="ASSIGNED").count()
    progress = Complaint.objects.filter(citizen=request.user, status="IN_PROGRESS").count()
    resolved = Complaint.objects.filter(citizen=request.user, status="RESOLVED").count()

    recent_complaints = Complaint.objects.filter(
        citizen=request.user
    ).select_related("department", "assigned_officer").order_by("-created_at")[:5]

    context = {
        "total": total,
        "pending": pending,
        "assigned": assigned,
        "progress": progress,
        "resolved": resolved,
        "recent_complaints": recent_complaints,
    }
    return render(request, "dashboard/citizen_dashboard.html", context)


@login_required
def officer_dashboard(request):
    """Officer Grievance Console"""
    if request.user.role != "OFFICER":
        return redirect("dashboard")

    assigned_complaints = Complaint.objects.filter(
        assigned_officer=request.user
    ).select_related("citizen", "department").order_by("-created_at")

    total = assigned_complaints.count()
    assigned_count = assigned_complaints.filter(status__in=["ASSIGNED", "PENDING"]).count()
    under_review = assigned_complaints.filter(status="UNDER_REVIEW").count()
    in_progress = assigned_complaints.filter(status="IN_PROGRESS").count()
    resolved = assigned_complaints.filter(status="RESOLVED").count()

    return render(
        request,
        "dashboard/officer_dashboard.html",
        {
            "assigned_complaints": assigned_complaints,
            "total": total,
            "pending": assigned_count,
            "assigned": assigned_count,
            "under_review": under_review,
            "in_progress": in_progress,
            "resolved": resolved,
        }
    )


@login_required
def home(request):
    # Role-based redirection router
    if request.user.role == "CITIZEN":
        return citizen_dashboard(request)
    elif request.user.role == "ADMIN":
        return redirect("admin_dashboard")
    elif request.user.role == "OFFICER":
        return officer_dashboard(request)

    # Department Head
    # Department Head
    elif request.user.role == "DEPARTMENT_HEAD":

        department = request.user.department

        department_complaints = Complaint.objects.filter(
            department=department
        ).order_by("-created_at")

        total = department_complaints.count()

        pending = department_complaints.filter(
            status="PENDING"
        ).count()

        assigned = department_complaints.filter(
            status="ASSIGNED"
        ).count()

        in_progress = department_complaints.filter(
            status="IN_PROGRESS"
        ).count()

        resolved = department_complaints.filter(
            status="RESOLVED"
        ).count()

        rejected = department_complaints.filter(
            status="REJECTED"
        ).count()

        closed = department_complaints.filter(
            status="CLOSED"
        ).count()

        return render(
            request,
            "dashboard/department_dashboard.html",
            {
                "department": department,
                "department_complaints": department_complaints,
                "total": total,
                "pending": pending,
                "assigned": assigned,
                "in_progress": in_progress,
                "resolved": resolved,
                "rejected": rejected,
                "closed": closed,
            }
        )

    # Unknown Role
    return redirect("login")

@login_required
def admin_dashboard(request):

    if request.user.role != "ADMIN":
        return redirect("dashboard")

    departments = Department.objects.all()

    # Department-wise complaint data
    department_names = []
    department_complaints = []

    for department in departments:
        department_names.append(
            department.department_name
        )

        department_complaints.append(
            Complaint.objects.filter(
                department=department
            ).count()
        )

    # Department-wise summary
    department_summary = []

    for department in departments:

        total = Complaint.objects.filter(
            department=department
        ).count()

        pending = Complaint.objects.filter(
            department=department,
            status="PENDING"
        ).count()

        resolved = Complaint.objects.filter(
            department=department,
            status="RESOLVED"
        ).count()

        department_summary.append({
            "name": department.department_name,
            "total": total,
            "pending": pending,
            "resolved": resolved,
        })

    # Recent complaints
    recent_complaints = Complaint.objects.select_related(
        "department", "citizen"
    ).order_by("-created_at")[:5]

    # Recent users
    recent_users = User.objects.order_by("-date_joined")[:5]

    context = {

        "total_users": User.objects.count(),

        "total_departments": Department.objects.count(),

        "total_complaints": Complaint.objects.count(),

        "pending": Complaint.objects.filter(
            status="PENDING"
        ).count(),

        "assigned": Complaint.objects.filter(
            status="ASSIGNED"
        ).count(),

        "progress": Complaint.objects.filter(
            status="IN_PROGRESS"
        ).count(),

        "in_progress": Complaint.objects.filter(
            status="IN_PROGRESS"
        ).count(),

        "resolved": Complaint.objects.filter(
            status="RESOLVED"
        ).count(),

        "rejected": Complaint.objects.filter(
            status="REJECTED"
        ).count(),

        "closed": Complaint.objects.filter(
            status="CLOSED"
        ).count(),

        "department_names": department_names,

        "department_complaints": department_complaints,

        "recent_complaints": recent_complaints,

        "recent_users": recent_users,

        "department_summary": department_summary,
    }

    return render(
        request,
        "dashboard/admin_dashboard.html",
        context
    )

@login_required
def manage_users(request):
    """Redirect legacy dashboard user route to canonical user management."""
    if request.user.role != "ADMIN":
        return render(request, "403.html", status=403)
    return redirect("manage_users")


@login_required
def reports(request):
    """Department Head / Admin complaint summary report."""
    if request.user.role not in ("ADMIN", "DEPARTMENT_HEAD"):
        return render(request, "403.html", status=403)

    from_date = request.GET.get("from_date")
    to_date = request.GET.get("to_date")

    if request.user.role == "DEPARTMENT_HEAD":
        complaints = Complaint.objects.filter(department=request.user.department)
        departments = Department.objects.filter(pk=request.user.department_id)
    else:
        complaints = Complaint.objects.all()
        departments = Department.objects.all()

    if from_date:
        complaints = complaints.filter(
            created_at__date__gte=from_date
        )

    if to_date:
        complaints = complaints.filter(
            created_at__date__lte=to_date
        )

    # Complaint counts
    total_complaints = complaints.count()

    pending = complaints.filter(
        status="PENDING"
    ).count()

    assigned = complaints.filter(
        status="ASSIGNED"
    ).count()

    in_progress = complaints.filter(
        status="IN_PROGRESS"
    ).count()

    resolved = complaints.filter(
        status="RESOLVED"
    ).count()

    rejected = complaints.filter(
        status="REJECTED"
    ).count()

    closed = complaints.filter(
        status="CLOSED"
    ).count()

    # Department-wise report
    department_summary = []

    for department in departments:

        department_complaints = complaints.filter(
            department=department
        )

        total = department_complaints.count()

        pending_count = department_complaints.filter(
            status="PENDING"
        ).count()

        resolved_count = department_complaints.filter(
            status="RESOLVED"
        ).count()

        department_summary.append({
            "name": department.department_name,
            "total": total,
            "pending": pending_count,
            "resolved": resolved_count,
        })

    context = {
        "total_complaints": total_complaints,
        "pending": pending,
        "assigned": assigned,
        "in_progress": in_progress,
        "resolved": resolved,
        "rejected": rejected,
        "closed": closed,
        "department_summary": department_summary,
    }

    return render(
        request,
        "dashboard/reports.html",
        context
    )


@login_required
def export_excel(request):
    """Export scoped complaints to safe CSV for Admin or Department Head."""
    if request.user.role not in ("ADMIN", "DEPARTMENT_HEAD"):
        return render(request, "403.html", status=403)

    if request.user.role == "DEPARTMENT_HEAD":
        complaints = Complaint.objects.filter(department=request.user.department)
    else:
        complaints = Complaint.objects.all()

    from_date = request.GET.get("from_date")
    to_date = request.GET.get("to_date")
    if from_date:
        complaints = complaints.filter(created_at__date__gte=from_date)
    if to_date:
        complaints = complaints.filter(created_at__date__lte=to_date)

    complaints = complaints.select_related("department").order_by("-created_at")

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="complaints_report.csv"'

    writer = csv.writer(response)
    writer.writerow([
        "Complaint ID",
        "Title",
        "Department",
        "Status",
        "Priority",
        "Created Date",
    ])

    for complaint in complaints:
        writer.writerow([
            _sanitize_csv_cell(complaint.complaint_id),
            _sanitize_csv_cell(complaint.title),
            _sanitize_csv_cell(complaint.department.department_name),
            _sanitize_csv_cell(complaint.status),
            _sanitize_csv_cell(complaint.priority),
            complaint.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        ])

    return response
@login_required
def search_complaints(request):

    query = request.GET.get("q")
    department_id = request.GET.get("department")
    status = request.GET.get("status")
    priority = request.GET.get("priority")

    # Admin - all complaints
    if request.user.role == "ADMIN":

        complaints = Complaint.objects.all()

    # Citizen - only their complaints
    elif request.user.role == "CITIZEN":

        complaints = Complaint.objects.filter(
            citizen=request.user
        )

    # Officer - only assigned complaints
    elif request.user.role == "OFFICER":

        complaints = Complaint.objects.filter(
            assigned_officer=request.user
        )

    # Department Head - only department complaints
    elif request.user.role == "DEPARTMENT_HEAD":

        complaints = Complaint.objects.filter(
            department=request.user.department
        )

    else:

        complaints = Complaint.objects.none()

    if query:
        complaints = complaints.filter(
            Q(title__icontains=query) |
            Q(complaint_id__icontains=query)
        )

    if department_id:
        complaints = complaints.filter(
            department_id=department_id
        )

    if status:
        complaints = complaints.filter(
            status=status
        )

    if priority:
        complaints = complaints.filter(
            priority=priority
        )

    sort = request.GET.get("sort", "newest")
    sort_map = {"newest": "-created_at", "oldest": "created_at", "priority": "priority", "status": "status"}
    complaints = complaints.select_related("department", "category").order_by(sort_map.get(sort, "-created_at"))
    page_obj, query_string = paginate_queryset(request, complaints, per_page=10)

    departments = Department.objects.all()

    return render(
        request,
        "dashboard/search_complaints.html",
        {
            "complaints": page_obj,
            "departments": departments,
            "selected_sort": sort,
            "query_string": query_string,
        }
    )
@login_required
def delete_user(request, user_id):
    """Admin-only user deletion via POST with self-protection."""
    if request.user.role != "ADMIN":
        return render(request, "403.html", status=403)

    user = get_object_or_404(User, id=user_id)

    if user == request.user:
        messages.warning(request, "You cannot delete your own administrator account.")
        return redirect("manage_users")

    if request.method == "POST":
        user.delete()
        messages.success(request, "User account deleted.")

    return redirect("manage_users")