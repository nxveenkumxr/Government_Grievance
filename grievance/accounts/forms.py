import re
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import CustomUser

User = get_user_model()


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(
        max_length=30,
        required=True,
        label="First Name",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Enter your first name",
            "id": "id_first_name"
        })
    )
    last_name = forms.CharField(
        max_length=30,
        required=True,
        label="Last Name",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Enter your last name",
            "id": "id_last_name"
        })
    )
    username = forms.CharField(
        max_length=150,
        required=True,
        label="Username",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Choose a username",
            "id": "id_username"
        })
    )
    email = forms.EmailField(
        required=True,
        label="Email Address",
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "placeholder": "name@example.com",
            "id": "id_email"
        })
    )
    phone = forms.CharField(
        max_length=15,
        required=True,
        label="Phone Number",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "10-digit mobile number",
            "id": "id_phone"
        })
    )

    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "username",
            "email",
            "phone",
        ]

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "").strip()
        digits = re.sub(r"\D", "", phone)
        if len(digits) < 10 or len(digits) > 15:
            raise forms.ValidationError("Please enter a valid phone number (10 to 15 digits).")
        if User.objects.filter(phone=phone).exists() or User.objects.filter(phone=digits).exists():
            raise forms.ValidationError("An account with this phone number already exists.")
        return digits

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already taken. Please choose another.")
        return username

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = "CITIZEN"
        user.department = None
        if commit:
            user.save()
        return user



from django import forms
from .models import CustomUser


class AdminUserUpdateForm(forms.ModelForm):

    class Meta:
        model = CustomUser

        fields = [
            "role",
            "department",
            "is_active",
        ]

        widgets = {
            "role": forms.Select(
                attrs={"class": "form-select"}
            ),

            "department": forms.Select(
                attrs={"class": "form-select"}
            ),

            "is_active": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
        }


    def clean(self):

        cleaned_data = super().clean()

        role = cleaned_data.get("role")
        department = cleaned_data.get("department")

        # Officer / Department Head must have department
        if role in ["OFFICER", "DEPARTMENT_HEAD"]:

            if not department:

                self.add_error(
                    "department",
                    "Department is required for Officer and Department Head."
                )

        return cleaned_data


class ProfileUpdateForm(forms.ModelForm):
    """Form allowing authenticated users to update their contact profile."""

    class Meta:
        model = CustomUser
        fields = ["first_name", "last_name", "email", "phone"]
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
        }

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()
        if not email:
            raise forms.ValidationError("Email address is required.")
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "").strip()
        digits = re.sub(r"\D", "", phone)
        if len(digits) < 10 or len(digits) > 15:
            raise forms.ValidationError("Please enter a valid phone number (10 to 15 digits).")
        if (
            User.objects.filter(phone=digits).exclude(pk=self.instance.pk).exists()
            or User.objects.filter(phone=phone).exclude(pk=self.instance.pk).exists()
        ):
            raise forms.ValidationError("An account with this phone number already exists.")
        return digits