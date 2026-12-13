{
    "name": "Calzado Terán: datos de demostración",
    "summary": "Empresa, clientes, servicios, facturas y punto de venta de ejemplo para una reparadora de calzado",
    "description": """
Datos de demostración para probar Cobro Directo para Odoo:
la reparadora de calzado "Calzado Terán", con servicios (media suela, tapas, teñido...),
clientes de ejemplo, facturas pendientes, pagadas y vencidas, pedidos y un punto de venta.

Instálalo en una base con la localización mexicana (l10n_mx) ya instalada.
""",
    "version": "19.0.1.3.0",
    "category": "Hidden",
    "author": "Cobro Directo para Odoo",
    "license": "Other OSI approved licence",
    "depends": ["l10n_mx", "sale_management", "point_of_sale"],
    "data": [
        "data/clientes.xml",
        "data/productos.xml",
        "data/panaderia.xml",
    ],
    "post_init_hook": "cargar_datos_demo",
    "installable": True,
    "application": False,
}
