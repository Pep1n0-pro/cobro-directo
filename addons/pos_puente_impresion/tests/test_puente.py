from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPuente(TransactionCase):
    def test_campos_en_la_caja(self):
        caja = self.env["pos.config"].search([], limit=1)
        self.assertFalse(caja.puente_activo, "Viene apagado: solo se usa si se activa en la caja")
        self.assertEqual(caja.puente_impresora, "tickets")
        self.assertEqual(caja.puente_ancho_puntos, 576)

    def test_campos_llegan_a_la_caja(self):
        """La caja (JavaScript) recibe los campos para decidir si imprime por el Puente."""
        caja = self.env["pos.config"].search([], limit=1)
        campos = self.env["pos.config"]._load_pos_data_fields(caja)
        if campos:  # lista vacía = Odoo manda todos los campos
            for campo in ("puente_activo", "puente_impresora", "puente_ancho_puntos"):
                self.assertIn(campo, campos)
