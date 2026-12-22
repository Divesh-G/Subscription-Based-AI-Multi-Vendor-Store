"""Role-based permission classes shared by every app.

Each class allows a request only when the user is logged in AND has the
matching role. A logged-in user with the wrong role gets 403 Forbidden; an
anonymous user gets 401 Unauthorized (DRF decides this from the auth header).
"""
from rest_framework.permissions import BasePermission


class HasRole(BasePermission):
    """Base class: subclasses set `role` to one of User.Role."""

    role = None

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == self.role)


class IsAdmin(HasRole):
    """Only users with role = admin."""

    role = "admin"


class IsVendor(HasRole):
    """Only users with role = vendor."""

    role = "vendor"


class IsCustomer(HasRole):
    """Only users with role = customer."""

    role = "customer"


class IsApprovedVendor(IsVendor):
    """Vendor whose shop the admin has approved (Vendor.status = active)."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        shop = getattr(request.user, "vendor", None)
        return shop is not None and shop.status == "active"
