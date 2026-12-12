"""Descuento por pagar con CoDi: configuración de la caja y datos que recibe el punto de venta."""
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDescuentoCodi(TransactionCase):

    def test_activar_el_descuento_en_una_caja(self):
        caja = self.env["pos.config"].create({"name": "Caja con descuento CoDi"})
        caja.cd_activar_descuento_codi(3)
        producto = self.env.ref("cobro_directo_descuento.producto_descuento_codi")
        self.assertEqual(caja.cd_descuento_codi, 3)
        self.assertTrue(caja.module_pos_discount)
        self.assertEqual(caja.discount_product_id, producto)
        self.assertFalse(producto.taxes_id, "el descuento no lleva impuestos")
        campos = self.env["pos.config"]._load_pos_data_fields(caja)
        # Lista vacía = la caja carga todos los campos de su configuración
        self.assertTrue(not campos or "cd_descuento_codi" in campos)

    def test_el_descuento_tiene_limites(self):
        caja = self.env["pos.config"].create({"name": "Caja con descuento CoDi"})
        with self.assertRaises(ValidationError):
            caja.cd_descuento_codi = 80
        with self.assertRaises(ValidationError):
            caja.cd_descuento_codi = -1
