{
    "name": "Cobro Directo: guía de la demo",
    "summary": "Guía paso a paso para probar la demo: caja, Pide y paga, factura y tablero de cobros",
    "description": """
Guía de la demo
===============

Para quien entra a probar la demo (por ejemplo, el jurado):

* Al entrar se abre la «Guía de la demo» las primeras 2 visitas en cada navegador (no por usuario:
  varias personas pueden compartir el mismo usuario). Se puede cerrar o pedir que no vuelva a salir.
* El botón «Guía» de la barra de arriba la abre cuando se quiera.
* Cada recorrido señala en pantalla dónde tocar (caja → Pan de prueba → Pagar → CoDi; factura →
  Confirmar → Cobrar con CoDi; tablero de cobros). Los menús de «Pide y paga» salen con su QR para
  abrirlos en el celular.

La guía solo señala: no toca, no paga y no cambia nada en el servidor (guarda su avance en el
navegador). No se muestra sola a los administradores.

Es solo para la demo: los módulos de Cobro Directo funcionan igual sin ella.
""",
    "version": "19.0.1.0.0",
    "category": "Hidden",
    "author": "Cobro Directo para Odoo",
    "website": "https://github.com/Pep1n0-pro/cobro-directo",
    "license": "Other OSI approved licence",
    "depends": ["cobro_directo_pedidos"],
    "data": [],
    "assets": {
        "web.assets_backend": [
            "cobro_directo_guia/static/src/recorridos.js",
            "cobro_directo_guia/static/src/guia.js",
            "cobro_directo_guia/static/src/guia.scss",
            "cobro_directo_guia/static/src/backend/**/*",
        ],
        "point_of_sale._assets_pos": [
            "cobro_directo_guia/static/src/recorridos.js",
            "cobro_directo_guia/static/src/guia.js",
            "cobro_directo_guia/static/src/guia.scss",
        ],
    },
    "installable": True,
    "application": False,
}
