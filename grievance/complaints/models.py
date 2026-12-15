import os
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from departments.models import ComplaintCategory, ComplaintSubcategory, Department


ALLOWED_ATTACHMENT_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
ALLOWED_MEDIA_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf", ".mp4", ".mov", ".webm"}
MAX_ATTACHMENT_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_VIDEO_SIZE_BYTES = 20 * 1024 * 1024  # 20 MB


def validate_attachment_file(file_obj):
    """Validate uploaded complaint/resolution attachments (JPG, PNG, WEBP, PDF up to 5MB)."""
    if not file_obj:
        return
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_ATTACHMENT_EXTENSIONS:
        raise ValidationError(
            "Unsupported file format. Allowed formats: JPG, JPEG, PNG, WEBP, PDF."
        )
    if file_obj.size > MAX_ATTACHMENT_SIZE_BYTES:
        raise ValidationError("File size must not exceed 5 MB.")


def validate_multi_media_file(file_obj):
    """Validate evidence photos/PDF (5 MB) or video evidence (MP4/MOV/WEBM up to 20 MB)."""
    if not file_obj:
        return
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_MEDIA_EXTENSIONS:
        raise ValidationError(
            "Unsupported file format. Allowed: JPG, JPEG, PNG, WEBP, PDF, MP4, MOV, WEBM."
        )
    limit = MAX_VIDEO_SIZE_BYTES if ext in {".mp4", ".mov", ".webm"} else MAX_ATTACHMENT_SIZE_BYTES
    if file_obj.size > limit:
        raise ValidationError("Media exceeds size limit (5 MB images/PDF, 20 MB video).")


class Complaint(models.Model):
    """Public civic grievance record and resolution lifecycle state."""

    STATUS_CHOICES = [
        ("SUBMITTED", "Submitted"),
        ("PENDING", "Pending"),
        ("UNDER_REVIEW", "Under Review"),
        ("ASSIGNED", "Assigned"),
        ("ACCEPTED", "Accepted"),
        ("IN_PROGRESS", "In Progress"),
        ("ON_HOLD", "On Hold"),
        ("RESOLUTION_SUBMITTED", "Resolution Submitted"),
        ("RESOLVED", "Resolved"),
        ("REJECTED", "Rejected"),
        ("REOPENED", "Reopened"),
        ("ESCALATED", "Escalated"),
        ("CLOSED", "Closed"),
    ]

    PRIORITY_CHOICES = [
        ("LOW", "Low"),
        ("MEDIUM", "Medium"),
        ("HIGH", "High"),
        ("EMERGENCY", "Emergency"),
    ]

    complaint_id = models.CharField(max_length=20, unique=True, blank=True)

    citizen = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="citizen_complaints",
    )

    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name="complaints",
    )

    category = models.ForeignKey(
        ComplaintCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="complaints",
    )

    subcategory = models.ForeignKey(
        ComplaintSubcategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="complaints",
    )

    assigned_officer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_complaints",
    )

    title = models.CharField(max_length=200)
    description = models.TextField()
    location = models.CharField(max_length=255)
    district = models.CharField(max_length=100, blank=True)
    taluk = models.CharField(max_length=100, blank=True)
    village_town = models.CharField(max_length=120, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    contact_phone = models.CharField(max_length=15, blank=True)

    image = models.FileField(
        upload_to="complaints/",
        blank=True,
        null=True,
        validators=[validate_attachment_file],
    )

    priority = models.CharField(
        max_length=20,
        choices=PRIORITY_CHOICES,
        default="MEDIUM",
    )

    status = models.CharField(
        max_length=32,
        choices=STATUS_CHOICES,
        default="PENDING",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    assigned_date = models.DateTimeField(null=True, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    is_overdue = models.BooleanField(default=False)
    escalated_at = models.DateTimeField(null=True, blank=True)
    client_uuid = models.CharField(max_length=64, unique=True, null=True, blank=True)
    duplicate_of = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="linked_duplicates",
    )

    resolution_remarks = models.TextField(blank=True)

    resolved_image = models.FileField(
        upload_to="resolutions/",
        blank=True,
        null=True,
        validators=[validate_attachment_file],
    )

    resolved_at = models.DateTimeField(null=True, blank=True)

    feedback_rating = models.IntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )

    feedback_comment = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["priority"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return self.complaint_id or f"Complaint #{self.pk}"

    def is_image_attachment(self):
        """Return True if the complainant attachment is an image file."""
        return _is_image_name(self.image.name) if self.image else False

    def is_resolved_image_attachment(self):
        """Return True if the resolution proof attachment is an image file."""
        return _is_image_name(self.resolved_image.name) if self.resolved_image else False

    def save(self, *args, **kwargs):
        if not self.complaint_id:
            with transaction.atomic():
                super().save(*args, **kwargs)
                candidate = f"GRV{self.pk:06d}"
                if Complaint.objects.filter(complaint_id=candidate).exclude(pk=self.pk).exists():
                    candidate = f"GRV{self.pk:06d}X"
                self.complaint_id = candidate
                Complaint.objects.filter(pk=self.pk).update(complaint_id=self.complaint_id)
                return
        super().save(*args, **kwargs)


def _is_image_name(filename):
    ext = os.path.splitext(filename)[1].lower()
    return ext in {".jpg", ".jpeg", ".png", ".webp"}


class ComplaintHistory(models.Model):
    """Immutable audit log entry for every complaint status transition."""

    complaint = models.ForeignKey(
        Complaint,
        on_delete=models.CASCADE,
        related_name="history",
    )

    status = models.CharField(
        max_length=32,
        choices=Complaint.STATUS_CHOICES,
    )

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    changed_at = models.DateTimeField(auto_now_add=True)
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["-changed_at"]

    def __str__(self):
        return f"{self.complaint.complaint_id} - {self.status}"


class ComplaintAttachment(models.Model):
    """Multiple citizen, before-work, after-work photos, videos, and resolution docs."""

    MEDIA_TYPES = (
        ("PHOTO", "Photograph"),
        ("VIDEO", "Video"),
        ("DOCUMENT", "Document"),
    )
    STAGES = (
        ("EVIDENCE", "Citizen Evidence"),
        ("BEFORE_WORK", "Before Work"),
        ("AFTER_WORK", "After Work"),
        ("RESOLUTION_DOC", "Resolution Document"),
    )

    complaint = models.ForeignKey(
        Complaint,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    file = models.FileField(upload_to="attachments/", validators=[validate_multi_media_file])
    media_type = models.CharField(max_length=16, choices=MEDIA_TYPES, default="PHOTO")
    stage = models.CharField(max_length=24, choices=STAGES, default="EVIDENCE")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    caption = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.complaint.complaint_id} [{self.stage}/{self.media_type}]"


class OfficerAssignment(models.Model):
    """Assignment dispatch & officer accept/reject response audit trail."""

    ASSIGNMENT_STATUS = (
        ("PENDING_ACCEPTANCE", "Pending Acceptance"),
        ("ACCEPTED", "Accepted"),
        ("REJECTED", "Rejected"),
    )

    complaint = models.ForeignKey(
        Complaint,
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    officer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="officer_assignments",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dispatched_assignments",
    )
    status = models.CharField(max_length=24, choices=ASSIGNMENT_STATUS, default="PENDING_ACCEPTANCE")
    reason = models.TextField(blank=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.complaint.complaint_id} -> {self.officer.username} ({self.status})"
