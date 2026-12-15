from django.shortcuts import render,redirect
from .forms import RegisterForm
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import get_user_model
from django.db.models import Q
from departments.models import Department
from grivance.pagination import paginate_queryset

from django.shortcuts import render, redirect, get_object_or_404
from .forms import AdminUserUpdateForm, ProfileUpdateForm


User = get_user_model()

def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Account created successfully! You can now sign in.")
            return redirect("login")
    else:
        form = RegisterForm()

    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        identifier = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        username_to_auth = identifier
        if "@" in identifier:
            user_by_email = User.objects.filter(email__iexact=identifier).first()
            if user_by_email:
                username_to_auth = user_by_email.username

        user = authenticate(
            request,
            username=username_to_auth,
            password=password
        )

        if user is not None:
            if not user.is_active:
                messages.error(request, "This account is currently deactivated. Please contact an administrator.")
                return render(request, "accounts/login.html")

            login(request, user)
            messages.success(request, f"Welcome back, {user.first_name or user.username}!")

            if user.role == "ADMIN":
                return redirect("admin_dashboard")
            elif user.role == "OFFICER":
                return redirect("officer_dashboard")
            elif user.role == "DEPARTMENT_HEAD":
                return redirect("dashboard")
            else:
                return redirect("dashboard")
        else:
            messages.error(
                request,
                "Invalid username/email or password. Please try again."
            )

    return render(
        request,
        "accounts/login.html"
    )


def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out successfully.")
    return redirect("login")


@login_required
def admin_dashboard(request):
    return redirect("admin_dashboard")


@login_required
def department_dashboard(request):
    return redirect("dashboard")


@login_required
def officer_dashboard(request):
    return redirect("dashboard")


@login_required
def citizen_dashboard(request):
    return redirect("dashboard")


@login_required
def manage_users(request):

    if request.user.role != "ADMIN":
        return render(request, "403.html", status=403)

    users = User.objects.all()

    # Get filters
    search = request.GET.get("search", "").strip()
    role = request.GET.get("role", "")
    department = request.GET.get("department", "")
    status = request.GET.get("status", "")


    total_users = User.objects.count()

    total_citizens = User.objects.filter(
        role="CITIZEN"
    ).count()

    total_officers = User.objects.filter(
    role="OFFICER"
    ).count()

    total_heads = User.objects.filter(
    role="DEPARTMENT_HEAD"
    ).count()

    # Search username / email
    if search:
        users = users.filter(
            Q(username__icontains=search) |
            Q(email__icontains=search)
        )

    # Role filter
    if role:
        users = users.filter(role=role)

    # Department filter
    if department:
        users = users.filter(
            department_id=department
        )

    # Active / Inactive filter
    if status == "active":
        users = users.filter(is_active=True)

    elif status == "inactive":
        users = users.filter(is_active=False)

    users = users.select_related("department").order_by("-date_joined")
    page_obj, query_string = paginate_queryset(request, users, per_page=12)

    departments = Department.objects.all()

    context = {
        "users": page_obj,
        "departments": departments,
        "query_string": query_string,

        "search": search,
        "selected_role": role,
        "selected_department": department,
        "selected_status": status,

        "total_users": total_users,
        "total_citizens": total_citizens,
        "total_officers": total_officers,
        "total_heads": total_heads,

    }

    return render(
        request,
        "accounts/manage_users.html",
        context
    )
@login_required
def edit_user(request, pk):

    # Admin only
    if request.user.role != "ADMIN":
        return render(
            request,
            "403.html",
            status=403
        )

    user_obj = get_object_or_404(
        User,
        pk=pk
    )

    if request.method == "POST":

        form = AdminUserUpdateForm(
            request.POST,
            instance=user_obj
        )

        if form.is_valid():

            user = form.save(commit=False)

            # ---------------------------------
            # Protect logged-in admin account
            # ---------------------------------

            if user_obj.pk == request.user.pk:

                # Admin cannot change own role
                user.role = "ADMIN"

                # Admin cannot deactivate own account
                user.is_active = True

            # ---------------------------------
            # Department handling
            # ---------------------------------

            if user.role in ["CITIZEN", "ADMIN"]:
                user.department = None

            user.save()

            messages.success(
                request,
                "User updated successfully."
            )

            return redirect("manage_users")

    else:

        form = AdminUserUpdateForm(
            instance=user_obj
        )

    return render(
        request,
        "accounts/edit_user.html",
        {
            "form": form,
            "user_obj": user_obj,
        }
    )


@login_required
def profile_settings(request):
    """Profile editing and password change page for all authenticated roles."""
    profile_form = ProfileUpdateForm(instance=request.user)
    password_form = PasswordChangeForm(request.user)

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "profile":
            profile_form = ProfileUpdateForm(request.POST, instance=request.user)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, "Profile details updated successfully.")
                return redirect("profile_settings")
            messages.error(request, "Please correct the profile errors below.")
        elif action == "password":
            password_form = PasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Password changed successfully.")
                return redirect("profile_settings")
            messages.error(request, "Please correct the password errors below.")

    return render(
        request,
        "accounts/profile.html",
        {
            "profile_form": profile_form,
            "password_form": password_form,
        },
    )