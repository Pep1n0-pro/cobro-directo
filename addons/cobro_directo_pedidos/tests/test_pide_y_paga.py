"""Pide y paga: pedido hecho en el celular, pagado en línea con CoDi y confirmado por el webhook de pey."""
import re
import uuid
from unittest.mock import patch

from odoo import Command, fields
from odoo.tests import tagged

from odoo.addons.cobro_directo.tests.common import CobroDirectoCase


@tagged("post_install", "-at_install")
class TestPideYPaga(CobroDirectoCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        efectivo = cls.env["pos.payment.method"].create({
            "name": "Efectivo (prueba pedidos)",
            "journal_id": cls.env["account.journal"].search(
                [("type", "=", "cash"), ("company_id", "=", cls.env.company.id)], limit=1).id,
        })
        cls.config = cls.env["pos.config"].create({
            "name": "Panadería de prueba",
            "payment_method_ids": [Command.set(efectivo.ids)],
        })
        cls.config.cd_activar_pide_y_paga()
        cls.pan = cls.env["product.product"].create({
            "name": "Concha (prueba)", "list_price": 12, "available_in_pos": True, "taxes_id": [Command.clear()],
        })

    def _pedido(self):
        """Pedido sin pagar, como lo deja el menú del celular en la caja."""
        self.config.open_ui()
        sesion = self.config.current_session_id
        uid = str(uuid.uuid4())
        datos = {
            "uuid": uid, "name": f"Pedido {uid[:6]}", "session_id": sesion.id, "user_id": self.env.uid,
            "partner_id": False, "access_token": str(uuid.uuid4()), "amount_paid": 0, "amount_return": 0,
            "state": "draft", "amount_tax": 0, "amount_total": 12,
            "date_order": fields.Datetime.to_string(fields.Datetime.now()), "fiscal_position_id": False,
            "lines": [[0, 0, {
                "product_id": self.pan.id, "qty": 1, "discount": 0, "tax_ids": [(6, 0, [])],
                "price_unit": 12, "price_subtotal": 12, "price_subtotal_incl": 12, "pack_lot_ids": [],
            }]],
            "payment_ids": [],
        }
        resultado = self.env["pos.order"].sync_from_ui([datos])
        orden_id = next(o["id"] for o in resultado["pos.order"] if o["uuid"] == uid)
        return self.env["pos.order"].browse(orden_id)

    def _transaccion(self, orden):
        """Lo que hace /pos/pay/transaction al elegir CoDi en el formulario de pago de Odoo."""
        metodo_pago = self.proveedor.payment_method_ids[:1]
        return self.env["payment.transaction"].create({
            "provider_id": self.proveedor.id,
            "payment_method_id": metodo_pago.id,
            "reference": self.env["payment.transaction"]._compute_reference(
                self.proveedor.code, pos_order_id=orden.id),
            "amount": orden.amount_total,
            "currency_id": orden.currency_id.id,
            "partner_id": self.env.company.partner_id.id,
            "operation": "online_redirect",
            "pos_order_id": orden.id,
        })

    def test_la_caja_queda_lista_para_pide_y_paga(self):
        self.assertEqual(self.config.self_ordering_mode, "mobile")
        self.assertEqual(self.config.self_ordering_pay_after, "each")
        metodo = self.config.self_order_online_payment_method_id
        self.assertTrue(metodo.is_online_payment)
        self.assertEqual(metodo.online_payment_provider_ids, self.proveedor)
        self.assertTrue(self.proveedor.is_published)
        self.assertTrue(self.config.has_valid_self_payment_method())

    def test_pedido_pagado_con_codi_llega_pagado_a_la_caja(self):
        orden = self._pedido()
        self.assertEqual(orden.state, "draft")
        tx = self._transaccion(orden)

        # El formulario de Odoo manda al cliente a la página del QR de CoDi
        html = str(tx._get_processing_values()["redirect_form_html"])
        self.assertIn(f"/cobro-directo/en-linea/{tx.id}", html)
        token = re.search(r'name="access_token" value="([^"]+)"', html).group(1)

        self.authenticate(None, None)  # el cliente, sin sesión
        self.assertEqual(self.url_open(f"/cobro-directo/en-linea/{tx.id}?access_token=falso").status_code, 404)
        pagina = self.url_open(f"/cobro-directo/en-linea/{tx.id}?access_token={token}")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn("$12.00", pagina.text)
        # El número para recoger (el que anuncia la caja) se ve en la página de pago
        self.assertTrue(orden.tracking_number)
        self.assertIn("Tu número para recoger", pagina.text)
        self.assertIn(f"<strong>{orden.tracking_number}</strong>", pagina.text)
        self.env.invalidate_all()
        cobro = self.env["cobro_directo.cobro"].search([("transaction_id", "=", tx.id)])
        self.assertEqual((len(cobro), cobro.estado, cobro.origen), (1, "pendiente", "en_linea"))
        self.assertIn(f"/cobro-directo/qr/{cobro.id}.png", pagina.text)
        # Recargar la página no crea otro cobro
        self.url_open(f"/cobro-directo/en-linea/{tx.id}?access_token={token}")
        self.env.invalidate_all()
        self.assertEqual(self.env["cobro_directo.cobro"].search_count([("transaction_id", "=", tx.id)]), 1)

        # Llega el webhook firmado de pey: la transacción se confirma y la caja recibe el pedido pagado
        with patch.object(type(self.env["pos.config"]), "_notify") as aviso_caja:
            respuesta = self._enviar(self._aviso(cobro))
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        self.assertEqual(cobro.estado, "pagado")
        self.assertEqual(tx.state, "done")
        self.assertEqual(orden.state, "paid")
        self.assertEqual(orden.payment_ids.payment_method_id, self.config.self_order_online_payment_method_id)
        self.assertIn("ONLINE_PAYMENTS_NOTIFICATION", [c.args[0] for c in aviso_caja.call_args_list])

        # La página ya se ve pagada
        self.assertIn('id="pagado" class=""', self.url_open(f"/cobro-directo/en-linea/{tx.id}?access_token={token}").text)

    def test_aviso_por_whatsapp_con_comprobante(self):
        self.proveedor.cd_whatsapp_pedidos = "55 1234 5678"
        orden = self._pedido()
        tx = self._transaccion(orden)
        html = str(tx._get_processing_values()["redirect_form_html"])
        token = re.search(r'name="access_token" value="([^"]+)"', html).group(1)
        self.authenticate(None, None)
        pagina = self.url_open(f"/cobro-directo/en-linea/{tx.id}?access_token={token}")
        self.assertIn("https://wa.me/525512345678?text=", pagina.text)
        self.env.invalidate_all()
        cobro = self.env["cobro_directo.cobro"].search([("transaction_id", "=", tx.id)])

        ruta = f"/cobro-directo/comprobante/{cobro.id}?access_token={cobro._cd_token()}"
        self.assertIn("no está pagado", self.url_open(ruta).text)
        self.assertEqual(self.url_open(f"/cobro-directo/comprobante/{cobro.id}?access_token=falso").status_code, 404)
        self._enviar(self._aviso(cobro))
        self.assertIn("Pagado con CoDi", self.url_open(ruta).text)

    def test_pagar_al_mismo_celular(self):
        orden = self._pedido()
        tx = self._transaccion(orden)
        html = str(tx._get_processing_values()["redirect_form_html"])
        token = re.search(r'name="access_token" value="([^"]+)"', html).group(1)
        self.authenticate(None, None)
        pagina = self.url_open(f"/cobro-directo/en-linea/{tx.id}?access_token={token}")
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', pagina.text).group(1)
        respuesta = self.url_open(f"/cobro-directo/en-linea/{tx.id}/celular",
                                  data={"csrf_token": csrf, "access_token": token, "telefono": "5512345678"})
        self.assertIn("te enviamos el cobro al celular …5678", respuesta.text)
        self.env.invalidate_all()
        cobros = self.env["cobro_directo.cobro"].search([("transaction_id", "=", tx.id)])
        push = cobros.filtered(lambda c: c.tipo == "push")
        self.assertEqual(push.estado, "pendiente")
        self.assertEqual((cobros - push).estado, "cancelado", "el QR se da de baja")

        # Límite general por hora: nadie puede usar el QR del mostrador para llenar de cobros otros celulares
        with patch("odoo.addons.cobro_directo.controllers.pago_en_linea.MAX_PUSH_EN_LINEA_POR_HORA", 1):
            respuesta = self.url_open(f"/cobro-directo/en-linea/{tx.id}/celular",
                                      data={"csrf_token": csrf, "access_token": token, "telefono": "5587654321"})
        self.assertIn("Ya enviamos varias solicitudes", respuesta.text)
        self.env.invalidate_all()
        self.assertEqual(self.env["cobro_directo.cobro"].search_count(
            [("transaction_id", "=", tx.id), ("tipo", "=", "push")]), 1)

    def test_con_dinero_real_un_pedido_mayor_al_tope_avisa_al_cliente(self):
        orden = self._pedido()  # $12, tope de pruebas de $0.01
        tx = self._transaccion(orden)
        html = str(tx._get_processing_values()["redirect_form_html"])
        token = re.search(r'name="access_token" value="([^"]+)"', html).group(1)
        self.proveedor.cd_monto_maximo = 0.01
        self.authenticate(None, None)
        with patch.object(type(self.proveedor), "_cd_es_simulacion", return_value=False):
            pagina = self.url_open(f"/cobro-directo/en-linea/{tx.id}?access_token={token}")
        self.assertIn("solo acepta pagos de hasta $0.01", pagina.text)
        self.assertNotIn("Proveedores de pago", pagina.text, "nada de instrucciones para el administrador")
        self.env.invalidate_all()
        self.assertFalse(self.env["cobro_directo.cobro"].search_count([("transaction_id", "=", tx.id)]))
