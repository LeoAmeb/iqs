from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.agenda.models import DIAS_SEMANA, CapacidadSemanal, DiaNoLaborable

MAX_DIAS_CALENDARIO = 62
MAX_DIAS_CONSULTA = 730


class CapacidadSemanalSerializer(serializers.ModelSerializer):
    class Meta:
        model = CapacidadSemanal
        fields = list(DIAS_SEMANA)


class DiaNoLaborableSerializer(serializers.ModelSerializer):
    class Meta:
        model = DiaNoLaborable
        fields = ["id", "fecha", "motivo"]
        read_only_fields = ["id"]


class DiaNoLaborableCreateSerializer(serializers.Serializer):
    """Alta de una fecha o de un rango (`fecha` a `hasta`), por ejemplo vacaciones."""

    fecha = serializers.DateField()
    hasta = serializers.DateField(required=False, allow_null=True)
    motivo = serializers.CharField(max_length=120, allow_blank=True, default="")

    def validate(self, attrs: dict) -> dict:
        dias = ((attrs.get("hasta") or attrs["fecha"]) - attrs["fecha"]).days
        if dias < 0:
            raise serializers.ValidationError({"hasta": ["Debe ser posterior a la fecha inicial."]})
        if dias >= MAX_DIAS_CALENDARIO:
            raise serializers.ValidationError(
                {"hasta": [f"El rango máximo es de {MAX_DIAS_CALENDARIO} días."]}
            )
        return attrs

    @transaction.atomic
    def create(self, validated_data: dict) -> list[DiaNoLaborable]:
        inicio = validated_data["fecha"]
        fin = validated_data.get("hasta") or inicio
        return [
            DiaNoLaborable.objects.update_or_create(
                fecha=inicio + timedelta(days=n), defaults={"motivo": validated_data["motivo"]}
            )[0]
            for n in range((fin - inicio).days + 1)
        ]


class FechaDesdeSerializer(serializers.Serializer):
    desde = serializers.DateField()


class RangoCalendarioSerializer(serializers.Serializer):
    """Parámetros de consulta del calendario."""

    desde = serializers.DateField()
    hasta = serializers.DateField()

    def validate(self, attrs: dict) -> dict:
        dias = (attrs["hasta"] - attrs["desde"]).days
        if dias < 0:
            raise serializers.ValidationError({"hasta": ["Debe ser posterior a `desde`."]})
        if dias >= MAX_DIAS_CALENDARIO:
            raise serializers.ValidationError(
                {"hasta": [f"El rango máximo es de {MAX_DIAS_CALENDARIO} días."]}
            )
        return attrs


class ConsultaDisponibilidadSerializer(serializers.Serializer):
    """Parámetros de consulta de disponibilidad."""

    fecha = serializers.DateField()
    horas = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=Decimal("0"), default=0
    )
    listo_dia_antes = serializers.BooleanField(default=False)
    excluir_pedido = serializers.IntegerField(required=False, min_value=1)

    def validate_fecha(self, value):
        if abs(value - timezone.localdate()) > timedelta(days=MAX_DIAS_CONSULTA):
            raise serializers.ValidationError("La fecha está fuera del rango permitido.")
        return value


class DisponibilidadSerializer(serializers.Serializer):
    fecha = serializers.DateField()
    laborable = serializers.BooleanField()
    motivo = serializers.CharField()
    pasada = serializers.BooleanField()
    nivel = serializers.CharField()
    capacidad = serializers.FloatField()
    horas_ocupadas = serializers.FloatField()
    horas_disponibles = serializers.FloatField()
    entregas = serializers.IntegerField()
    cabe = serializers.BooleanField()
    inicio_sugerido = serializers.DateField(allow_null=True)
    siguiente_fecha = serializers.DateField(allow_null=True)
    pedidos_sin_horas = serializers.IntegerField()


class EntregaSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    folio = serializers.IntegerField()
    nombre_cliente = serializers.CharField()
    estatus = serializers.CharField()
    fecha_entrega = serializers.DateField()
    hora_entrega = serializers.TimeField(allow_null=True)
    listo_dia_antes = serializers.BooleanField()
    horas_pendientes = serializers.FloatField()
    sin_horas = serializers.BooleanField()
    a_tiempo = serializers.BooleanField()
    inicio = serializers.DateField(allow_null=True)


class TrabajoSerializer(serializers.Serializer):
    pedido_id = serializers.IntegerField()
    folio = serializers.IntegerField()
    nombre_cliente = serializers.CharField()
    fecha_entrega = serializers.DateField()
    horas = serializers.FloatField()
    es_inicio = serializers.BooleanField()


class DiaCalendarioSerializer(serializers.Serializer):
    fecha = serializers.DateField()
    laborable = serializers.BooleanField()
    motivo = serializers.CharField()
    nivel = serializers.CharField()
    capacidad = serializers.FloatField()
    horas_ocupadas = serializers.FloatField()
    entregas = EntregaSerializer(many=True)
    trabajos = TrabajoSerializer(many=True)
