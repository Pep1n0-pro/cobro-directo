# Pasa la llave de pey y el secreto del webhook del .env al proveedor de pago CoDi (cifrados).
# Nunca imprime los valores. Se corre con: odoo shell -d cobro --no-http < configurar_proveedor.py
import os

proveedor = env.ref("cobro_directo.payment_provider_cobro_directo")  # noqa: F821
valores = {}

llave = (os.environ.get("PEY_API_KEY") or "").strip()
secreto = (os.environ.get("PEY_WEBHOOK_SECRET") or "").strip()
if llave:
    valores["cd_llave_api"] = llave
if secreto:
    valores["cd_secreto_webhook"] = secreto
# Recién instalado queda desactivado: se deja en modo de prueba (simulación) y publicado
if proveedor.state == "disabled":
    valores.update(state="test", is_published=True)

if valores:
    proveedor.write(valores)
env.cr.commit()  # noqa: F821

print(f">> Proveedor CoDi: modo {proveedor.state}")
print(f">> Llave de pey: {'cargada desde .env' if llave else 'sin cambios'} · {proveedor.cd_llave_resumen}")
print(f">> Secreto del webhook: {'cargado desde .env' if secreto else 'sin cambios'} · {proveedor.cd_secreto_resumen}")
print(f">> URL del webhook: {proveedor.cd_url_webhook}")
