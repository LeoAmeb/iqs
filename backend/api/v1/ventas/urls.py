from django.urls import path
from rest_framework.routers import DefaultRouter

from api.v1.ventas.views import (
    ConfiguracionCotizacionView,
    CotizacionItemViewSet,
    CotizacionViewSet,
    LogoCotizacionView,
    PedidoViewSet,
    ProduccionViewSet,
)

router = DefaultRouter()
router.register("cotizaciones", CotizacionViewSet, basename="cotizacion")
router.register("cotizacion-items", CotizacionItemViewSet, basename="cotizacion-item")
router.register("pedidos", PedidoViewSet, basename="pedido")
router.register("produccion", ProduccionViewSet, basename="produccion")

urlpatterns = [
    path(
        "configuracion-cotizacion/",
        ConfiguracionCotizacionView.as_view(),
        name="configuracion-cotizacion",
    ),
    path(
        "configuracion-cotizacion/logo/",
        LogoCotizacionView.as_view(),
        name="configuracion-cotizacion-logo",
    ),
    *router.urls,
]
