from django.contrib import admin
from .models import Department, ComplaintCategory


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("id", "department_name", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("department_name",)


@admin.register(ComplaintCategory)
class ComplaintCategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "department", "is_active", "created_at")
    list_filter = ("department", "is_active")
    search_fields = ("name", "department__department_name")
