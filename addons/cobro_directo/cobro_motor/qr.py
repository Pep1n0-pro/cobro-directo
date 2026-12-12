"""Dibuja el QR de CoDi a partir del qrString que regresa pey.

Recomendación de pey: corrección de errores M, versión automática, negro sobre blanco y borde 4.
El qrString se codifica tal cual: no se parsea ni se reformatea.
Necesita la biblioteca opcional `qrcode` (ya viene en la imagen oficial de Odoo).
"""
import io


def _codigo(qr_string, tamano_modulo, borde):
    try:
        import qrcode
        from qrcode.constants import ERROR_CORRECT_M
    except ImportError as error:  # pragma: no cover - depende de la instalación
        raise RuntimeError("Para dibujar el QR instala la biblioteca 'qrcode' (pip install qrcode[pil]).") from error
    codigo = qrcode.QRCode(version=None, error_correction=ERROR_CORRECT_M,
                           box_size=tamano_modulo, border=borde)
    codigo.add_data(qr_string)
    codigo.make(fit=True)
    return codigo


def _png(codigo):
    imagen = codigo.make_image(fill_color="black", back_color="white")
    salida = io.BytesIO()
    imagen.save(salida, format="PNG")
    return salida.getvalue()


def qr_png(qr_string, tamano_modulo=10, borde=4):
    """PNG (bytes) del QR."""
    return _png(_codigo(qr_string, tamano_modulo, borde))


def qr_png_ancho(qr_string, ancho_max, borde=4):
    """PNG del QR lo más grande que quepa en `ancho_max` pixeles, con cada módulo de pixeles enteros.

    Para la impresora de tickets: si la imagen no se reescala, los cuadritos salen nítidos y el
    celular lo lee bien (un QR encogido queda borroso al pasarlo a blanco y negro).
    """
    codigo = _codigo(qr_string, 1, borde)
    codigo.box_size = max(1, int(ancho_max) // (codigo.modules_count + 2 * borde))
    return _png(codigo)
