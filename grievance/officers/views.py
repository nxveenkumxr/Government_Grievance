from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q
from django.shortcuts import render

from departments.models import Department

User = get_user_model()


@login_required
def officer_performance(request):
    """Officer roster and workload/resolution analytics for Admins and Department Heads."""
    if request.user.role not in ("ADMIN", "DEPARTMENT_HEAD"):
        return render(request, "403.html", status=403)

    selected_department = request.GET.get("department", "")
    officers_qs = User.objects.filter(role="OFFICER").select_related("department")

    if request.user.role == "DEPARTMENT_HEAD":
        officers_qs = officers_qs.filter(department=request.user.department)
        departments = Department.objects.filter(pk=request.user.department_id)
    else:
        departments = Department.objects.all()
        if selected_department:
            officers_qs = officers_qs.filter(department_id=selected_department)

    officers_qs = officers_qs.annotate(
        total_assigned=Count("assigned_complaints"),
        active_cases=Count(
            "assigned_complaints",
            filter=Q(assigned_complaints__status__in=["ASSIGNED", "UNDER_REVIEW", "IN_PROGRESS"]),
        ),
        resolved_cases=Count(
            "assigned_complaints",
            filter=Q(assigned_complaints__status__in=["RESOLVED", "CLOSED"]),
        ),
        avg_rating=Avg("assigned_complaints__feedback_rating"),
    ).order_by("department__department_name", "first_name", "username")

    officer_rows = []
    for off in officers_qs:
        rate = round((off.resolved_cases / off.total_assigned) * 100) if off.total_assigned else 0
        officer_rows.append({
            "officer": off,
            "total_assigned": off.total_assigned,
            "active_cases": off.active_cases,
            "resolved_cases": off.resolved_cases,
            "resolution_rate": rate,
            "avg_rating": round(off.avg_rating, 1) if off.avg_rating is not None else None,
        })

    return render(
        request,
        "officers/officer_performance.html",
        {
            "officer_rows": officer_rows,
            "departments": departments,
            "selected_department": selected_department,
        },
    )
