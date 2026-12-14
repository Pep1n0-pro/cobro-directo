{
    "name": "Cobro Directo en el Punto de Venta (CoDi con pey)",
    "summary": "Método de pago CoDi en el POS: QR en pantalla y venta validada sola al llegar el pago",
    "description": """
Agrega al Punto de Venta un método de pago "CoDi":

* Al elegirlo, aparece el QR de CoDi en la pantalla de la caja con el monto y un contador.
* Cuando pey confirma el pago (webhook firmado), la ventana se pone verde, suena una campanita
  y la venta se valida sola.
* Usa el mismo proveedor de pago CoDi (y sus llaves cifradas) que las facturas.
""",
    "version": "19.0.1.0.0",
    "category": "Sales/Point of Sale",
    "author": "Cobro Directo para Odoo",
    "website": "https://github.com/Pep1n0-pro/cobro-directo",
    "license": "Other OSI approved licence",
    "depends": ["point_of_sale", "cobro_directo"],
    "data": [
        "views/pos_payment_method_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "cobro_directo/static/src/js/tiempo.js",
            "cobro_directo_pos/static/src/**/*",
        ],
        # Pantalla del cliente (otra tableta o monitor): que no se apague mientras muestra el QR
        "point_of_sale.customer_display_assets": [
            "cobro_directo_pos/static/src/pantalla_encendida/*",
        ],
    },
    "installable": True,
    "auto_install": True,
}
