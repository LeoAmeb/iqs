from datetime import date
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

DIAS_SEMANA = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")


def _campo_horas(default: int) -> models.DecimalField:
    return models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=default,
        validators=[MinValueValidator(Decimal("0"))],
    )


class CapacidadSemanal(models.Model):
    """Horas de trabajo disponibles por día de la semana. Registro único; 0 = no laborable."""

    lunes = _campo_horas(8)
    martes = _campo_horas(8)
    miercoles = _campo_horas(8)
    jueves = _campo_horas(8)
    viernes = _campo_horas(8)
    sabado = _campo_horas(4)
    domingo = _campo_horas(0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["pk"]
        verbose_name = "Capacidad semanal"
        verbose_name_plural = "Capacidad semanal"

    def __str__(self) -> str:
        return "Capacidad semanal"

    @classmethod
    def get(cls) -> "CapacidadSemanal":
        obj, creado = cls.objects.get_or_create(pk=1)
        # Relee para que los defaults recién creados sean Decimal y no int
        if creado:
            obj.refresh_from_db()
        return obj

    def horas_para(self, fecha: date) -> Decimal:
        return getattr(self, DIAS_SEMANA[fecha.weekday()])


class DiaNoLaborable(models.Model):
    """Fecha puntual sin trabajo: festivos, vacaciones, etc."""

    fecha = models.DateField(unique=True)
    motivo = models.CharField(max_length=120, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["fecha"]
        verbose_name = "Día no laborable"
        verbose_name_plural = "Días no laborables"

    def __str__(self) -> str:
        return f"{self.fecha:%Y-%m-%d} {self.motivo}".strip()
