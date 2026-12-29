from datetime import time, timedelta
from decimal import Decimal
from io import BytesIO

import pytest
from django.contrib.auth.models import Group, Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from pypdf import PdfReader
from rest_framework import status
from rest_framework.test import APIClient

from apps.users.models import User
from apps.ventas.logo import normalizar_logo
from apps.ventas.models import ConfiguracionCotizacion, Cotizacion, CotizacionItem, Pedido

pytestmark = pytest.mark.django_db


def cliente_con(*codenames, admin=False) -> APIClient:
    user = User.objects.create_user(email=f"{'-'.join(codenames) or 'x'}@test.com", password="x")
    grupo = Group.objects.get_or_create(name="admin" if admin else "documento-test")[0]
    grupo.permissions.set(Permission.objects.filter(codename__in=codenames))
    user.groups.set([grupo])
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def cotizacion():
    cot = Cotizacion.objects.create(
        folio=42,
        nombre_cliente="Ana & Compañía <b>",
        total=Decimal("1160"),
        iva=Decimal("160"),
        costo=Decimal("333.33"),
        ganancia=Decimal("666.67"),
        anticipo=Decimal("500"),
        notas="Color azul\nSin base",
        fecha_validez=timezone.localdate() + timedelta(days=5),
        fecha_entrega=timezone.localdate() + timedelta(days=9),
        hora_entrega=time(16, 30),
    )
    CotizacionItem.objects.create(
        cotizacion=cot,
        nombre_producto="Logo acrílico 🎉",
        descripcion="30 x 30 cm",
        cantidad=2,
        precio_unit=Decimal("580"),
        total=Decimal("1160"),
        costo=Decimal("333.33"),
    )
    return cot


def imagen(formato="PNG", tamano=(1600, 400)) -> SimpleUploadedFile:
    salida = BytesIO()
    Image.new("RGB", tamano, "blue").save(salida, format=formato)
    return SimpleUploadedFile(f"logo.{formato.lower()}", salida.getvalue())


def texto_pdf(contenido: bytes) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(BytesIO(contenido)).pages)


class TestPdf:
    def test_incluye_lo_que_ve_el_cliente(self, cotizacion):
        config = ConfiguracionCotizacion.get()
        config.condiciones = "50% de anticipo"
        config.datos_pago = "Banco de prueba"
        config.save()
        resp = cliente_con("view_cotizacion").get(reverse("cotizacion-pdf", args=[cotizacion.pk]))
        assert resp.status_code == status.HTTP_200_OK
        assert resp["Content-Type"] == "application/pdf"
        assert "Cotizacion-0042.pdf" in resp["Content-Disposition"]
        texto = texto_pdf(resp.content)
        for esperado in (
            "#0042",
            "Ana & Compañía <b>",
            "Logo acrílico",
            "Válida hasta",
            "$1,000.00",
            "$160.00",
            "$1,160.00",
            "$660.00",
            "16:30",
            "Color azul",
            "50% de anticipo",
            "Banco de prueba",
        ):
            assert esperado in texto

    def test_no_expone_costos_ni_ganancia(self, cotizacion):
        resp = cliente_con("view_cotizacion").get(reverse("cotizacion-pdf", args=[cotizacion.pk]))
        texto = texto_pdf(resp.content)
        for interno in ("333.33", "666.67", "Costo", "Ganancia", "Margen"):
            assert interno not in texto

    def test_varias_paginas_y_logo(self, cotizacion):
        for n in range(60):
            CotizacionItem.objects.create(cotizacion=cotizacion, nombre_producto=f"Producto {n}")
        admin = cliente_con("view_cotizacion", admin=True)
        admin.put(reverse("configuracion-cotizacion-logo"), {"logo": imagen()}, format="multipart")
        resp = admin.get(reverse("cotizacion-pdf", args=[cotizacion.pk]))
        lector = PdfReader(BytesIO(resp.content))
        assert len(lector.pages) > 1
        assert len(lector.pages[0].images) == 1

    def test_requiere_permiso(self, cotizacion):
        url = reverse("cotizacion-pdf", args=[cotizacion.pk])
        assert cliente_con().get(url).status_code == status.HTTP_403_FORBIDDEN
        assert APIClient().get(url).status_code == status.HTTP_401_UNAUTHORIZED


class TestValidez:
    payload = {
        "nombre_cliente": "Ana",
        "total": "100",
        "items": [
            {
                "nombre_producto": "Logo",
                "tipo_calculo": "manual",
                "precio_unit": "100",
                "total": "100",
            }
        ],
    }

    def crear(self, **extra):
        return cliente_con("add_cotizacion").post(
            reverse("cotizacion-list"), {**self.payload, **extra}, format="json"
        )

    def test_usa_los_dias_configurados(self):
        config = ConfiguracionCotizacion.get()
        config.dias_validez = 15
        config.save()
        esperado = timezone.localdate() + timedelta(days=15)
        assert self.crear().data["fecha_validez"] == esperado.isoformat()

    def test_respeta_la_fecha_elegida(self):
        fecha = (timezone.localdate() + timedelta(days=3)).isoformat()
        assert self.crear(fecha_validez=fecha).data["fecha_validez"] == fecha

    def test_rechaza_fecha_pasada(self):
        ayer = (timezone.localdate() - timedelta(days=1)).isoformat()
        assert self.crear(fecha_validez=ayer).status_code == status.HTTP_400_BAD_REQUEST

    def test_vence_al_dia_siguiente(self, cotizacion):
        cotizacion.fecha_validez = timezone.localdate()
        assert not cotizacion.vencida
        cotizacion.fecha_validez -= timedelta(days=1)
        assert cotizacion.vencida
        cotizacion.fecha_validez = None
        assert not cotizacion.vencida

    def test_proceder_vencida_pide_confirmacion(self, cotizacion):
        cotizacion.fecha_validez = timezone.localdate() - timedelta(days=1)
        cotizacion.save()
        client = cliente_con("add_cotizacion")
        url = reverse("cotizacion-proceder", args=[cotizacion.pk])
        resp = client.post(url)
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "confirmar_vencida" in resp.data["errors"]
        assert not Pedido.objects.exists()
        resp = client.post(url, {"confirmar_vencida": True}, format="json")
        assert resp.status_code == status.HTTP_201_CREATED

    def test_editar_solo_validez_y_notas(self, cotizacion):
        url = reverse("cotizacion-detail", args=[cotizacion.pk])
        nueva = (timezone.localdate() + timedelta(days=20)).isoformat()
        resp = cliente_con("add_cotizacion").patch(
            url, {"fecha_validez": nueva, "notas": "Nueva", "total": "1"}, format="json"
        )
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["fecha_validez"] == nueva
        assert resp.data["notas"] == "Nueva"
        cotizacion.refresh_from_db()
        assert cotizacion.total == Decimal("1160")
        assert cliente_con("view_cotizacion").patch(url, {"notas": "x"}).status_code == 403


class TestConfiguracion:
    def test_lectura_para_quien_cotiza_y_escritura_admin(self):
        url = reverse("configuracion-cotizacion")
        normal = cliente_con("view_cotizacion")
        admin = cliente_con(admin=True)
        assert normal.get(url).data["dias_validez"] == 7
        assert normal.patch(url, {"dias_validez": 3}).status_code == status.HTTP_403_FORBIDDEN
        assert admin.patch(url, {"dias_validez": 3}).data["dias_validez"] == 3
        assert admin.patch(url, {"dias_validez": 0}).status_code == status.HTTP_400_BAD_REQUEST

    def test_logo_se_normaliza_y_se_borra(self):
        admin = cliente_con(admin=True)
        url = reverse("configuracion-cotizacion-logo")
        resp = admin.put(url, {"logo": imagen("JPEG")}, format="multipart")
        assert resp.data["logo"].startswith("data:image/png;base64,")
        with Image.open(BytesIO(bytes(ConfiguracionCotizacion.get().logo))) as guardada:
            assert guardada.size == (800, 200)
        assert resp.data["personalizado"] is True
        assert admin.delete(url).data["personalizado"] is False
        assert admin.get(url).data["logo"].startswith("data:image/png;base64,")

    def test_logo_recorta_margenes_blancos(self):
        lienzo = Image.new("RGB", (900, 900), "white")
        lienzo.paste("black", (100, 400, 500, 500))
        salida = BytesIO()
        lienzo.save(salida, format="PNG")
        with Image.open(BytesIO(normalizar_logo(BytesIO(salida.getvalue())))) as logo:
            assert logo.size == (400, 100)

    def test_logo_en_blanco_no_truena(self):
        salida = BytesIO()
        Image.new("RGBA", (50, 50), (0, 0, 0, 0)).save(salida, format="PNG")
        assert normalizar_logo(BytesIO(salida.getvalue()))

    @pytest.mark.parametrize("contenido", [b"<svg onload=alert(1)></svg>", b"no soy imagen"])
    def test_logo_rechaza_archivos_que_no_son_imagen(self, contenido):
        archivo = SimpleUploadedFile("logo.png", contenido, content_type="image/png")
        resp = cliente_con(admin=True).put(
            reverse("configuracion-cotizacion-logo"), {"logo": archivo}, format="multipart"
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_logo_solo_admin(self):
        url = reverse("configuracion-cotizacion-logo")
        normal = cliente_con("add_cotizacion")
        resp = normal.put(url, {"logo": imagen()}, format="multipart")
        assert resp.status_code == status.HTTP_403_FORBIDDEN
