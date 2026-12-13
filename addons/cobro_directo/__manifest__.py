{
    "name": "Cobro Directo (CoDi con pey)",
    "summary": "Cobra con CoDi: QR y cobro al celular, con confirmación automática por webhook",
    "description": """
Cobro Directo para Odoo
=======================

Cobra con CoDi® (Banxico) usando la API de pey:

* Proveedor de pago "CoDi" con la llave y el secreto del webhook cifrados.
* QR de CoDi en facturas y pedidos; la factura se marca pagada y se concilia sola al llegar el webhook firmado.
* Cobro directo al celular (notificación push de CoDi) y envío por WhatsApp.
* Modo de prueba que simula todo sin dinero, con webhooks firmados igual que pey.

No es un producto oficial de pey ni de Banxico.
""",
    "version": "19.0.1.0.0",
    "category": "Accounting/Payment Providers",
    "sequence": 350,
    "author": "Cobro Directo para Odoo",
    "website": "https://github.com/Pep1n0-pro/cobro-directo-odoo",
    "license": "Other OSI approved licence",
    "depends": ["account_payment", "sale"],
    "external_dependencies": {"python": ["cryptography", "qrcode"]},
    "data": [
        "security/ir.model.access.csv",
        "security/reglas.xml",
        "data/cobro_data.xml",
        "views/payment_provider_views.xml",
        "views/cobro_views.xml",
        "views/documentos_views.xml",
        "views/pagina_pago_templates.xml",
        "views/pago_en_linea_templates.xml",
        "views/report_invoice.xml",
        "data/payment_method_data.xml",
        "data/payment_provider_data.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "cobro_directo/static/src/js/**/*",
            "cobro_directo/static/src/xml/**/*",
            "cobro_directo/static/src/scss/**/*",
        ],
    },
    "post_init_hook": "post_init_hook",
    "uninstall_hook": "uninstall_hook",
    "installable": True,
    "application": False,
}
