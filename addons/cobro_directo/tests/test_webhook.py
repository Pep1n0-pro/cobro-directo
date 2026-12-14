"""Pruebas del webhook, de punta a punta por HTTP: firma válida, firma inválida, aviso duplicado y
monto distinto (lo que pidió el reto), más pagos repetidos, vencidos y modo producción."""
import json
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.tests import new_test_user, tagged

from odoo.addons.cobro_directo.cobro_motor import (
    ClientePey,
    QrCreado,
    Transaccion,
    firmar_webhook,
    generar_secreto,
)

from .common import RUTA, CobroDirectoCase


@tagged("post_install", "-at_install")
class TestWebhook(CobroDirectoCase):

    # ------------------------------------------------------------- firma válida
    def test_firma_valida_marca_la_factura_pagada_y_conciliada(self):
        factura = self._factura(430)
        cobro = self._cobrar(factura)
        self.assertEqual(cobro.estado, "pendiente")
        self.assertTrue(cobro.qr_string and cobro.idc and cobro.simulado)
        # Reusa el QR impreso al publicar: su transacción espera en borrador (no esconde «Pagar ahora»)
        self.assertIn(cobro.transaction_id.state, ("draft", "pending"))

        respuesta = self._enviar(self._aviso(cobro))

        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        self.assertEqual(respuesta.json()["estado"], "procesado")
        self.assertEqual(cobro.estado, "pagado")
        self.assertEqual(cobro.transaction_id.state, "done")
        pago_contable = cobro.transaction_id.payment_id
        self.assertTrue(pago_contable, "Odoo debe crear el pago contable")
        self.assertEqual(pago_contable.amount, 430)
        self.assertPagada(factura)
        self.assertEqual(len(cobro.pago_ids), 1)
        self.assertEqual(cobro.pago_ids.resultado, "aplicado")
        evento = self.env["cobro_directo.evento"].search([("webhook_id", "!=", False)], order="id desc", limit=1)
        self.assertEqual(evento.estado, "procesado")

    # ----------------------------------------------------------- firma inválida
    def test_firma_invalida_no_cambia_nada(self):
        factura = self._factura()
        cobro = self._cobrar(factura)
        eventos_antes = self.env["cobro_directo.evento"].search_count([])

        respuesta = self._enviar(self._aviso(cobro), secreto=generar_secreto())

        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(respuesta.json()["estado"], "firma_invalida")
        self.assertEqual(cobro.estado, "pendiente")
        self.assertEqual(factura.payment_state, "not_paid")
        self.assertFalse(cobro.pago_ids)
        self.assertEqual(self.env["cobro_directo.evento"].search_count([]), eventos_antes,
                         "un aviso con firma inválida ni siquiera se registra")

    def test_cuerpo_alterado_despues_de_firmar(self):
        factura = self._factura()
        cobro = self._cobrar(factura)
        cuerpo = json.dumps(self._aviso(cobro)).encode()
        encabezados = firmar_webhook(self.secreto, cuerpo)
        alterado = cuerpo.replace(b'"amount": 430.0', b'"amount": 1.0')
        self.assertNotEqual(cuerpo, alterado)
        respuesta = self._enviar(cuerpo=alterado, encabezados=encabezados)
        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(factura.payment_state, "not_paid")

    def test_sin_encabezados_de_firma(self):
        cobro = self._cobrar(self._factura())
        respuesta = self.url_open("/cobro-directo/webhook", data=json.dumps(self._aviso(cobro)),
                                  headers={"Content-Type": "application/json"})
        self.assertEqual(respuesta.status_code, 401)

    # --------------------------------------------------------- aviso duplicado
    def test_mismo_aviso_dos_veces_se_aplica_una_sola(self):
        factura = self._factura()
        cobro = self._cobrar(factura)
        cuerpo = json.dumps(self._aviso(cobro)).encode()
        encabezados = firmar_webhook(self.secreto, cuerpo)

        primero = self._enviar(cuerpo=cuerpo, encabezados=encabezados)
        segundo = self._enviar(cuerpo=cuerpo, encabezados=encabezados)

        self.assertEqual(primero.json()["estado"], "procesado")
        self.assertEqual(segundo.status_code, 200)
        self.assertEqual(segundo.json()["estado"], "duplicado")
        self.assertEqual(len(cobro.pago_ids), 1)
        pagos = self.env["account.payment"].search([("partner_id", "=", self.cliente.id)])
        self.assertEqual(len(pagos), 1, "un solo pago contable")
        self.assertPagada(factura)

    def test_mismo_pago_con_otro_webhook_id_no_se_repite(self):
        factura = self._factura()
        cobro = self._cobrar(factura)
        aviso = self._aviso(cobro)
        self._enviar(aviso)
        segundo = self._enviar(aviso)  # mismo transactionId, aviso (webhook-id) nuevo
        self.assertEqual(segundo.json()["estado"], "duplicado")
        self.assertEqual(len(cobro.pago_ids), 1)

    # ----------------------------------------------------------- monto distinto
    def test_monto_menor_concilia_parcial_y_pide_revision(self):
        factura = self._factura(430)
        cobro = self._cobrar(factura)
        transaccion_original = cobro.transaction_id

        respuesta = self._enviar(self._aviso(cobro, monto=400))

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(cobro.estado, "monto_distinto")
        self.assertEqual(transaccion_original.state, "error")
        self.assertEqual(cobro.pago_ids.resultado, "monto_distinto")
        self.assertEqual(cobro.pago_ids.transaction_id.payment_id.amount, 400)
        self.assertEqual(factura.payment_state, "partial")
        self.assertAlmostEqual(factura.amount_residual, 30)
        actividades = factura.activity_ids.filtered(lambda a: "monto distinto" in (a.summary or ""))
        self.assertTrue(actividades, "debe quedar una actividad para revisar el pago")

    def test_monto_mayor_paga_y_deja_saldo_a_favor(self):
        factura = self._factura(430)
        cobro = self._cobrar(factura)

        self._enviar(self._aviso(cobro, monto=500))

        self.assertEqual(cobro.estado, "monto_distinto")
        self.assertPagada(factura)
        pago_contable = cobro.pago_ids.transaction_id.payment_id
        self.assertEqual(pago_contable.amount, 500)
        self.assertFalse(pago_contable.is_reconciled, "los $70 de más quedan como saldo a favor")
        self.assertTrue(factura.activity_ids)

    # -------------------------------------------- QR pagado dos veces (duplicado)
    def test_qr_pagado_dos_veces_deja_saldo_a_favor(self):
        factura = self._factura(430)
        cobro = self._cobrar(factura)
        self._enviar(self._aviso(cobro))
        self.assertPagada(factura)

        segundo = self._enviar(self._aviso(cobro))  # otro pago real al mismo QR

        self.assertEqual(segundo.status_code, 200)
        self.assertEqual(cobro.estado, "pagado")
        self.assertEqual(len(cobro.pago_ids), 2)
        duplicado = cobro.pago_ids.filtered(lambda p: p.resultado == "duplicado")
        self.assertTrue(duplicado)
        self.assertFalse(duplicado.transaction_id.payment_id.is_reconciled)
        self.assertTrue(factura.activity_ids.filtered(lambda a: "duplicado" in (a.summary or "")))

    # ------------------------------------------------------------------ vencidos
    def test_cobro_vencido_y_pago_que_llega_tarde(self):
        factura = self._factura()
        cobro = self._cobrar(factura)
        cobro.vence_el = fields.Datetime.now() - timedelta(minutes=1)

        self.env["cobro_directo.cobro"]._cron_revisar_cobros()

        self.assertEqual(cobro.estado, "vencido")
        self.assertEqual(cobro.transaction_id.state, "cancel")
        self.assertEqual(factura.payment_state, "not_paid")

        # El banco lo procesó justo al vencer: el dinero sí llegó y se aplica
        self._enviar(self._aviso(cobro))
        self.assertEqual(cobro.estado, "pagado")
        self.assertEqual(cobro.pago_ids.resultado, "tardio")
        self.assertPagada(factura)

    def test_un_segundo_clic_reusa_el_qr_vigente(self):
        factura = self._factura()
        primero = self._cobrar(factura)
        segundo = self._cobrar(factura)
        self.assertEqual(primero, segundo)
        primero.action_cd_cancelar()
        tercero = self._cobrar(factura)
        self.assertNotEqual(primero, tercero)

    def test_evento_de_otro_tipo_se_ignora(self):
        respuesta = self._enviar({"type": "bank.account.updated", "bankAccountId": "01X", "codiStatus": "ACTIVE"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["estado"], "ignorado")

    def test_pago_sin_cobro_en_odoo(self):
        aviso = {"type": "codi.qr.payment_received", "amount": 10, "transactionId": "01SINCOBRO",
                 "codiQrId": "noexiste", "metadata": {}}
        respuesta = self._enviar(aviso)
        self.assertEqual(respuesta.status_code, 200)
        pago = self.env["cobro_directo.pago"].search([("pey_transaction_id", "=", "01SINCOBRO")])
        self.assertEqual(pago.resultado, "sin_cobro")

    # ---------------------------------------------------------- pedido de venta
    def test_pedido_de_venta_pagado_con_codi(self):
        pedido = self.env["sale.order"].create({
            "partner_id": self.cliente.id,
            "order_line": [Command.create({"product_id": self.servicio.id, "product_uom_qty": 2,
                                           "price_unit": 430, "tax_ids": [Command.clear()]})],
        })
        cobro = self._cobrar(pedido)
        self.assertEqual(cobro.monto, 860)
        self._enviar(self._aviso(cobro))
        self.assertEqual(cobro.estado, "pagado")
        self.assertEqual(pedido.amount_paid, 860)
        self.assertEqual(pedido.state, "sale", "el pedido pagado se confirma solo")

    # ------------------------------------------------------- botón Simular pago
    def test_boton_simular_pago_manda_un_webhook_firmado(self):
        factura = self._factura()
        cobro = self._cobrar(factura)
        asistente = self.env["cobro_directo.simular_pago"].create({"cobro_id": cobro.id, "monto": cobro.monto,
                                                                   "repetir": True})
        self.assertTrue(asistente._url_webhook().endswith("/cobro-directo/webhook"))

        # En pruebas, Odoo 19 solo acepta solicitudes con la cookie del cursor de prueba (url_open la pone)
        def post_de_prueba(url, data=None, headers=None, timeout=None):
            return self.url_open(RUTA, data=data, headers=headers, timeout=timeout)

        with patch("odoo.addons.cobro_directo.wizard.simular_pago.requests.post", side_effect=post_de_prueba):
            resultados = asistente._enviar()
        self.env.invalidate_all()
        self.assertEqual([estado for _, estado in resultados], ["procesado", "duplicado"])
        self.assertPagada(factura)


@tagged("post_install", "-at_install")
class TestWebhookProduccion(CobroDirectoCase):
    """En producción el pago se confirma con la API de pey antes de aplicarse (sin red: se simula)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.secreto_real = generar_secreto()
        cls.proveedor.write({
            "cd_llave_api": "llave-falsa-para-pruebas",
            "cd_secreto_webhook": cls.secreto_real,
            "cd_monto_maximo": 0,
            # Sin QR automático al publicar: en estas pruebas nada debe llamar a internet
            "cd_qr_en_facturas": False,
        })
        cls.proveedor.state = "enabled"

    def _cobro_real(self, factura):
        qr = QrCreado(idc="real123abc", qr_string='{"TYP":19}')
        with patch.object(ClientePey, "crear_qr", return_value=qr) as crear:
            cobro = self._cobrar(factura)
        crear.assert_called_once()
        self.assertFalse(cobro.simulado)
        return cobro

    @staticmethod
    def _transaccion(aviso, estado="PAID"):
        return Transaccion(id=aviso["transactionId"], estado=estado,
                           monto_centavos=round(aviso["amount"] * 100), metodo="CODI")

    def test_confirma_con_pey_antes_de_aplicar(self):
        factura = self._factura()
        cobro = self._cobro_real(factura)
        aviso = self._aviso(cobro)
        with patch.object(ClientePey, "consultar_transaccion", return_value=self._transaccion(aviso)) as consulta:
            respuesta = self._enviar(aviso, secreto=self.secreto_real)
        consulta.assert_called_once_with(aviso["transactionId"])
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        self.assertPagada(factura)

    def test_si_pey_no_lo_reporta_pagado_no_se_aplica(self):
        factura = self._factura()
        cobro = self._cobro_real(factura)
        aviso = self._aviso(cobro)
        with patch.object(ClientePey, "consultar_transaccion",
                          return_value=self._transaccion(aviso, estado="PENDING")):
            respuesta = self._enviar(aviso, secreto=self.secreto_real)
        self.assertEqual(respuesta.status_code, 503)
        self.assertEqual(factura.payment_state, "not_paid")
        self.assertEqual(cobro.estado, "pendiente")

    def test_un_cobro_simulado_nunca_se_paga_en_produccion(self):
        self.proveedor.state = "test"
        factura = self._factura()
        simulado = self._cobrar(factura)
        self.proveedor.state = "enabled"
        aviso = self._aviso(simulado)
        with patch.object(ClientePey, "consultar_transaccion", return_value=self._transaccion(aviso)):
            self._enviar(aviso, secreto=self.secreto_real)
        self.assertEqual(factura.payment_state, "not_paid")
        pago = self.env["cobro_directo.pago"].search([("pey_transaction_id", "=", aviso["transactionId"])])
        self.assertEqual(pago.resultado, "sin_cobro")

    def test_tope_de_un_centavo_en_produccion(self):
        self.proveedor.cd_monto_maximo = 0.01
        with self.assertRaisesRegex(Exception, "tope"):
            self._cobrar(self._factura(430))

    def test_revisar_en_pey_sin_acceso_al_proveedor(self):
        """«Revisar en pey» lo puede tocar quien factura (como el jurado), aunque no vea el proveedor ni sus llaves."""
        usuario = new_test_user(self.env, login="revisa_cd", groups="base.group_user,account.group_account_invoice")
        cobro = self._cobro_real(self._factura())
        self.env.invalidate_all()
        with patch.object(ClientePey, "transacciones_de_qr", return_value=[]):
            accion = cobro.with_user(usuario).action_cd_revisar_en_pey()
        self.assertEqual(accion["tag"], "display_notification")

    def test_la_revision_rescata_pagos_sin_webhook(self):
        factura = self._factura()
        cobro = self._cobro_real(factura)
        aviso = self._aviso(cobro)
        pagada = self._transaccion(aviso)
        # create_date no se puede escribir con el ORM: se envejece el cobro directo en la base
        self.env.cr.execute("UPDATE cobro_directo_cobro SET create_date = now() at time zone 'utc' - interval '5 minutes' "
                            "WHERE id = %s", [cobro.id])
        self.env.invalidate_all()
        with patch.object(ClientePey, "transacciones_de_qr", return_value=[pagada]):
            self.env["cobro_directo.cobro"]._cron_revisar_cobros()
        self.assertEqual(cobro.estado, "pagado")
        self.assertEqual(cobro.pago_ids.origen_aviso, "conciliacion")
        self.assertPagada(factura)
        # Si después llega el webhook de ese mismo pago, no se aplica otra vez
        with patch.object(ClientePey, "consultar_transaccion", return_value=pagada):
            respuesta = self._enviar(aviso, secreto=self.secreto_real)
        self.assertEqual(respuesta.json()["estado"], "duplicado")
        self.assertEqual(len(cobro.pago_ids), 1)
