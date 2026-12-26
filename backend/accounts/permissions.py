from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import User


def _role(request):
    user = request.user
    if not (user and user.is_authenticated):
        return None
    return user.role


class IsAdmin(BasePermission):
    message = "Only Admin users may perform this action."

    def has_permission(self, request, view):
        return _role(request) == User.Role.ADMIN


class IsManager(BasePermission):
    message = "Only Manager users may perform this action."

    def has_permission(self, request, view):
        return _role(request) == User.Role.MANAGER


class IsStaff(BasePermission):
    message = "Only Staff users may perform this action."

    def has_permission(self, request, view):
        return _role(request) == User.Role.STAFF


class IsAdminOrManager(BasePermission):
    """Full access for both roles: reports, fulfilling orders."""

    message = "Only Admin or Manager users may perform this action."

    def has_permission(self, request, view):
        return _role(request) in (User.Role.ADMIN, User.Role.MANAGER)


class IsAdminOrManagerNoDelete(BasePermission):
    """Admin full access, Manager everything except delete: sales."""

    message = "Managers may not delete this."

    def has_permission(self, request, view):
        role = _role(request)
        if role == User.Role.ADMIN:
            return True
        return role == User.Role.MANAGER and request.method != "DELETE"


class IsAdminManagerOrStaff(BasePermission):
    """Full access for every role: inventory (products and stock)."""

    message = "Only Admin, Manager or Staff users may perform this action."

    def has_permission(self, request, view):
        return _role(request) in (User.Role.ADMIN, User.Role.MANAGER, User.Role.STAFF)


class IsAdminOrManagerOrStaffReadOnly(BasePermission):
    """Admin and Manager full access, Staff view-only: orders."""

    message = "Staff may only view this, not change it."

    def has_permission(self, request, view):
        role = _role(request)
        if role in (User.Role.ADMIN, User.Role.MANAGER):
            return True
        return role == User.Role.STAFF and request.method in SAFE_METHODS


class IsAdminOrManagerReadOnly(BasePermission):
    """Admin full access, Manager view-only: Staff records."""

    message = "Managers may only view this, not change it."

    def has_permission(self, request, view):
        role = _role(request)
        if role == User.Role.ADMIN:
            return True
        return role == User.Role.MANAGER and request.method in SAFE_METHODS
