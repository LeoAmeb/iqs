from django.urls import path
from rest_framework.routers import DefaultRouter

from api.v1.agenda.views import (
    CalendarioView,
    CapacidadSemanalView,
    DiaNoLaborableViewSet,
    DisponibilidadView,
)

router = DefaultRouter()
router.register("dias-no-laborables", DiaNoLaborableViewSet, basename="dia-no-laborable")

urlpatterns = [
    path("calendario/", CalendarioView.as_view(), name="agenda-calendario"),
    path("disponibilidad/", DisponibilidadView.as_view(), name="agenda-disponibilidad"),
    path("capacidad/", CapacidadSemanalView.as_view(), name="agenda-capacidad"),
    *router.urls,
]
