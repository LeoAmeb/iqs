"""
Planeación de la carga de trabajo.

Cada pedido activo ocupa las horas libres más cercanas a su entrega, yendo hacia
atrás hasta hoy. Lo que no cabe a tiempo se recorre a los primeros días libres
posteriores: el trabajo se tiene que hacer de todos modos y debe ocupar lugar.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from django.utils import timezone

from apps.agenda.models import CapacidadSemanal, DiaNoLaborable
from apps.ventas.models import EstatusPedido, EstatusProduccion, Pedido

CERO = Decimal("0")
UN_DIA = timedelta(days=1)

# Topes para que una fecha absurda o una capacidad en ceros no generen ciclos enormes
MAX_DIAS_ATRAS = 730
MAX_DIAS_ADELANTE = 365
MAX_DIAS_SUGERENCIA = 180

UMBRAL_CASI_LLENO = Decimal("0.75")

ESTATUS_SIN_TRABAJO = (EstatusPedido.LISTO, EstatusPedido.ENTREGADO, EstatusPedido.CANCELADO)
PRODUCCION_PENDIENTE = (EstatusProduccion.PENDIENTE, EstatusProduccion.EN_PRODUCCION)


@dataclass
class PlanPedido:
    pedido: Pedido
    horas: Decimal
    sin_horas: bool
    asignaciones: dict[date, Decimal] = field(default_factory=dict)
    # Horas que no alcanzan a hacerse antes de la fecha límite
    horas_fuera_de_tiempo: Decimal = CERO

    @property
    def inicio(self) -> date | None:
        return min(self.asignaciones, default=None)


@dataclass
class Disponibilidad:
    fecha: date
    laborable: bool
    motivo: str
    pasada: bool
    nivel: str
    capacidad: Decimal
    horas_ocupadas: Decimal
    horas_disponibles: Decimal
    entregas: int
    cabe: bool
    inicio_sugerido: date | None
    siguiente_fecha: date | None
    pedidos_sin_horas: int


class Agenda:
    """Foto de la carga de trabajo a partir de hoy."""

    def __init__(self, hoy: date | None = None, excluir_pedido: int | None = None):
        self.hoy = hoy or timezone.localdate()
        self._semana = CapacidadSemanal.get()
        self._descansos = dict(DiaNoLaborable.objects.values_list("fecha", "motivo"))
        self._ocupadas: dict[date, Decimal] = defaultdict(lambda: CERO)
        self.planes = self._planear(excluir_pedido)

    # ── Consulta por día ──────────────────────────────────────────────────────

    def capacidad(self, fecha: date) -> Decimal:
        return CERO if fecha in self._descansos else self._semana.horas_para(fecha)

    def ocupadas(self, fecha: date) -> Decimal:
        return self._ocupadas.get(fecha, CERO)

    def libres(self, fecha: date) -> Decimal:
        if fecha < self.hoy:
            return CERO
        return max(self.capacidad(fecha) - self.ocupadas(fecha), CERO)

    def es_laborable(self, fecha: date) -> bool:
        return self.capacidad(fecha) > 0

    def motivo_descanso(self, fecha: date) -> str:
        return self._descansos.get(fecha, "")

    def nivel(self, fecha: date) -> str:
        capacidad = self.capacidad(fecha)
        if capacidad <= 0:
            return "no_laborable"
        uso = self.ocupadas(fecha) / capacidad
        if uso >= 1:
            return "saturado"
        return "casi_lleno" if uso >= UMBRAL_CASI_LLENO else "disponible"

    # ── Planeación ────────────────────────────────────────────────────────────

    @staticmethod
    def fecha_limite(fecha_entrega: date, listo_dia_antes: bool) -> date:
        return fecha_entrega - UN_DIA if listo_dia_antes else fecha_entrega

    def _planear(self, excluir_pedido: int | None) -> list[PlanPedido]:
        pedidos = (
            Pedido.objects.filter(deleted_at__isnull=True, fecha_entrega__isnull=False)
            .exclude(estatus__in=ESTATUS_SIN_TRABAJO)
            .prefetch_related("items")
            .order_by("fecha_entrega", "created_at", "pk")
        )
        if excluir_pedido is not None:
            pedidos = pedidos.exclude(pk=excluir_pedido)

        planes = []
        for pedido in pedidos:
            pendientes = [
                i.horas_trabajo
                for i in pedido.items.all()
                if i.estatus_produccion in PRODUCCION_PENDIENTE
            ]
            plan = PlanPedido(
                pedido=pedido,
                horas=sum((h for h in pendientes if h is not None), CERO),
                sin_horas=any(h is None for h in pendientes),
            )
            limite = self.fecha_limite(pedido.fecha_entrega, pedido.listo_dia_antes)
            plan.asignaciones, plan.horas_fuera_de_tiempo = self._hacia_atras(plan.horas, limite)
            self._ocupar(plan.asignaciones)
            planes.append(plan)

        # Segunda pasada: lo que no cupo usa solo lo que dejaron libre los demás
        for plan in planes:
            if plan.horas_fuera_de_tiempo > 0:
                limite = self.fecha_limite(plan.pedido.fecha_entrega, plan.pedido.listo_dia_antes)
                extra = self._hacia_adelante(plan.horas_fuera_de_tiempo, limite)
                self._ocupar(extra)
                plan.asignaciones.update(extra)
        return planes

    def _ocupar(self, asignaciones: dict[date, Decimal]) -> None:
        for dia, horas in asignaciones.items():
            self._ocupadas[dia] += horas

    def _hacia_atras(self, horas: Decimal, limite: date) -> tuple[dict[date, Decimal], Decimal]:
        """Reparte desde `limite` hacia hoy. Devuelve (asignaciones, horas que no cupieron)."""
        asignaciones: dict[date, Decimal] = {}
        dia = limite
        for _ in range(MAX_DIAS_ATRAS):
            if horas <= 0 or dia < self.hoy:
                break
            usar = min(self.libres(dia), horas)
            if usar > 0:
                asignaciones[dia] = usar
                horas -= usar
            dia -= UN_DIA
        return asignaciones, horas

    def _hacia_adelante(self, horas: Decimal, limite: date) -> dict[date, Decimal]:
        asignaciones: dict[date, Decimal] = {}
        # El tope evita desbordar `date` con fechas de entrega absurdas
        tope = self.hoy + timedelta(days=MAX_DIAS_ATRAS)
        inicio = max(min(limite, tope) + UN_DIA, self.hoy)
        for n in range(MAX_DIAS_ADELANTE):
            if horas <= 0:
                break
            dia = inicio + timedelta(days=n)
            usar = min(self.libres(dia), horas)
            if usar > 0:
                asignaciones[dia] = usar
                horas -= usar
        return asignaciones

    # ── Disponibilidad para una entrega nueva ─────────────────────────────────

    def disponibilidad(
        self, fecha: date, horas: Decimal = CERO, listo_dia_antes: bool = False
    ) -> Disponibilidad:
        limite = self.fecha_limite(fecha, listo_dia_antes)
        disponibles = sum(
            (
                self.libres(self.hoy + timedelta(days=n))
                for n in range(min((limite - self.hoy).days + 1, MAX_DIAS_ATRAS))
            ),
            CERO,
        )
        pasada = fecha < self.hoy
        laborable = self.es_laborable(fecha)
        # Sin horas capturadas solo se puede juzgar el propio día de entrega
        cabe = not pasada and (disponibles >= horas if horas > 0 else self.libres(fecha) > 0)
        asignaciones = self._hacia_atras(horas, limite)[0] if cabe else {}

        return Disponibilidad(
            fecha=fecha,
            laborable=laborable,
            motivo=self.motivo_descanso(fecha),
            pasada=pasada,
            nivel=self.nivel(fecha),
            capacidad=self.capacidad(fecha),
            horas_ocupadas=self.ocupadas(fecha),
            horas_disponibles=disponibles,
            entregas=sum(1 for p in self.planes if p.pedido.fecha_entrega == fecha),
            cabe=cabe,
            inicio_sugerido=min(asignaciones, default=None),
            siguiente_fecha=(
                None if cabe and laborable else self._siguiente(fecha, horas, listo_dia_antes)
            ),
            pedidos_sin_horas=sum(1 for p in self.planes if p.sin_horas),
        )

    def _siguiente(self, fecha: date, horas: Decimal, listo_dia_antes: bool) -> date | None:
        """Primera fecha laborable posterior a `fecha` donde caben las horas."""
        candidata = max(fecha + UN_DIA, self.hoy)
        acumuladas = CERO
        dia = self.hoy
        for _ in range(MAX_DIAS_SUGERENCIA):
            limite = self.fecha_limite(candidata, listo_dia_antes)
            while dia <= limite:
                acumuladas += self.libres(dia)
                dia += UN_DIA
            if self.es_laborable(candidata) and (
                acumuladas >= horas if horas > 0 else self.libres(candidata) > 0
            ):
                return candidata
            candidata += UN_DIA
        return None
