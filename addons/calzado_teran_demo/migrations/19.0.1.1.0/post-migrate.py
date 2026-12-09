"""En bases que ya tenían los datos de ejemplo: agrega la caja de la panadería."""
from odoo import SUPERUSER_ID, api

from odoo.addons.calzado_teran_demo.hooks import crear_caja_panaderia


def migrate(cr, version):
    crear_caja_panaderia(api.Environment(cr, SUPERUSER_ID, {}))
