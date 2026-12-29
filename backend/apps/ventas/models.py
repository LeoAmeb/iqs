from datetime import date, timedelta
from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class FormaPago(models.TextChoices):
    EFECTIVO = "efectivo", "Efectivo"
    TRANSFERENCIA = "transferencia", "Transferencia"
    TARJETA = "tarjeta", "Tarjeta"


class EstatusPedido(models.TextChoices):
    PENDIENTE = "pendiente", "Pendiente"
    PROXIMO = "proximo", "Próximo"
    URGENTE = "urgente", "Urgente"
    EN_PRODUCCION = "en_produccion", "En Producción"
    LISTO = "listo", "Listo"
    ENTREGADO = "entregado", "Entregado"
    CANCELADO = "cancelado", "Cancelado"


class EstatusProduccion(models.TextChoices):
    PENDIENTE = "pendiente", "Pendiente"
    EN_PRODUCCION = "en_produccion", "En Producción"
    LISTO = "listo", "Listo"
    ENTREGADO = "entregado", "Entregado"


class FolioCounter(models.Model):
    ultimo_folio = models.IntegerField(default=0)

    class Meta:
        verbose_name = "Contador de folios"
        verbose_name_plural = "Contador de folios"

    def __str__(self) -> str:
        return f"Último folio: #{self.ultimo_folio:04d}"

    @classmethod
    def siguiente_folio(cls) -> int:
        from django.db import transaction

        with transaction.atomic():
            counter, _ = cls.objects.select_for_update().get_or_create(pk=1)
            counter.ultimo_folio += 1
            counter.save(update_fields=["ultimo_folio"])
            return counter.ultimo_folio


class ConfiguracionCotizacion(models.Model):
    """Datos del negocio que aparecen en el documento de cotización. Registro único."""

    nombre = models.CharField(max_length=120, default="IdeasQSolucionan")
    telefono = models.CharField(max_length=50, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    direccion = models.CharField(max_length=255, blank=True, default="")
    redes = models.CharField(max_length=255, blank=True, default="")
    condiciones = models.TextField(blank=True, default="")
    datos_pago = models.TextField(blank=True, default="")
    dias_validez = models.PositiveSmallIntegerField(
        default=7, validators=[MinValueValidator(1), MaxValueValidator(365)]
    )
    # En la base y no en disco: el almacenamiento del servidor se pierde en cada despliegue
    logo = models.BinaryField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["pk"]
        verbose_name = "Configuración de cotización"
        verbose_name_plural = "Configuración de cotización"

    def __str__(self) -> str:
        return "Configuración de cotización"

    @classmethod
    def get(cls) -> "ConfiguracionCotizacion":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def fecha_validez_sugerida(self) -> date:
        return timezone.localdate() + timedelta(days=self.dias_validez)


class Cotizacion(models.Model):
    folio = models.IntegerField(unique=True, db_index=True)
    cliente = models.ForeignKey(
        "clientes.Cliente",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cotizaciones",
    )
    nombre_cliente = models.CharField(max_length=255, blank=True, default="")
    telefono = models.CharField(max_length=50, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    # NULL = cotizaciones previas a este campo: no vencen
    fecha_validez = models.DateField(null=True, blank=True)
    fecha_entrega = models.DateField(null=True, blank=True)
    hora_entrega = models.TimeField(null=True, blank=True)
    # El trabajo debe terminar el día anterior a la entrega (ej. pintura que seca)
    listo_dia_antes = models.BooleanField(default=False)
    anticipo = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    forma_pago = models.CharField(max_length=20, choices=FormaPago.choices, blank=True, default="")
    notas = models.TextField(blank=True, default="")
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    costo = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    iva = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    ganancia = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    margen = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    creado_por = models.ForeignKey(
        "users.User",
        null=True,
        on_delete=models.SET_NULL,
        related_name="cotizaciones",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Cotización"
        verbose_name_plural = "Cotizaciones"
        indexes = [
            models.Index(fields=["folio"]),
            models.Index(fields=["cliente"]),
            models.Index(fields=["creado_por"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self) -> str:
        return f"Cotización #{self.folio:04d}"

    @property
    def vencida(self) -> bool:
        return self.fecha_validez is not None and self.fecha_validez < timezone.localdate()


class Pedido(models.Model):
    folio = models.IntegerField(unique=True, db_index=True)
    cotizacion = models.OneToOneField(
        Cotizacion,
        on_delete=models.PROTECT,
        related_name="pedido",
    )
    cliente = models.ForeignKey(
        "clientes.Cliente",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="pedidos",
    )
    nombre_cliente = models.CharField(max_length=255, blank=True, default="")
    telefono = models.CharField(max_length=50, blank=True, default="")
    fecha_entrega = models.DateField(null=True, blank=True)
    hora_entrega = models.TimeField(null=True, blank=True)
    # El trabajo debe terminar el día anterior a la entrega (ej. pintura que seca)
    listo_dia_antes = models.BooleanField(default=False)
    anticipo = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    forma_pago = models.CharField(max_length=20, choices=FormaPago.choices, blank=True, default="")
    notas = models.TextField(blank=True, default="")
    estatus = models.CharField(
        max_length=20,
        choices=EstatusPedido.choices,
        default=EstatusPedido.PENDIENTE,
    )
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    costo = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    creado_por = models.ForeignKey(
        "users.User",
        null=True,
        on_delete=models.SET_NULL,
        related_name="pedidos",
    )
    deleted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Pedido"
        verbose_name_plural = "Pedidos"
        indexes = [
            models.Index(fields=["folio"]),
            models.Index(fields=["estatus"]),
            models.Index(fields=["fecha_entrega"]),
            models.Index(fields=["deleted_at"]),
            models.Index(fields=["cliente"]),
        ]

    def __str__(self) -> str:
        return f"Pedido #{self.folio:04d}"

    @property
    def is_active(self) -> bool:
        return self.deleted_at is None

    @staticmethod
    def estatus_por_fecha(fecha_entrega: date | None) -> str:
        """Estatus de un pedido sin iniciar según lo cerca que está su entrega."""
        if fecha_entrega and fecha_entrega - timezone.localdate() <= timedelta(days=2):
            return EstatusPedido.PROXIMO
        return EstatusPedido.PENDIENTE

    def recalcular_estatus(self) -> None:
        """Deriva el estatus del pedido desde el progreso de sus ítems."""
        if self.estatus in (EstatusPedido.CANCELADO, EstatusPedido.URGENTE):
            return

        statuses = set(self.items.values_list("estatus_produccion", flat=True))
        if not statuses:
            return

        if statuses <= {"entregado"}:
            nuevo = EstatusPedido.ENTREGADO
        elif statuses <= {"listo", "entregado"}:
            nuevo = EstatusPedido.LISTO
        elif "en_produccion" in statuses or "listo" in statuses:
            nuevo = EstatusPedido.EN_PRODUCCION
        else:
            if self.estatus == EstatusPedido.PROXIMO:
                return
            nuevo = EstatusPedido.PENDIENTE

        if self.estatus != nuevo:
            self.estatus = nuevo
            self.save(update_fields=["estatus", "updated_at"])


class CotizacionItem(models.Model):
    cotizacion = models.ForeignKey(
        Cotizacion,
        on_delete=models.CASCADE,
        related_name="items",
    )
    categoria = models.ForeignKey(
        "productos.Categoria",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cotizacion_items",
    )
    nombre_producto = models.CharField(max_length=200, blank=True, default="")
    tipo_calculo = models.CharField(max_length=30, blank=True, default="")
    descripcion = models.CharField(max_length=500, blank=True, default="")
    cantidad = models.IntegerField(default=1)
    precio_unit = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    iva_pct = models.DecimalField(max_digits=5, decimal_places=2, default=16)
    iva = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    costo = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    ganancia = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    margen = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    # Horas totales de la línea (no por pieza). NULL = sin capturar; 0 = no requiere trabajo
    horas_trabajo = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    detalles = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "Ítem de cotización"
        verbose_name_plural = "Ítems de cotización"
        indexes = [
            models.Index(fields=["cotizacion"]),
        ]

    def __str__(self) -> str:
        return f"{self.nombre_producto} — Cotización #{self.cotizacion.folio:04d}"


class PedidoItem(models.Model):
    pedido = models.ForeignKey(
        Pedido,
        on_delete=models.CASCADE,
        related_name="items",
    )
    producto = models.ForeignKey(
        "productos.Producto",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="pedido_items",
    )
    nombre_producto = models.CharField(max_length=200, blank=True, default="")
    tipo_calculo = models.CharField(max_length=30, blank=True, default="")
    descripcion = models.CharField(max_length=500, blank=True, default="")
    cantidad = models.IntegerField(default=1)
    precio_unit = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    costo = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    # Horas totales de la línea (no por pieza). NULL = sin capturar; 0 = no requiere trabajo
    horas_trabajo = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    detalles = models.JSONField(default=dict, blank=True)
    estatus_produccion = models.CharField(
        max_length=20,
        choices=EstatusProduccion.choices,
        default=EstatusProduccion.PENDIENTE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "Ítem de pedido"
        verbose_name_plural = "Ítems de pedido"
        indexes = [
            models.Index(fields=["pedido"]),
            models.Index(fields=["estatus_produccion"]),
        ]

    def __str__(self) -> str:
        return f"{self.nombre_producto} — Pedido #{self.pedido.folio:04d}"


class PedidoItemLog(models.Model):
    item = models.ForeignKey(
        PedidoItem,
        on_delete=models.CASCADE,
        related_name="logs",
    )
    usuario = models.ForeignKey(
        "users.User",
        null=True,
        on_delete=models.SET_NULL,
        related_name="pedido_item_logs",
    )
    estatus_anterior = models.CharField(max_length=20)
    estatus_nuevo = models.CharField(max_length=20)
    nota = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "Log de ítem de pedido"
        verbose_name_plural = "Logs de ítems de pedido"
        indexes = [
            models.Index(fields=["item"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self) -> str:
        return f"#{self.item_id}: {self.estatus_anterior} → {self.estatus_nuevo}"
