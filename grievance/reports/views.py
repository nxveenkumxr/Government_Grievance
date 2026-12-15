import csv
from django.http import HttpResponse
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.utils import timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
)

from complaints.models import Complaint
from departments.models import Department
from grivance.pagination import paginate_queryset


def _sanitize_csv_cell(value):
    text = str(value or "")
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


def _filter_report_complaints(request):
    """Shared filter extractor for admin reports, CSV export, and PDF export."""
    selected_department = request.GET.get("department", "")
    selected_status = request.GET.get("status", "")
    selected_priority = request.GET.get("priority", "")
    from_date = request.GET.get("from_date", "")
    to_date = request.GET.get("to_date", "")
    search = request.GET.get("search", "").strip()

    complaints = Complaint.objects.select_related("citizen", "department").all()

    if selected_department:
        complaints = complaints.filter(department_id=selected_department)
    if selected_status:
        complaints = complaints.filter(status=selected_status)
    if selected_priority:
        complaints = complaints.filter(priority=selected_priority)
    if from_date:
        complaints = complaints.filter(created_at__date__gte=from_date)
    if to_date:
        complaints = complaints.filter(created_at__date__lte=to_date)
    if search:
        complaints = complaints.filter(complaint_id__icontains=search)

    filters = {
        "selected_department": selected_department,
        "selected_status": selected_status,
        "selected_priority": selected_priority,
        "from_date": from_date,
        "to_date": to_date,
        "search": search,
    }
    return complaints.order_by("-created_at"), filters


@login_required
def admin_reports(request):
    """Executive report dashboard for Admins."""
    if request.user.role != "ADMIN":
        return render(request, "403.html", status=403)

    complaints, filters = _filter_report_complaints(request)
    departments = Department.objects.all()

    department_data = [
        {
            "department": department,
            "count": complaints.filter(department=department).count(),
        }
        for department in departments
    ]

    page_obj, query_string = paginate_queryset(request, complaints, per_page=15)

    context = {
        "total": complaints.count(),
        "pending": complaints.filter(status="PENDING").count(),
        "assigned": complaints.filter(status="ASSIGNED").count(),
        "progress": complaints.filter(status="IN_PROGRESS").count(),
        "resolved": complaints.filter(status="RESOLVED").count(),
        "rejected": complaints.filter(status="REJECTED").count(),
        "low": complaints.filter(priority="LOW").count(),
        "medium": complaints.filter(priority="MEDIUM").count(),
        "high": complaints.filter(priority="HIGH").count(),
        "emergency": complaints.filter(priority="EMERGENCY").count(),
        "departments": departments,
        "department_data": department_data,
        "complaints": page_obj,
        "query_string": query_string,
        **filters,
    }
    return render(request, "reports/admin_reports.html", context)


@login_required
def export_complaints_csv(request):
    """Export filtered complaints to CSV (Admin only)."""
    if request.user.role != "ADMIN":
        return render(request, "403.html", status=403)

    complaints, _ = _filter_report_complaints(request)

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="complaints_report.csv"'

    writer = csv.writer(response)
    writer.writerow([
        "Complaint ID",
        "Citizen",
        "Title",
        "Department",
        "Status",
        "Priority",
        "Created Date",
    ])

    for complaint in complaints:
        writer.writerow([
            _sanitize_csv_cell(complaint.complaint_id),
            _sanitize_csv_cell(complaint.citizen.username),
            _sanitize_csv_cell(complaint.title),
            _sanitize_csv_cell(complaint.department.department_name),
            _sanitize_csv_cell(complaint.get_status_display()),
            _sanitize_csv_cell(complaint.get_priority_display()),
            complaint.created_at.strftime("%d-%m-%Y"),
        ])

    return response


@login_required
def export_complaints_pdf(request):
    """Export filtered complaints to landscape A4 PDF (Admin only)."""
    if request.user.role != "ADMIN":
        return render(request, "403.html", status=403)

    complaints, _ = _filter_report_complaints(request)

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="complaints_report.pdf"'

    doc = SimpleDocTemplate(
        response,
        pagesize=landscape(A4),
        rightMargin=1 * cm,
        leftMargin=1 * cm,
        topMargin=1 * cm,
        bottomMargin=1 * cm,
    )

    styles = getSampleStyleSheet()
    elements = [
        Paragraph("Government Grievance Management System", styles["Title"]),
        Spacer(1, 8),
        Paragraph("Admin Complaint Report", styles["Heading2"]),
        Spacer(1, 6),
        Paragraph(
            f"Generated: {timezone.localtime().strftime('%d-%m-%Y %I:%M %p')}",
            styles["Normal"],
        ),
        Spacer(1, 15),
    ]

    data = [[
        "Complaint ID",
        "Citizen",
        "Title",
        "Department",
        "Status",
        "Priority",
        "Created Date",
    ]]

    for complaint in complaints:
        data.append([
            complaint.complaint_id,
            complaint.citizen.username,
            complaint.title,
            complaint.department.department_name,
            complaint.get_status_display(),
            complaint.get_priority_display(),
            complaint.created_at.strftime("%d-%m-%Y"),
        ])

    if not complaints.exists():
        data.append(["No complaints found.", "", "", "", "", "", ""])

    table = Table(
        data,
        repeatRows=1,
        colWidths=[3 * cm, 3.5 * cm, 5 * cm, 4 * cm, 3 * cm, 3 * cm, 3 * cm],
    )
    table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
        ])
    )

    elements.append(table)
    doc.build(elements)
    return response
