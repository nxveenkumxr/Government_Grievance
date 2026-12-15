from django.conf import settings
from django.db import models
from django.contrib.auth.models import AbstractUser

from departments.models import Department


class CustomUser(AbstractUser):

    ROLE_CHOICES = (
        ('ADMIN', 'Admin'),
        ('DEPARTMENT_HEAD', 'Department Head'),
        ('OFFICER', 'Officer'),
        ('CITIZEN', 'Citizen'),
    )

    phone = models.CharField(max_length=15, unique=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return self.username


class PasswordResetOTP(models.Model):
    """Hashed OTP token supporting password recovery and account verification."""

    PURPOSE_CHOICES = (
        ("RESET", "Password Reset"),
        ("VERIFY", "Account Verification"),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="otp_codes",
    )
    otp_hash = models.CharField(max_length=128)
    purpose = models.CharField(max_length=16, choices=PURPOSE_CHOICES, default="RESET")
    channel = models.CharField(max_length=16, default="EMAIL")
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "purpose", "is_used"]),
        ]

    def __str__(self):
        return f"OTP({self.user.username}, {self.purpose})"

