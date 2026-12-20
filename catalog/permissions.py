from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsReadOnlyOrAdminUser(BasePermission):
    """Allow public catalog reads while keeping every write staff-only."""

    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or bool(
            request.user and request.user.is_authenticated and request.user.is_staff
        )
