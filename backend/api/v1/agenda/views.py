from collections import defaultdict
from datetime import timedelta

from django.db.models import F
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from api.v1.agenda.permissions import PuedeAgendar
from api.v1.agenda.serializers import (
    CapacidadSemanalSerializer,
    ConsultaDisponibilidadSerializer,
    DiaCalendarioSerializer,
    DiaNoLaborableCreateSerializer,
    DiaNoLaborableSerializer,
    DisponibilidadSerializer,
    FechaDesdeSerializer,
    RangoCalendarioSerializer,
)
from api.v1.users.permissions import IsAdminOrSuperuser, require_permission
from apps.agenda.models import CapacidadSemanal, DiaNoLaborable
from apps.agenda.servicios import Agenda
from apps.ventas.constants import Permissions
from apps.ventas.models import EstatusPedido, Pedido


@extend_schema(
    tags=["Agenda"],
    description="Entregas, producción y nivel de carga por día (máximo 62 días).",
    parameters=[RangoCalendarioSerializer],
    responses=DiaCalendarioSerializer(many=True),
)
class CalendarioView(APIView):
    permission_classes = [require_permission(Permissions.PEDIDOS_VIEW)]

    def get(self, request):
        consulta = RangoCalendarioSerializer(data=request.query_params)
        consulta.is_valid(raise_exception=True)
        desde, hasta = consulta.validated_data["desde"], consulta.validated_data["hasta"]

        agenda = Agenda()
        planes = {plan.pedido.pk: plan for plan in agenda.planes}

        trabajos = defaultdict(list)
        for plan in agenda.planes:
            for dia, horas in plan.asignaciones.items():
                trabajos[dia].append(
                    {
                        "pedido_id": plan.pedido.pk,
                        "folio": plan.pedido.folio,
                        "nombre_cliente": plan.pedido.nombre_cliente,
                        "fecha_entrega": plan.pedido.fecha_entrega,
                        "horas": horas,
                        "es_inicio": dia == plan.inicio,
                    }
                )

        entregas = defaultdict(list)
        pedidos = (
            Pedido.objects.filter(deleted_at__isnull=True, fecha_entrega__range=(desde, hasta))
            .exclude(estatus=EstatusPedido.CANCELADO)
            .order_by("fecha_entrega", F("hora_entrega").asc(nulls_last=True), "folio")
        )
        for pedido in pedidos:
            plan = planes.get(pedido.pk)
            entregas[pedido.fecha_entrega].append(
                {
                    "id": pedido.pk,
                    "folio": pedido.folio,
                    "nombre_cliente": pedido.nombre_cliente,
                    "estatus": pedido.estatus,
                    "fecha_entrega": pedido.fecha_entrega,
                    "hora_entrega": pedido.hora_entrega,
                    "listo_dia_antes": pedido.listo_dia_antes,
                    "horas_pendientes": plan.horas if plan else 0,
                    "sin_horas": plan.sin_horas if plan else False,
                    "a_tiempo": not plan or plan.horas_fuera_de_tiempo <= 0,
                    "inicio": plan.inicio if plan else None,
                }
            )

        fechas = [desde + timedelta(days=n) for n in range((hasta - desde).days + 1)]
        dias = [
            {
                "fecha": fecha,
                "laborable": agenda.es_laborable(fecha),
                "motivo": agenda.motivo_descanso(fecha),
                "nivel": agenda.nivel(fecha),
                "capacidad": agenda.capacidad(fecha),
                "horas_ocupadas": agenda.ocupadas(fecha),
                "entregas": entregas[fecha],
                "trabajos": trabajos[fecha],
            }
            for fecha in fechas
        ]
        return Response(DiaCalendarioSerializer(dias, many=True).data)


@extend_schema(
    tags=["Agenda"],
    description="Indica si un trabajo cabe antes de una fecha de entrega y sugiere otra si no.",
    parameters=[ConsultaDisponibilidadSerializer],
    responses=DisponibilidadSerializer,
)
class DisponibilidadView(APIView):
    permission_classes = [PuedeAgendar]

    def get(self, request):
        consulta = ConsultaDisponibilidadSerializer(data=request.query_params)
        consulta.is_valid(raise_exception=True)
        datos = consulta.validated_data
        resultado = Agenda(excluir_pedido=datos.get("excluir_pedido")).disponibilidad(
            datos["fecha"], datos["horas"], datos["listo_dia_antes"]
        )
        return Response(DisponibilidadSerializer(resultado).data)


@extend_schema(tags=["Agenda"], responses=CapacidadSemanalSerializer)
class CapacidadSemanalView(APIView):
    """GET / PATCH /agenda/capacidad/ — solo admin."""

    permission_classes = [IsAdminOrSuperuser]

    def get(self, request):
        return Response(CapacidadSemanalSerializer(CapacidadSemanal.get()).data)

    @extend_schema(request=CapacidadSemanalSerializer)
    def patch(self, request):
        serializer = CapacidadSemanalSerializer(
            CapacidadSemanal.get(), data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


@extend_schema(tags=["Agenda"])
class DiaNoLaborableViewSet(ModelViewSet):
    """Fechas especiales sin trabajo — solo admin."""

    queryset = DiaNoLaborable.objects.all()
    serializer_class = DiaNoLaborableSerializer
    permission_classes = [IsAdminOrSuperuser]
    # Catálogo corto: la pantalla de configuración necesita la lista completa
    pagination_class = None
    http_method_names = ["get", "post", "delete", "head", "options"]

    def get_queryset(self):
        qs = super().get_queryset()
        # ?desde=YYYY-MM-DD oculta las fechas que ya pasaron
        desde = self.request.query_params.get("desde")
        if desde:
            consulta = FechaDesdeSerializer(data={"desde": desde})
            consulta.is_valid(raise_exception=True)
            qs = qs.filter(fecha__gte=consulta.validated_data["desde"])
        return qs

    @extend_schema(
        description="Da de alta una fecha o un rango. Si una fecha ya existe, actualiza su motivo.",
        request=DiaNoLaborableCreateSerializer,
        responses={201: DiaNoLaborableSerializer(many=True)},
    )
    def create(self, request, *args, **kwargs):
        serializer = DiaNoLaborableCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dias = serializer.save()
        return Response(
            DiaNoLaborableSerializer(dias, many=True).data, status=status.HTTP_201_CREATED
        )
