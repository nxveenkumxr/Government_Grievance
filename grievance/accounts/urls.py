from django.urls import path
from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("department-dashboard/", views.department_dashboard, name="department_dashboard"),
    path("manage-users/", views.manage_users, name="manage_users"),
    path("manage-users/<int:pk>/edit/", views.edit_user, name="edit_user"),
    path("profile/", views.profile_settings, name="profile_settings"),
]
