from django import forms
from .models import ComplaintCategory, Department


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ["department_name", "description"]
        widgets = {
            "department_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Public Health & Sanitation"}
            ),
            "description": forms.Textarea(
                attrs={"class": "form-control", "rows": 2, "placeholder": "Department scope and responsibilities"}
            ),
        }


class ComplaintCategoryForm(forms.ModelForm):
    class Meta:
        model = ComplaintCategory
        fields = ["department", "name", "description"]
        widgets = {
            "department": forms.Select(attrs={"class": "form-select"}),
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Broken Footpath"}
            ),
            "description": forms.Textarea(
                attrs={"class": "form-control", "rows": 2, "placeholder": "Optional category description"}
            ),
        }
