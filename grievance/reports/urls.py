from django.urls import path
from . import views

urlpatterns = [
    path("",views.admin_reports,name="admin_reports"),
    path("export/csv/",views.export_complaints_csv,name="export_complaints_csv"),
    path("export/pdf/",views.export_complaints_pdf,name="export_complaints_pdf"),

]