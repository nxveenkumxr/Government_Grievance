from django.contrib import admin

# Register your models here.
from .models import Complaint

@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
        list_display = ("complaint_id","title","citizen","department","status","priority","created_at",)

        list_filter = ("status","priority","department",)

        search_fields = ("complaint_id","title",)