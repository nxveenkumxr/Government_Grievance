"""
URL configuration for grivance project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve as media_serve
from django.shortcuts import redirect


from accounts import views as accounts_views
from dashboard import views as dashboard_views
from complaints import views as complaints_views

urlpatterns = [
    # Top-Level Clean URLs
    path('', dashboard_views.home_page, name='home'),
    path('register/', accounts_views.register, name='register'),
    path('login/', accounts_views.login_view, name='login'),
    path('logout/', accounts_views.logout_view, name='logout'),
    path('dashboard/', dashboard_views.home, name='dashboard'),
    path('officer/dashboard/', dashboard_views.officer_dashboard, name='officer_dashboard'),
    path('officer/complaints/<str:complaint_id>/', complaints_views.complaint_detail, name='officer_complaint_manage'),
    path('admin-dashboard/', dashboard_views.admin_dashboard, name='admin_dashboard'),

    # Admin Site
    path('admin/', admin.site.urls),

    # App Namespaces / Sub-paths
    path('accounts/', include('accounts.urls')),
    path('complaints/', include('complaints.urls')),
    path('dashboard/', include('dashboard.urls')),
    path('departments/', include('departments.urls')),
    path('officers/', include('officers.urls')),
    path('notifications/', include('notifications.urls')),
    path('reports/', include('reports.urls')),
    path('api/v1/', include('api.urls')),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )
elif not getattr(settings, "USE_CLOUD_MEDIA", False):
    urlpatterns += [
        re_path(r"^media/(?P<path>.*)$", media_serve, {"document_root": settings.MEDIA_ROOT}),
    ]
