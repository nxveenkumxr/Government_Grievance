from django.db import models


class Department(models.Model):
    """Government department responsible for resolving civic grievances."""

    department_name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["department_name"]

    def __str__(self):
        return self.department_name


class ComplaintCategory(models.Model):
    """Specific grievance category belonging to a government department."""

    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name="categories",
    )
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("department", "name")
        ordering = ["name"]
        verbose_name_plural = "Complaint Categories"

    def __str__(self):
        return f"{self.name} ({self.department.department_name})"


class ComplaintSubcategory(models.Model):
    """Specific sub-issue under a ComplaintCategory with optional routing override."""

    category = models.ForeignKey(
        ComplaintCategory,
        on_delete=models.CASCADE,
        related_name="subcategories",
    )
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    routed_department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="routed_subcategories",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("category", "name")
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.category.name})"


class SLAPolicy(models.Model):
    """Department + Priority SLA resolution and escalation deadline configuration."""

    PRIORITY_CHOICES = (
        ("LOW", "Low"),
        ("MEDIUM", "Medium"),
        ("HIGH", "High"),
        ("EMERGENCY", "Emergency"),
    )

    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name="sla_policies",
    )
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES)
    resolution_hours = models.PositiveIntegerField(default=48)
    escalation_hours = models.PositiveIntegerField(default=72)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("department", "priority")
        ordering = ["department__department_name", "priority"]

    def __str__(self):
        return f"SLA({self.department.department_name} - {self.priority}: {self.resolution_hours}h)"
