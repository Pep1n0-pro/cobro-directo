"""En bases que ya tenían los datos de ejemplo: fotos de la panadería, un cine y una barra de sushi.

Va al final de la actualización (end-): las cajas nuevas necesitan los campos de todos los módulos del
punto de venta ya cargados (por ejemplo, el pedido desde el celular)."""
from odoo import SUPERUSER_ID, api

from odoo.addons.calzado_teran_demo.hooks import crear_negocios_de_ejemplo, poner_fotos_panaderia


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    poner_fotos_panaderia(env)
    crear_negocios_de_ejemplo(env)
