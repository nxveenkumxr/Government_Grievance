from rest_framework.permissions import BasePermission


class _RolePermission(BasePermission):
    allowed_roles = ()

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.role in self.allowed_roles
        )


class IsAdminRole(_RolePermission):
    allowed_roles = ("ADMIN",)


class IsDepartmentHeadRole(_RolePermission):
    allowed_roles = ("DEPARTMENT_HEAD",)


class IsOfficerRole(_RolePermission):
    allowed_roles = ("OFFICER",)


class IsCitizenRole(_RolePermission):
    allowed_roles = ("CITIZEN",)


class IsSupervisorRole(_RolePermission):
    allowed_roles = ("ADMIN", "DEPARTMENT_HEAD")


class IsStaffOrAdminRole(_RolePermission):
    allowed_roles = ("ADMIN", "DEPARTMENT_HEAD", "OFFICER")


class CanAccessComplaint(BasePermission):
    """Object-level RBAC permission for viewing or tracking a complaint."""

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.role == "ADMIN" or obj.citizen_id == user.id:
            return True
        if user.role == "OFFICER":
            return obj.assigned_officer_id == user.id or (
                user.department_id is not None and obj.department_id == user.department_id
            )
        if user.role == "DEPARTMENT_HEAD":
            return user.department_id is not None and obj.department_id == user.department_id
        return False
