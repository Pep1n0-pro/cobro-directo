"""En bases que ya tenían el cine de ejemplo: agrega el boleto de prueba de $0.01 (Sala 1)."""
from odoo import SUPERUSER_ID, api

from odoo.addons.calzado_teran_demo.hooks import crear_negocios_de_ejemplo


def migrate(cr, version):
    crear_negocios_de_ejemplo(api.Environment(cr, SUPERUSER_ID, {}))
