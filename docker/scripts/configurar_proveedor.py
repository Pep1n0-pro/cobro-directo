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
# Recién instalado queda desactivado: se deja en modo de prueba (simulación)
if proveedor.state == "disabled":
    valores.update(state="test")

if valores:
    proveedor.write(valores)

# Facturas abiertas que se publicaron antes de activar CoDi: su QR para el PDF y el correo
abiertas = env["account.move"].search([  # noqa: F821
    ("move_type", "=", "out_invoice"), ("state", "=", "posted"),
    ("payment_state", "in", ("not_paid", "partial")),
])
abiertas._cd_preparar_qr_impreso()
print(f">> QR impreso preparado para {len(abiertas)} facturas abiertas")

# Punto de venta: método de pago "CoDi" en las cajas de ejemplo (si están instaladas)
Metodo = env["pos.payment.method"]  # noqa: F821
cajas = [env.ref(f"calzado_teran_demo.{x}", raise_if_not_found=False)  # noqa: F821
         for x in ("pos_mostrador", "pos_panaderia", "pos_cine", "pos_sushi")]
for caja in [c for c in cajas if c and "cd_provider_id" in Metodo._fields]:
    metodo = Metodo.search([("use_payment_terminal", "=", "cobro_directo"), ("company_id", "=", caja.company_id.id)],
                           limit=1)
    if not metodo:
        banco = env["account.journal"].search([("type", "=", "bank"), ("company_id", "=", caja.company_id.id)],  # noqa: F821
                                              limit=1)
        metodo = Metodo.create({
            "name": "CoDi", "journal_id": banco.id, "payment_method_type": "terminal",
            "use_payment_terminal": "cobro_directo", "cd_provider_id": proveedor.id,
        })
    if metodo not in caja.payment_method_ids:
        caja.payment_method_ids = [(4, metodo.id)]
    # Si está el módulo de impresión por la app Puente: se activa (en la compu, sin la app, no cambia nada)
    if "puente_activo" in caja._fields and not caja.puente_activo:
        caja.puente_activo = True
    print(f">> Punto de venta {caja.name}: métodos {', '.join(caja.payment_method_ids.mapped('name'))}")

# «Pide y paga» (pedido desde el celular con CoDi) en los negocios de ejemplo, con su portada
Config = env["pos.config"]  # noqa: F821
if hasattr(Config, "cd_activar_pide_y_paga"):
    from odoo.addons.calzado_teran_demo.hooks import poner_portadas

    for caja in [c for c in cajas[1:] if c]:
        caja.cd_activar_pide_y_paga()
        print(f">> Pide y paga activo en {caja.name}")
    poner_portadas(env)  # noqa: F821

env.cr.commit()  # noqa: F821

print(f">> Proveedor CoDi: modo {proveedor.state}")
print(f">> Llave de pey: {'cargada desde .env' if llave else 'sin cambios'} · {proveedor.cd_llave_resumen}")
print(f">> Secreto del webhook: {'cargado desde .env' if secreto else 'sin cambios'} · {proveedor.cd_secreto_resumen}")
print(f">> URL del webhook: {proveedor.cd_url_webhook}")
