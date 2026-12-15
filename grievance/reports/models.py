from django.conf import settings
from django.db import models


class Announcement(models.Model):
    """Official public or role-targeted portal announcement."""

    TARGET_CHOICES = (
        ("ALL", "All Users"),
        ("CITIZEN", "Citizens"),
        ("OFFICER", "Officers"),
        ("DEPARTMENT_HEAD", "Department Heads"),
    )

    title = models.CharField(max_length=200)
    body = models.TextField()
    target_role = models.CharField(max_length=20, choices=TARGET_CHOICES, default="ALL")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="announcements_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class HelpFAQ(models.Model):
    """Help and FAQ entry supporting English and Tamil text."""

    question = models.CharField(max_length=255)
    answer = models.TextField()
    question_ta = models.CharField(max_length=255, blank=True)
    answer_ta = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_order", "id"]

    def __str__(self):
        return self.question


class SystemAuditLog(models.Model):
    """Immutable administrative and security action audit trail."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=100)
    target_type = models.CharField(max_length=60, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    detail = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["action", "created_at"]),
        ]

    def __str__(self):
        return f"{self.action} ({self.target_type}:{self.target_id})"
