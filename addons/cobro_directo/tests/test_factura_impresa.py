"""QR de CoDi en el PDF y en el correo de la factura, y vista de cobros."""
from datetime import timedelta

from odoo import fields
from odoo.tests import tagged

from .common import CobroDirectoCase


@tagged("post_install", "-at_install")
class TestFacturaImpresa(CobroDirectoCase):

    def _pdf_html(self, factura):
        return str(self.env["ir.actions.report"]._render_qweb_html("account.report_invoice", factura.ids)[0])

    def test_al_publicar_se_prepara_el_qr_impreso(self):
        factura = self._factura(430)
        impreso = factura.cd_cobro_ids
        self.assertEqual(len(impreso), 1)
        self.assertEqual(impreso.origen, "impreso")
        self.assertAlmostEqual(impreso.vence_el, fields.Datetime.now() + timedelta(days=7), delta=timedelta(minutes=5))
        self.assertTrue(factura.access_token, "la liga de pago queda lista para el PDF")
        # Su transacción se queda en borrador: así no se esconde el «Pagar ahora» del portal de Odoo
        self.assertEqual(impreso.transaction_id.state, "draft")
        self.assertTrue(factura._has_to_be_paid() or not self.env["ir.config_parameter"].sudo().get_param(
            "account_payment.enable_portal_payment"))
        # «Cobrar con CoDi» muestra ese mismo QR (es el que el cliente tiene impreso)
        self.assertEqual(self._cobrar(factura), impreso)

    def test_el_pdf_muestra_el_qr_de_codi(self):
        factura = self._factura(430)
        html = self._pdf_html(factura)
        self.assertIn("Paga con CoDi", html)
        self.assertIn("data:image/png;base64,", html)
        self.assertIn(f"/cobro-directo/pagar/factura/{factura.id}?access_token=", html)

    def test_el_pdf_ya_no_trae_qr_si_esta_pagada(self):
        factura = self._factura(430)
        self._enviar(self._aviso(factura.cd_cobro_ids))
        self.assertPagada(factura)
        self.assertNotIn("Paga con CoDi", self._pdf_html(factura))

    def test_el_correo_trae_qr_y_boton_para_pagar(self):
        factura = self._factura(430)
        plantilla = self.env.ref("account.email_template_edi_invoice")
        cuerpo = str(self.env["account.move.send"]._get_default_mail_body(factura, plantilla, "es_MX"))
        self.assertIn("/cobro-directo/qr/", cuerpo)
        self.assertIn(f"/cobro-directo/pagar/factura/{factura.id}?access_token=", cuerpo)
        self.assertIn("con CoDi", cuerpo)

    def test_al_enviar_se_renueva_el_qr_vencido(self):
        factura = self._factura(430)
        viejo = factura.cd_cobro_ids
        viejo.vence_el = fields.Datetime.now() + timedelta(hours=2)  # ya no le queda un día
        factura.action_send_and_print()
        self.assertEqual(len(factura.cd_cobro_ids), 2)
        self.assertTrue(factura._cd_qr_impreso().vence_el > fields.Datetime.now() + timedelta(days=6))

    def test_se_puede_apagar_el_qr_en_facturas(self):
        self.proveedor.cd_qr_en_facturas = False
        factura = self._factura(430)
        self.assertFalse(factura.cd_cobro_ids)
        self.assertNotIn("Paga con CoDi", self._pdf_html(factura))

    def test_tablero_de_cobros(self):
        """La vista de cobros agrupa por estado (pendientes, pagados, vencidos...)."""
        accion = self.env["ir.actions.act_window"]._for_xml_id("cobro_directo.cobro_action")
        self.assertTrue(accion["view_mode"].startswith("kanban"))
        self._factura(100)
        pagada = self._factura(200)
        self._enviar(self._aviso(pagada.cd_cobro_ids))
        grupos = self.env["cobro_directo.cobro"].read_group([], ["monto:sum"], ["estado"])
        estados = {g["estado"]: g["monto"] for g in grupos}
        self.assertGreaterEqual(estados.get("pendiente", 0), 100)
        self.assertGreaterEqual(estados.get("pagado", 0), 200)
