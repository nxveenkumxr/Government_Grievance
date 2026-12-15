import re
from django import forms
from departments.models import ComplaintCategory, Department
from .models import Complaint


class ComplaintForm(forms.ModelForm):
    """Form for submitting a public grievance with optional category and attachment."""

    class Meta:
        model = Complaint
        fields = [
            "department",
            "category",
            "title",
            "location",
            "contact_phone",
            "description",
            "priority",
            "image",
        ]
        widgets = {
            "department": forms.Select(attrs={"class": "form-select"}),
            "category": forms.Select(attrs={"class": "form-select"}),
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Brief summary of the issue (e.g., Streetlight broken on Main Road)",
                }
            ),
            "location": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Exact locality, street name, ward number, or landmark",
                }
            ),
            "contact_phone": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "10-digit mobile number",
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 5,
                    "placeholder": "Describe your civic issue in detail...",
                }
            ),
            "priority": forms.Select(attrs={"class": "form-select"}),
            "image": forms.FileInput(
                attrs={"class": "form-control", "accept": ".png,.jpg,.jpeg,.webp,.pdf"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].queryset = Department.objects.filter(is_active=True)
        self.fields["category"].queryset = ComplaintCategory.objects.filter(
            is_active=True
        ).select_related("department")
        self.fields["category"].required = False
        self.fields["contact_phone"].required = False

    def clean_contact_phone(self):
        phone = (self.cleaned_data.get("contact_phone") or "").strip()
        if not phone:
            return ""
        digits = re.sub(r"\D", "", phone)
        if len(digits) < 10 or len(digits) > 15:
            raise forms.ValidationError("Please enter a valid phone number (10 to 15 digits).")
        return digits

    def clean(self):
        cleaned_data = super().clean()
        department = cleaned_data.get("department")
        category = cleaned_data.get("category")
        if category and department and category.department_id != department.id:
            self.add_error(
                "category",
                "Selected category does not belong to the chosen department.",
            )
        return cleaned_data


class ComplaintAssignForm(forms.ModelForm):
    """Form for assigning an active department officer to a complaint."""

    class Meta:
        model = Complaint
        fields = ["assigned_officer"]
        widgets = {
            "assigned_officer": forms.Select(attrs={"class": "form-select"}),
        }


class ComplaintStatusForm(forms.ModelForm):
    """Form for updating complaint progress, resolution remarks, and supporting documents."""

    OFFICER_STATUS_CHOICES = [
        ("UNDER_REVIEW", "Under Review"),
        ("IN_PROGRESS", "In Progress"),
        ("RESOLVED", "Resolved"),
        ("REJECTED", "Rejected"),
    ]

    SUPERVISOR_STATUS_CHOICES = OFFICER_STATUS_CHOICES + [
        ("CLOSED", "Closed"),
    ]

    status = forms.ChoiceField(
        choices=OFFICER_STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = Complaint
        fields = [
            "status",
            "resolution_remarks",
            "resolved_image",
        ]
        widgets = {
            "resolution_remarks": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "Enter official investigation findings, action taken, or reason for resolution/rejection...",
                }
            ),
            "resolved_image": forms.FileInput(
                attrs={"class": "form-control", "accept": ".png,.jpg,.jpeg,.webp,.pdf"}
            ),
        }

    def __init__(self, *args, allow_close=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = (
            self.SUPERVISOR_STATUS_CHOICES if allow_close else self.OFFICER_STATUS_CHOICES
        )


class ComplaintFeedbackForm(forms.ModelForm):
    """Form for citizen rating and feedback after complaint resolution."""

    class Meta:
        model = Complaint
        fields = ["feedback_rating", "feedback_comment"]
        widgets = {
            "feedback_rating": forms.Select(
                choices=[
                    (1, "1 - Very Poor"),
                    (2, "2 - Poor"),
                    (3, "3 - Average"),
                    (4, "4 - Good"),
                    (5, "5 - Excellent"),
                ]
            ),
            "feedback_comment": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Enter your feedback...",
                }
            ),
        }

    def clean_feedback_rating(self):
        rating = self.cleaned_data.get("feedback_rating")
        if rating is None or not (1 <= rating <= 5):
            raise forms.ValidationError("Rating must be between 1 and 5.")
        return rating
