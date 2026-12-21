"""Strict Role-Based Access Control (RBAC) permission classes for all 9 roles."""

from rest_framework.permissions import BasePermission

from .models import UserRole


def role_permission(*allowed_roles: str):
    """Factory returning a DRF permission class allowing only specified roles."""

    class RoleCheck(BasePermission):
        message = f"Access denied. Allowed roles: {', '.join(allowed_roles)}."

        def has_permission(self, request, view):
            user = request.user
            if not user or not user.is_authenticated or not user.is_active:
                return False
            return user.role in allowed_roles

    RoleCheck.__name__ = f"Is{'Or'.join(allowed_roles)}"
    return RoleCheck


IsApplicant = role_permission(UserRole.APPLICANT)
IsRegistrar = role_permission(UserRole.REGISTRAR)
IsSchoolManager = role_permission(UserRole.SCHOOL_MANAGER)
IsInstructor = role_permission(UserRole.INSTRUCTOR)
IsExaminer = role_permission(UserRole.EXAMINER)
IsLicenseOfficer = role_permission(UserRole.LICENSE_OFFICER)
IsAccountant = role_permission(UserRole.ACCOUNTANT)
IsTrafficPolice = role_permission(UserRole.TRAFFIC_POLICE)
IsSystemAdmin = role_permission(UserRole.ADMIN)

IsApplicantOrRegistrar = role_permission(UserRole.APPLICANT, UserRole.REGISTRAR, UserRole.ADMIN)
IsSchoolStaff = role_permission(
    UserRole.REGISTRAR, UserRole.SCHOOL_MANAGER, UserRole.INSTRUCTOR, UserRole.ADMIN
)
IsTransportOfficeStaff = role_permission(
    UserRole.EXAMINER, UserRole.LICENSE_OFFICER, UserRole.ACCOUNTANT, UserRole.ADMIN
)
IsVerifier = role_permission(
    UserRole.TRAFFIC_POLICE, UserRole.LICENSE_OFFICER, UserRole.EXAMINER, UserRole.ADMIN
)
