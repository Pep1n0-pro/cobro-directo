from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDatosDemo(TransactionCase):
    """Revisa que la base de demostración de Calzado Terán quede lista para cobrar."""

    def _ref(self, nombre):
        return self.env.ref(f"calzado_teran_demo.{nombre}")

    def test_empresa_mexicana(self):
        empresa = self.env.ref("base.main_company")
        self.assertEqual(empresa.name, "Calzado Terán")
        self.assertEqual(empresa.currency_id.name, "MXN")
        self.assertEqual(empresa.country_id.code, "MX")
        self.assertEqual(empresa.chart_template, "mx")
        self.assertEqual(empresa.account_price_include, "tax_included")
        self.assertTrue(empresa.logo)

    def test_servicios_y_productos(self):
        media_suela = self._ref("servicio_media_suela")
        self.assertEqual(media_suela.list_price, 280)
        self.assertTrue(media_suela.available_in_pos)
        self.assertTrue(media_suela.taxes_id, "Los servicios deben llevar IVA")

        prueba = self._ref("producto_prueba_centavo")
        self.assertAlmostEqual(prueba.list_price, 0.01)
        self.assertFalse(prueba.taxes_id, "La prueba de $0.01 no lleva impuestos")

    def test_facturas(self):
        pendiente = self._ref("factura_maria_pendiente")
        self.assertEqual(pendiente.state, "posted")
        self.assertEqual(pendiente.payment_state, "not_paid")
        # IVA incluido: 280 + 150 = 430 exactos
        self.assertAlmostEqual(pendiente.amount_total, 430.0)

        vencida = self._ref("factura_buen_paso_vencida")
        self.assertLess(vencida.invoice_date_due, vencida.invoice_date.today())

        centavo = self._ref("factura_prueba_centavo")
        self.assertAlmostEqual(centavo.amount_total, 0.01)
        self.assertEqual(centavo.currency_id.name, "MXN")

        pagada = self._ref("factura_ana_pagada")
        self.assertIn(pagada.payment_state, ("paid", "in_payment"))

        self.assertEqual(self._ref("factura_uniformes_borrador").state, "draft")

    def test_clientes_sin_telefono(self):
        """Ningún cliente de ejemplo tiene teléfono: así no se manda un cobro a un celular real."""
        for nombre in ("cliente_maria_lopez", "cliente_jose_ramirez", "cliente_ana_castillo",
                       "cliente_zapateria_buen_paso", "cliente_uniformes_valle"):
            self.assertFalse(self._ref(nombre).phone, nombre)

    def test_pedidos_y_punto_de_venta(self):
        self.assertEqual(self._ref("pedido_uniformes_confirmado").state, "sale")
        self.assertEqual(self._ref("cotizacion_maria").state, "draft")
        panaderia = self._ref("pos_panaderia")
        self.assertEqual(panaderia.name, "Panadería La Vecina")
        self.assertEqual(self._ref("pan_concha").list_price, 10)
        caja = self._ref("pos_mostrador")
        self.assertEqual(caja.name, "Mostrador Terán")
        self.assertTrue(caja.payment_method_ids)

    def test_otros_negocios_con_fotos(self):
        """Un cine y una barra de sushi de ejemplo, cada uno con su producto de $0.01 y fotos."""
        self.assertTrue(self._ref("pan_concha").image_1920, "los panes llevan foto")
        for caja_id, prueba_id in (("pos_cine", "cine_prueba"), ("pos_sushi", "sushi_prueba")):
            caja = self._ref(caja_id)
            productos = self.env["product.template"].search(
                [("pos_categ_ids", "in", caja.iface_available_categ_ids.ids)])
            self.assertGreaterEqual(len(productos), 7, caja.name)
            self.assertTrue(all(productos.mapped("image_1920")), f"{caja.name}: todos con foto")
            self.assertEqual(self._ref(prueba_id).list_price, 0.01)
            self.assertTrue(caja.payment_method_ids)
        self.assertEqual(self._ref("cine_boleto_prueba").list_price, 0.01, "boleto de prueba para imprimir")
