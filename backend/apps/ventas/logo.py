"""Validación y normalización del logo del negocio."""

from functools import lru_cache
from io import BytesIO
from pathlib import Path
from typing import BinaryIO

from PIL import Image, ImageChops

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELES = 40_000_000
MAX_LADO = 800
FORMATOS = ("PNG", "JPEG", "WEBP")
# Diferencia mínima contra el blanco: ignora el ruido de compresión JPEG
TOLERANCIA_BLANCO = 24

RUTA_PREDETERMINADO = Path(__file__).parent / "recursos" / "logo.png"


class LogoInvalido(ValueError):
    pass


@lru_cache(maxsize=1)
def logo_predeterminado() -> bytes:
    """Logo que se usa mientras nadie suba otro desde Configuración."""
    return RUTA_PREDETERMINADO.read_bytes()


def _recortar_margenes(imagen: Image.Image) -> Image.Image:
    """Quita bordes blancos o transparentes para que el logo aproveche su espacio."""
    blanco = Image.new("RGBA", imagen.size, "white")
    diferencia = ImageChops.difference(
        Image.alpha_composite(blanco, imagen).convert("RGB"), blanco.convert("RGB")
    ).convert("L")
    caja = diferencia.point(lambda v: 255 if v > TOLERANCIA_BLANCO else 0).getbbox()
    return imagen.crop(caja) if caja else imagen


def normalizar_logo(archivo: BinaryIO) -> bytes:
    """Regresa el logo como PNG reducido. Volver a codificar descarta metadatos y contenido ajeno."""
    datos = archivo.read(MAX_BYTES + 1)
    if len(datos) > MAX_BYTES:
        raise LogoInvalido("El logo no puede pesar más de 5 MB.")
    try:
        with Image.open(BytesIO(datos), formats=FORMATOS) as imagen:
            # Las dimensiones se conocen antes de descomprimir los pixeles
            if imagen.width * imagen.height > MAX_PIXELES:
                raise LogoInvalido("La imagen tiene demasiada resolución.")
            imagen = imagen.convert("RGBA")
    except LogoInvalido:
        raise
    except Exception as error:
        raise LogoInvalido("Sube una imagen PNG, JPG o WebP válida.") from error

    imagen = _recortar_margenes(imagen)
    imagen.thumbnail((MAX_LADO, MAX_LADO))
    salida = BytesIO()
    imagen.save(salida, format="PNG", optimize=True)
    return salida.getvalue()
