"""Dibuja el QR de CoDi a partir del qrString que regresa pey.

Recomendación de pey: corrección de errores M, versión automática, negro sobre blanco y borde 4.
El qrString se codifica tal cual: no se parsea ni se reformatea.
Necesita la biblioteca opcional `qrcode` (ya viene en la imagen oficial de Odoo).
"""
import io


def qr_png(qr_string, tamano_modulo=10, borde=4):
    """PNG (bytes) del QR."""
    try:
        import qrcode
        from qrcode.constants import ERROR_CORRECT_M
    except ImportError as error:  # pragma: no cover - depende de la instalación
        raise RuntimeError("Para dibujar el QR instala la biblioteca 'qrcode' (pip install qrcode[pil]).") from error
    codigo = qrcode.QRCode(version=None, error_correction=ERROR_CORRECT_M,
                           box_size=tamano_modulo, border=borde)
    codigo.add_data(qr_string)
    codigo.make(fit=True)
    imagen = codigo.make_image(fill_color="black", back_color="white")
    salida = io.BytesIO()
    imagen.save(salida, format="PNG")
    return salida.getvalue()
