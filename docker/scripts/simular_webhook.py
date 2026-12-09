# Manda a Odoo un webhook de pago firmado, desde fuera de la pantalla (como lo haría pey).
# Solo en modo de prueba. No imprime el secreto.
#
# Uso:  docker compose exec -T -e COBRO=CODI/2026/00001 odoo bash -c \
#           "odoo shell -d cobro --no-http < /opt/cobro/simular_webhook.py"
# Variables opcionales:
#   COBRO=<folio>        (si falta, el último cobro simulado pendiente)
#   MONTO=<pesos>        (para probar un monto distinto)
#   URL_WEBHOOK=<url>    (por ejemplo la del túnel https; por defecto http://127.0.0.1:8069/...)
import json
import os

import requests

from odoo.addons.cobro_directo.cobro_motor import (
    TIPO_PAGO_PUSH,
    TIPO_PAGO_QR,
    a_centavos,
    firmar_webhook,
    payload_pago,
    ulid_simulado,
)

Cobro = env["cobro_directo.cobro"]  # noqa: F821
folio = os.environ.get("COBRO")
dominio = [("name", "=", folio)] if folio else [("estado", "=", "pendiente"), ("simulado", "=", True)]
cobro = Cobro.search(dominio, order="id desc", limit=1)
if not cobro:
    raise SystemExit(">> No encontré el cobro.")
proveedor = cobro.provider_id
if not proveedor._cd_es_simulacion() or not cobro.simulado:
    raise SystemExit(">> Solo se puede simular en modo de prueba y con cobros simulados.")

monto = float(os.environ.get("MONTO") or cobro.monto)
transaction_id = cobro.pey_transaction_id if cobro.tipo == "push" and not cobro.pago_ids else ulid_simulado()
payload = payload_pago(
    TIPO_PAGO_QR if cobro.tipo == "qr" else TIPO_PAGO_PUSH, a_centavos(monto), transaction_id,
    idc=cobro.idc or "", concepto=cobro.concepto or "", num_ref=cobro.num_ref or "0",
    metadata_externa={"cobro": cobro.name}, api_key_id="SIMULADO",
)
cuerpo = json.dumps(payload, ensure_ascii=False).encode()
url = os.environ.get("URL_WEBHOOK") or "http://127.0.0.1:8069/cobro-directo/webhook"
respuesta = requests.post(url, data=cuerpo, timeout=60,
                          headers=firmar_webhook(proveedor._cd_secreto(), cuerpo) | {"Content-Type": "application/json"})
print(f">> {cobro.name} por ${monto:,.2f} → HTTP {respuesta.status_code} {respuesta.text}")
