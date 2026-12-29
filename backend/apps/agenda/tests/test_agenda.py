from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group, Permission
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.agenda.models import CapacidadSemanal, DiaNoLaborable
from apps.agenda.servicios import Agenda
from apps.users.models import User
from apps.ventas.models import (
    Cotizacion,
    EstatusPedido,
    EstatusProduccion,
    FolioCounter,
    Pedido,
    PedidoItem,
)

pytestmark = pytest.mark.django_db

# Semana de referencia: lunes 4 a domingo 10 de marzo de 2030
LUNES, MARTES, MIERCOLES, JUEVES, VIERNES, SABADO, DOMINGO = (
    date(2030, 3, d) for d in range(4, 11)
)


def crear_pedido(fecha, *horas, estatus=EstatusPedido.PENDIENTE, **extra) -> Pedido:
    folio = FolioCounter.siguiente_folio()
    pedido = Pedido.objects.create(
        folio=folio,
        cotizacion=Cotizacion.objects.create(folio=folio),
        nombre_cliente=f"Cliente {folio}",
        fecha_entrega=fecha,
        estatus=estatus,
        **extra,
    )
    for h in horas:
        PedidoItem.objects.create(pedido=pedido, nombre_producto="Logo", horas_trabajo=h)
    return pedido


def cliente_con(*codenames, admin=False) -> APIClient:
    user = User.objects.create_user(email=f"{'-'.join(codenames) or 'x'}@test.com", password="x")
    grupo = Group.objects.get_or_create(name="admin" if admin else "agenda-test")[0]
    grupo.permissions.set(Permission.objects.filter(codename__in=codenames))
    user.groups.set([grupo])
    client = APIClient()
    client.force_authenticate(user=user)
    return client


class TestPlaneacion:
    def test_reparte_hacia_atras_desde_la_entrega(self):
        crear_pedido(VIERNES, 12)
        agenda = Agenda(hoy=LUNES)
        assert agenda.planes[0].asignaciones == {VIERNES: 8, JUEVES: 4}
        assert agenda.planes[0].inicio == JUEVES
        assert agenda.nivel(VIERNES) == "saturado"
        assert agenda.nivel(JUEVES) == "disponible"

    def test_listo_dia_antes_no_usa_el_dia_de_entrega(self):
        crear_pedido(VIERNES, 5, listo_dia_antes=True)
        assert Agenda(hoy=LUNES).planes[0].asignaciones == {JUEVES: 5}

    def test_salta_dias_no_laborables(self):
        DiaNoLaborable.objects.create(fecha=JUEVES, motivo="Festivo")
        crear_pedido(VIERNES, 10)
        assert Agenda(hoy=LUNES).planes[0].asignaciones == {VIERNES: 8, MIERCOLES: 2}

    def test_dos_pedidos_no_ocupan_las_mismas_horas(self):
        crear_pedido(VIERNES, 8)
        crear_pedido(VIERNES, 8)
        agenda = Agenda(hoy=LUNES)
        assert agenda.ocupadas(VIERNES) == 8
        assert agenda.ocupadas(JUEVES) == 8

    def test_lo_que_no_cabe_se_recorre_y_se_marca(self):
        crear_pedido(LUNES, 10)
        plan = Agenda(hoy=LUNES).planes[0]
        assert plan.horas_fuera_de_tiempo == 2
        assert plan.asignaciones == {LUNES: 8, MARTES: 2}

    def test_pedido_vencido_sigue_ocupando_lugar(self):
        crear_pedido(LUNES - timedelta(days=5), 3)
        plan = Agenda(hoy=LUNES).planes[0]
        assert plan.asignaciones == {LUNES: 3}
        assert plan.horas_fuera_de_tiempo == 3

    @pytest.mark.parametrize(
        "extra",
        [
            {"estatus": EstatusPedido.CANCELADO},
            {"estatus": EstatusPedido.ENTREGADO},
            {"estatus": EstatusPedido.LISTO},
            {"deleted_at": timezone.now()},
        ],
    )
    def test_pedidos_sin_trabajo_no_cuentan(self, extra):
        crear_pedido(VIERNES, 8, **extra)
        assert Agenda(hoy=LUNES).ocupadas(VIERNES) == 0

    def test_items_terminados_liberan_horas(self):
        pedido = crear_pedido(VIERNES, 5, 2)
        pedido.items.filter(horas_trabajo=5).update(estatus_produccion=EstatusProduccion.LISTO)
        assert Agenda(hoy=LUNES).ocupadas(VIERNES) == 2

    def test_distingue_horas_sin_capturar_de_cero(self):
        crear_pedido(VIERNES, None)
        crear_pedido(VIERNES, 0)
        assert [p.sin_horas for p in Agenda(hoy=LUNES).planes] == [True, False]

    def test_capacidad_en_ceros_no_truena(self):
        CapacidadSemanal.objects.create(
            pk=1, lunes=0, martes=0, miercoles=0, jueves=0, viernes=0, sabado=0
        )
        crear_pedido(date.max, 5)
        agenda = Agenda(hoy=LUNES)
        assert agenda.planes[0].asignaciones == {}
        assert agenda.disponibilidad(VIERNES, Decimal(1)).siguiente_fecha is None


class TestDisponibilidadServicio:
    def test_cabe_usando_dias_previos(self):
        crear_pedido(VIERNES, 8)
        d = Agenda(hoy=JUEVES).disponibilidad(VIERNES, Decimal(6))
        assert d.nivel == "saturado"
        assert d.cabe
        assert d.inicio_sugerido == JUEVES
        assert d.siguiente_fecha is None

    def test_no_cabe_y_sugiere_siguiente_fecha(self):
        crear_pedido(VIERNES, 16)
        d = Agenda(hoy=JUEVES).disponibilidad(VIERNES, Decimal(6))
        assert not d.cabe
        # Sábado solo tiene 4 h y domingo es descanso: se completa el lunes
        assert d.siguiente_fecha == date(2030, 3, 11)

    def test_sugerencia_respeta_listo_dia_antes(self):
        d = Agenda(hoy=LUNES).disponibilidad(LUNES, Decimal(3), listo_dia_antes=True)
        assert not d.cabe
        assert d.siguiente_fecha == MARTES

    def test_entrega_en_descanso_sugiere_otro_dia(self):
        d = Agenda(hoy=LUNES).disponibilidad(DOMINGO, Decimal(2))
        assert d.cabe
        assert not d.laborable
        assert d.siguiente_fecha == date(2030, 3, 11)

    def test_fecha_pasada_no_cabe(self):
        d = Agenda(hoy=MARTES).disponibilidad(LUNES, Decimal(1))
        assert d.pasada
        assert not d.cabe
        assert d.siguiente_fecha == MARTES

    def test_sin_horas_juzga_el_dia_de_entrega(self):
        crear_pedido(VIERNES, 8)
        d = Agenda(hoy=LUNES).disponibilidad(VIERNES)
        assert not d.cabe
        assert d.siguiente_fecha == SABADO

    def test_excluir_pedido_libera_sus_horas(self):
        pedido = crear_pedido(LUNES, 8)
        assert not Agenda(hoy=LUNES).disponibilidad(LUNES, Decimal(8)).cabe
        assert Agenda(hoy=LUNES, excluir_pedido=pedido.pk).disponibilidad(LUNES, Decimal(8)).cabe


class TestAgendaAPI:
    def test_calendario_ordena_entregas_por_hora(self):
        crear_pedido(VIERNES, 1, hora_entrega=None)
        crear_pedido(VIERNES, 1, hora_entrega=time(17))
        crear_pedido(VIERNES, 1, hora_entrega=time(9))
        crear_pedido(VIERNES, 1, estatus=EstatusPedido.CANCELADO)
        resp = cliente_con("view_pedido").get(
            reverse("agenda-calendario"), {"desde": "2030-03-04", "hasta": "2030-03-10"}
        )
        assert resp.status_code == status.HTTP_200_OK
        assert len(resp.data) == 7
        dia = resp.data[4]
        assert [e["hora_entrega"] for e in dia["entregas"]] == ["09:00:00", "17:00:00", None]
        assert sum(t["horas"] for t in dia["trabajos"]) == dia["horas_ocupadas"] == 3
        assert resp.data[6]["nivel"] == "no_laborable"

    @pytest.mark.parametrize(
        "params",
        [
            {},
            {"desde": "2030-03-10", "hasta": "2030-03-01"},
            {"desde": "2030-01-01", "hasta": "2030-12-31"},
        ],
    )
    def test_calendario_valida_rango(self, params):
        resp = cliente_con("view_pedido").get(reverse("agenda-calendario"), params)
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_calendario_requiere_permiso(self):
        url = reverse("agenda-calendario")
        assert cliente_con().get(url).status_code == status.HTTP_403_FORBIDDEN
        assert APIClient().get(url).status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.parametrize(
        ("permiso", "esperado"),
        [("add_cotizacion", 200), ("change_pedido", 200), ("view_pedido", 403)],
    )
    def test_disponibilidad_permisos(self, permiso, esperado):
        fecha = timezone.localdate() + timedelta(days=7)
        resp = cliente_con(permiso).get(
            reverse("agenda-disponibilidad"), {"fecha": fecha.isoformat(), "horas": "2"}
        )
        assert resp.status_code == esperado

    def test_configuracion_solo_admin(self):
        normal = cliente_con("view_pedido")
        admin = cliente_con(admin=True)
        url = reverse("agenda-capacidad")
        assert normal.patch(url, {"lunes": "1"}).status_code == status.HTTP_403_FORBIDDEN
        assert normal.get(reverse("dia-no-laborable-list")).status_code == 403
        assert admin.patch(url, {"lunes": "6.5"}).data["lunes"] == "6.50"
        assert admin.patch(url, {"lunes": "-1"}).status_code == status.HTTP_400_BAD_REQUEST

    def test_dias_no_laborables(self):
        admin = cliente_con(admin=True)
        url = reverse("dia-no-laborable-list")
        assert admin.post(url, {"fecha": "2030-03-05", "motivo": "Festivo"}).status_code == 201
        # Un rango que incluye una fecha ya registrada no truena ni la duplica
        rango = {"fecha": "2030-03-05", "hasta": "2030-03-07", "motivo": "Vacaciones"}
        assert len(admin.post(url, rango).data) == 3
        assert DiaNoLaborable.objects.filter(motivo="Vacaciones").count() == 3
        invertido = {"fecha": "2030-03-05", "hasta": "2030-03-01"}
        assert admin.post(url, invertido).status_code == 400
        assert len(admin.get(url, {"desde": "2030-03-07"}).data) == 1
        assert admin.get(url, {"desde": "ayer"}).status_code == 400


class TestIntegracionVentas:
    def test_proceder_conserva_horas_y_listo_dia_antes(self):
        client = cliente_con("add_cotizacion")
        resp = client.post(
            reverse("cotizacion-list"),
            {
                "nombre_cliente": "Ana",
                "total": "100",
                "fecha_entrega": "2030-03-08",
                "hora_entrega": "16:30",
                "listo_dia_antes": True,
                "items": [
                    {
                        "nombre_producto": "Logo",
                        "tipo_calculo": "manual",
                        "precio_unit": "100",
                        "total": "100",
                        "horas_trabajo": "2.5",
                    }
                ],
            },
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED
        resp = client.post(reverse("cotizacion-proceder", args=[resp.data["id"]]))
        assert resp.data["listo_dia_antes"] is True
        assert resp.data["hora_entrega"] == "16:30:00"
        assert resp.data["items"][0]["horas_trabajo"] == "2.50"

    def test_reprogramar_actualiza_proximo(self):
        hoy = timezone.localdate()
        pedido = crear_pedido(hoy, 1, estatus=EstatusPedido.PROXIMO)
        url = reverse("pedido-detail", args=[pedido.pk])
        client = cliente_con("change_pedido")
        client.patch(url, {"fecha_entrega": (hoy + timedelta(days=30)).isoformat()})
        pedido.refresh_from_db()
        assert pedido.estatus == EstatusPedido.PENDIENTE

    def test_reprogramar_no_toca_pedidos_en_produccion(self):
        hoy = timezone.localdate()
        pedido = crear_pedido(hoy, 1, estatus=EstatusPedido.EN_PRODUCCION)
        client = cliente_con("change_pedido")
        client.patch(
            reverse("pedido-detail", args=[pedido.pk]),
            {"fecha_entrega": (hoy + timedelta(days=30)).isoformat()},
        )
        pedido.refresh_from_db()
        assert pedido.estatus == EstatusPedido.EN_PRODUCCION

    def test_capturar_horas_en_item_no_crea_log(self):
        item = crear_pedido(VIERNES, None).items.get()
        resp = cliente_con("change_pedidoitem").patch(
            reverse("produccion-detail", args=[item.pk]), {"horas_trabajo": "3"}
        )
        assert resp.status_code == status.HTTP_200_OK
        item.refresh_from_db()
        assert item.horas_trabajo == 3
        assert item.logs.count() == 0
