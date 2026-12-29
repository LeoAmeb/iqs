from rest_framework.permissions import BasePermission

from apps.ventas.constants import Permissions


class PuedeAgendar(BasePermission):
    """Quien cotiza o edita pedidos puede consultar la disponibilidad de una fecha."""

    def has_permission(self, request, view) -> bool:
        return request.user.is_authenticated and (
            request.user.has_perm(Permissions.COTIZACIONES_CREATE)
            or request.user.has_perm(Permissions.PEDIDOS_EDIT)
        )
