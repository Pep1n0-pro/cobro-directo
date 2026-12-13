{
    "name": "Descuento por pagar con CoDi",
    "summary": "En la caja, un descuento automático cuando el cliente paga con CoDi: el negocio se ahorra la comisión y la comparte",
    "description": """
Descuento por pagar con CoDi
============================

CoDi no le cobra comisión al negocio. Con este módulo, el negocio puede compartir ese ahorro:
al elegir CoDi como forma de pago en la caja, se agrega solo un descuento (por ejemplo, 3%)
como una línea más del ticket, a la vista del cliente.

Es un descuento por usar un medio de pago, no un cargo extra por usar otro.

No es un producto oficial de pey ni de Banxico.
""",
    "version": "19.0.1.0.0",
    "category": "Sales/Point of Sale",
    "author": "Cobro Directo para Odoo",
    "website": "https://github.com/Pep1n0-pro/cobro-directo-odoo",
    "license": "Other OSI approved licence",
    "depends": ["cobro_directo_pos", "pos_discount"],
    "data": [
        "data/producto.xml",
        "views/pos_config_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "cobro_directo_descuento/static/src/**/*",
        ],
    },
    "installable": True,
}
