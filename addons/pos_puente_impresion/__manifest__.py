{
    "name": "Punto de venta: imprimir con la app Puente de impresión (Android)",
    "summary": "El POS de Odoo imprime tickets en impresoras de red o Bluetooth a través de la app Android «Puente de impresión»",
    "description": """
Si la caja de Odoo se abre en una tableta Android que tiene la app «Puente de impresión»
(escucha en 127.0.0.1:8765), los tickets se convierten a ESC/POS y se mandan a la impresora
sin diálogo de impresión. Si la app no está, se imprime como siempre (navegador).
""",
    "version": "19.0.1.0.0",
    "category": "Sales/Point of Sale",
    "author": "Cobro Directo para Odoo",
    "license": "Other OSI approved licence",
    "depends": ["point_of_sale"],
    "data": ["views/pos_config_views.xml"],
    "assets": {
        "point_of_sale._assets_pos": ["pos_puente_impresion/static/src/**/*"],
    },
    "installable": True,
}
