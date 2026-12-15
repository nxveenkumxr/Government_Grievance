from django.conf import settings
from django.db import models


class CitizenProfile(models.Model):
    """Extended profile metadata for citizen accounts (address, locale, verification)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="citizen_profile",
    )
    profile_photo = models.FileField(upload_to="profiles/", null=True, blank=True)
    address_line = models.CharField(max_length=255, blank=True)
    district = models.CharField(max_length=100, blank=True)
    taluk = models.CharField(max_length=100, blank=True)
    village_town = models.CharField(max_length=120, blank=True)
    pincode = models.CharField(max_length=12, blank=True)
    preferred_language = models.CharField(max_length=5, default="en")
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"CitizenProfile({self.user.username})"
