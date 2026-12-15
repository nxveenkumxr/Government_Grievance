from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="dashboard"),
    path("citizen/", views.citizen_dashboard, name="citizen_dashboard"),
    path("officer/", views.officer_dashboard, name="officer_dashboard"),
    path("admin/", views.admin_dashboard, name="admin_dashboard"),
    path("reports/", views.reports, name="reports"),
    path("reports/export/", views.export_excel, name="export_excel"),
    path("complaints/search/", views.search_complaints, name="search_complaints"),
    path("users/", views.manage_users, name="dashboard_manage_users"),
    path("users/delete/<int:user_id>/", views.delete_user, name="delete_user"),
]
