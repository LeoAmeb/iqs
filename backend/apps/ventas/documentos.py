"""Documento PDF de cotización para el cliente. Nunca incluye costos, márgenes ni horas."""

from datetime import date, time
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from apps.ventas.logo import logo_predeterminado
from apps.ventas.models import ConfiguracionCotizacion, Cotizacion, CotizacionItem

MESES = (
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"
).split()

TINTA = colors.HexColor("#0f172a")
GRIS = colors.HexColor("#64748b")
LINEA = colors.HexColor("#e2e8f0")
FONDO = colors.HexColor("#f1f5f9")
ACENTO = colors.HexColor("#2563eb")

MARGEN = 18 * mm
ANCHO = letter[0] - 2 * MARGEN

NORMAL = ParagraphStyle("normal", fontName="Helvetica", fontSize=9.5, leading=13, textColor=TINTA)
DERECHA = ParagraphStyle("derecha", parent=NORMAL, alignment=TA_RIGHT)
TENUE = ParagraphStyle("tenue", parent=NORMAL, fontSize=8.5, leading=12, textColor=GRIS)
TENUE_DERECHA = ParagraphStyle("tenue_derecha", parent=TENUE, alignment=TA_RIGHT)
TITULO = ParagraphStyle(
    "titulo",
    parent=NORMAL,
    fontName="Helvetica-Bold",
    fontSize=14,
    leading=18,
    alignment=TA_RIGHT,
    textColor=ACENTO,
)
SECCION = ParagraphStyle(
    "seccion", parent=NORMAL, fontName="Helvetica-Bold", fontSize=9, textColor=GRIS, spaceAfter=3
)
TOTAL = ParagraphStyle("total", parent=DERECHA, fontName="Helvetica-Bold", fontSize=13, leading=17)


def _texto(valor: str) -> str:
    """Texto seguro para `Paragraph`, que interpreta marcas tipo XML."""
    # Helvetica no tiene emojis ni otros alfabetos: se omiten en vez de imprimir cuadros
    limpio = valor.encode("cp1252", "ignore").decode("cp1252").strip()
    return escape(limpio).replace("\n", "<br/>")


def _dinero(valor: Decimal) -> str:
    return f"${valor:,.2f}"


def _fecha(valor: date) -> str:
    return f"{valor.day} de {MESES[valor.month - 1]} de {valor.year}"


def _entrega(fecha: date, hora: time | None) -> str:
    return _fecha(fecha) + (f", {hora:%H:%M} h" if hora else "")


def _encabezado(cotizacion: Cotizacion, config: ConfiguracionCotizacion) -> Table:
    logo = Image(BytesIO(bytes(config.logo or logo_predeterminado())))
    escala = min(80 * mm / logo.imageWidth, 24 * mm / logo.imageHeight)
    logo.drawWidth, logo.drawHeight = logo.imageWidth * escala, logo.imageHeight * escala
    logo.hAlign = "LEFT"
    izquierda: list = [
        logo,
        Spacer(1, 3 * mm),
        Paragraph(f"<b>{_texto(config.nombre)}</b>", NORMAL),
    ]
    contacto = [config.telefono, config.email, config.direccion, config.redes]
    izquierda += [Paragraph(_texto(dato), TENUE) for dato in contacto if dato]

    derecha = [
        Paragraph("COTIZACIÓN", TITULO),
        Paragraph(f"<b>Folio #{cotizacion.folio:04d}</b>", DERECHA),
        Paragraph(f"Fecha: {_fecha(timezone.localdate(cotizacion.created_at))}", TENUE_DERECHA),
    ]
    if cotizacion.fecha_validez:
        derecha.append(
            Paragraph(f"<b>Válida hasta: {_fecha(cotizacion.fecha_validez)}</b>", DERECHA)
        )
    return Table(
        [[izquierda, derecha]],
        colWidths=[ANCHO * 0.55, ANCHO * 0.45],
        style=[
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ],
    )


def _concepto(item: CotizacionItem) -> Paragraph:
    texto = f"<b>{_texto(item.nombre_producto)}</b>"
    if item.descripcion and item.descripcion != item.nombre_producto:
        texto += f"<br/>{_texto(item.descripcion)}"
    descuento = item.detalles.get("descuento_pct") if isinstance(item.detalles, dict) else None
    if descuento:
        texto += f'<br/><font color="#64748b">Descuento aplicado: {_texto(str(descuento))}%</font>'
    return Paragraph(texto, NORMAL)


def _tabla_items(items: list[CotizacionItem]) -> Table:
    filas = [
        [
            Paragraph("<b>Concepto</b>", NORMAL),
            Paragraph("<b>Cant.</b>", DERECHA),
            Paragraph("<b>Precio unit.</b>", DERECHA),
            Paragraph("<b>Importe</b>", DERECHA),
        ]
    ]
    filas += [
        [
            _concepto(item),
            Paragraph(str(item.cantidad), DERECHA),
            Paragraph(_dinero(item.precio_unit), DERECHA),
            Paragraph(_dinero(item.total), DERECHA),
        ]
        for item in items
    ]
    return Table(
        filas,
        colWidths=[ANCHO * 0.52, ANCHO * 0.1, ANCHO * 0.19, ANCHO * 0.19],
        repeatRows=1,
        style=TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), FONDO),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINEA),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        ),
    )


def _totales(cotizacion: Cotizacion) -> Table:
    filas = [
        ["Subtotal", _dinero(cotizacion.total - cotizacion.iva), DERECHA],
        ["IVA", _dinero(cotizacion.iva), DERECHA],
        ["Total", _dinero(cotizacion.total), TOTAL],
    ]
    if cotizacion.anticipo > 0:
        saldo = max(cotizacion.total - cotizacion.anticipo, Decimal("0"))
        filas += [
            ["Anticipo", _dinero(cotizacion.anticipo), DERECHA],
            ["Saldo", _dinero(saldo), DERECHA],
        ]
    return Table(
        [[Paragraph(etiqueta, est), Paragraph(monto, est)] for etiqueta, monto, est in filas],
        colWidths=[35 * mm, 40 * mm],
        hAlign="RIGHT",
        style=[
            ("LINEABOVE", (0, 2), (-1, 2), 0.8, TINTA),
            # Alinea los montos con la columna de importes
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ],
    )


def _pie(lienzo, documento) -> None:
    lienzo.saveState()
    lienzo.setFont("Helvetica", 8)
    lienzo.setFillColor(GRIS)
    lienzo.drawString(MARGEN, 10 * mm, "Precios en pesos mexicanos (MXN), IVA incluido.")
    lienzo.drawRightString(letter[0] - MARGEN, 10 * mm, f"Página {documento.page}")
    lienzo.restoreState()


def generar_pdf_cotizacion(cotizacion: Cotizacion, config: ConfiguracionCotizacion) -> bytes:
    contenido: list = [
        _encabezado(cotizacion, config),
        Spacer(1, 7 * mm),
        Paragraph("COTIZACIÓN PARA", SECCION),
        Paragraph(f"<b>{_texto(cotizacion.nombre_cliente) or 'Cliente'}</b>", NORMAL),
    ]
    contacto = [_texto(d) for d in (cotizacion.telefono, cotizacion.email) if d]
    if contacto:
        contenido.append(Paragraph(" · ".join(contacto), TENUE))
    if cotizacion.fecha_entrega:
        entrega = _entrega(cotizacion.fecha_entrega, cotizacion.hora_entrega)
        contenido += [
            Spacer(1, 3 * mm),
            Paragraph(f"<b>Entrega estimada:</b> {entrega}", NORMAL),
        ]
    contenido += [
        Spacer(1, 6 * mm),
        _tabla_items(list(cotizacion.items.all())),
        Spacer(1, 4 * mm),
        KeepTogether(_totales(cotizacion)),
    ]
    secciones = (
        ("NOTAS", cotizacion.notas),
        ("CONDICIONES", config.condiciones),
        ("DATOS DE PAGO", config.datos_pago),
    )
    for titulo, texto in secciones:
        if texto.strip():
            contenido += [
                Spacer(1, 6 * mm),
                KeepTogether([Paragraph(titulo, SECCION), Paragraph(_texto(texto), NORMAL)]),
            ]

    salida = BytesIO()
    SimpleDocTemplate(
        salida,
        pagesize=letter,
        leftMargin=MARGEN,
        rightMargin=MARGEN,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=f"Cotización #{cotizacion.folio:04d}",
        author=config.nombre,
    ).build(contenido, onFirstPage=_pie, onLaterPages=_pie)
    return salida.getvalue()
