{
    "name": "Pide y paga con CoDi (pedido desde el celular)",
    "summary": "QR en el mostrador o la mesa: el cliente pide desde su celular, paga con CoDi y el pedido llega pagado a la caja",
    "description": """
Pide y paga con CoDi
====================

Junta el pedido desde el celular de Odoo (Punto de venta → Pedido en línea) con el cobro CoDi:

* El negocio pega un QR en el mostrador o en la mesa.
* El cliente lo escanea, elige del menú y paga con CoDi desde la app de su banco (QR o cobro a su celular).
* El pedido llega **pagado** a la caja, con aviso; sin filas ni máquinas de autoservicio.
* Si el negocio no tiene a nadie en la caja, el cliente puede avisarle por WhatsApp con una liga
  que comprueba el pago en Odoo.

No es un producto oficial de pey ni de Banxico.
""",
    "version": "19.0.1.0.0",
    "category": "Sales/Point of Sale",
    "author": "Cobro Directo para Odoo",
    "website": "https://github.com/Pep1n0-pro/cobro-directo-odoo",
    "license": "Other OSI approved licence",
    "depends": ["cobro_directo_pos", "pos_online_payment_self_order"],
    "data": [],
    "installable": True,
}
