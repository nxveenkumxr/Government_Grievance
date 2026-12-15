from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ComplaintCategoryForm, DepartmentForm
from .models import ComplaintCategory, Department


@login_required
def manage_departments(request):
    """Admin-only view to create and toggle departments and complaint categories."""
    if request.user.role != "ADMIN":
        return render(request, "403.html", status=403)

    dept_form = DepartmentForm()
    cat_form = ComplaintCategoryForm()

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add_department":
            dept_form = DepartmentForm(request.POST)
            if dept_form.is_valid():
                dept_form.save()
                messages.success(request, "Department added successfully.")
                return redirect("manage_departments")
            messages.error(request, "Could not add department. Check the errors below.")
        elif action == "add_category":
            cat_form = ComplaintCategoryForm(request.POST)
            if cat_form.is_valid():
                cat_form.save()
                messages.success(request, "Complaint category added successfully.")
                return redirect("manage_departments")
            messages.error(request, "Could not add category. Check the errors below.")
        elif action == "toggle_department":
            dept = get_object_or_404(Department, pk=request.POST.get("department_id"))
            dept.is_active = not dept.is_active
            dept.save(update_fields=["is_active"])
            messages.info(
                request,
                f"Department '{dept.department_name}' marked {'Active' if dept.is_active else 'Inactive'}.",
            )
            return redirect("manage_departments")
        elif action == "toggle_category":
            cat = get_object_or_404(ComplaintCategory, pk=request.POST.get("category_id"))
            cat.is_active = not cat.is_active
            cat.save(update_fields=["is_active"])
            messages.info(
                request,
                f"Category '{cat.name}' marked {'Active' if cat.is_active else 'Inactive'}.",
            )
            return redirect("manage_departments")

    departments = Department.objects.annotate(
        complaint_count=Count("complaints", distinct=True),
        category_count=Count("categories", distinct=True),
    ).order_by("department_name")

    selected_dept = request.GET.get("department", "")
    categories = ComplaintCategory.objects.select_related("department").order_by(
        "department__department_name", "name"
    )
    if selected_dept:
        categories = categories.filter(department_id=selected_dept)

    return render(
        request,
        "departments/manage_departments.html",
        {
            "departments": departments,
            "categories": categories,
            "dept_form": dept_form,
            "cat_form": cat_form,
            "selected_dept": selected_dept,
        },
    )
