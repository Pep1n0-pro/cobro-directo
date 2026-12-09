"""Prueba de humo contra pey REAL (no corre en GitHub; solo a mano y con la llave en .env).

Crea UN solo QR de $0.01 que vence en 6 minutos y lo consulta de regreso. Crear el QR no mueve
dinero: solo se cobraría si alguien lo paga (y serían $0.01 a la cuenta de prueba).

Uso:  docker compose run --rm odoo python3 /opt/cobro/humo_pey.py
"""
import os
import sys

sys.path.insert(0, "/mnt/extra-addons/cobro_directo")
from cobro_motor import ClientePey, ErrorCobro  # noqa: E402

llave = (os.environ.get("PEY_API_KEY") or "").strip()
if not llave:
    sys.exit("Falta PEY_API_KEY en el .env")

cliente = ClientePey(llave)
try:
    qr = cliente.crear_qr(1, concepto="Prueba de conexion Cobro Directo", expiracion=360,
                          num_ref="1", metadata={"origen": "prueba_humo"})
    print(f"OK QR creado · IDC {qr.idc} · qrString de {len(qr.qr_string)} caracteres")
    pagos = cliente.transacciones_de_qr(qr.idc)
    print(f"OK consulta del QR · pagos registrados: {len(pagos)}")
    recientes = cliente.transacciones_recientes()
    print(f"OK transacciones recientes de la llave: {len(recientes)}")
except ErrorCobro as error:
    sys.exit(f"FALLÓ: {error}")
