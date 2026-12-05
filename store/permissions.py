"""Права доступа для каталога."""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAdminOrReadOnly(BasePermission):
    """Чтение разрешено всем, изменение — только администраторам."""

    def has_permission(self, request, view):
        """Проверяет право на выполнение запроса."""
        return request.method in SAFE_METHODS or bool(
            request.user and request.user.is_staff
        )
