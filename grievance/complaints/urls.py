from django.urls import path
from . import views

urlpatterns = [
    # Primary Complaint URLs
    path("", views.my_complaints, name="complaints_home"),
    path("create/", views.complaint_create, name="complaint_create"),
    path("my/", views.my_complaints, name="my_complaints"),
    path("detail/<str:complaint_id>/", views.complaint_detail, name="complaint_detail"),
    path("track/<str:complaint_id>/", views.track_complaint, name="track_complaint"),

    # Officer & Department Actions (placed before <str:complaint_id>/ catch-all)
    path("status/<int:pk>/", views.update_status, name="update_status"),
    path("resolve/<int:pk>/", views.resolve_complaint, name="resolve_complaint"),
    path("assign/<int:pk>/", views.assign_officer, name="assign_officer"),
    path("department/", views.department_complaints, name="department_complaints"),
    path("officer/", views.officer_complaints, name="officer_complaints"),

    # Citizen Utilities
    path("pdf/<str:complaint_id>/", views.complaint_pdf, name="complaint_pdf"),
    path("feedback/<str:complaint_id>/", views.submit_feedback, name="submit_feedback"),
    path("reopen/<int:pk>/", views.reopen_complaint, name="reopen_complaint"),

    # Direct ID Shortcuts (must remain last so static slugs are not shadowed)
    path("<str:complaint_id>/", views.complaint_detail, name="complaint_detail_direct"),
    path("<str:complaint_id>/track/", views.track_complaint, name="track_complaint_direct"),
]
