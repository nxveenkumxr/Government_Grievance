from django.conf import settings
from django.db import models


class OfficerProfile(models.Model):
    """Extended official profile for field officers and department heads."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="officer_profile",
    )
    badge_number = models.CharField(max_length=40, blank=True)
    designation = models.CharField(max_length=100, blank=True)
    profile_photo = models.FileField(upload_to="profiles/", null=True, blank=True)
    district = models.CharField(max_length=100, blank=True)
    is_available = models.BooleanField(default=True)
    max_active_cases = models.PositiveIntegerField(default=25)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"OfficerProfile({self.user.username})"


class FieldVisit(models.Model):
    """GPS-verified field inspection check-in / check-out by assigned officer."""

    complaint = models.ForeignKey(
        "complaints.Complaint",
        on_delete=models.CASCADE,
        related_name="field_visits",
    )
    officer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="field_visits",
    )
    check_in_at = models.DateTimeField(auto_now_add=True)
    check_in_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    check_in_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    check_out_at = models.DateTimeField(null=True, blank=True)
    check_out_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    check_out_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    gps_verified = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-check_in_at"]

    def __str__(self):
        return f"Visit({self.complaint.complaint_id} by {self.officer.username})"
