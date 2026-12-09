"""Cobros CoDi en el punto de venta: QR sin transacción contable, aviso a la caja y casos raros."""
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.cobro_directo.tests.common import RUTA, CobroDirectoCase


@tagged("post_install", "-at_install")
class TestCobroPuntoDeVenta(CobroDirectoCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        banco = cls.env["account.journal"].search(
            [("type", "=", "bank"), ("company_id", "=", cls.env.company.id)], limit=1)
        cls.metodo = cls.env["pos.payment.method"].create({
            "name": "CoDi (prueba)",
            "journal_id": banco.id,
            "payment_method_type": "terminal",
            "use_payment_terminal": "cobro_directo",
        })
        cls.config = cls.env["pos.config"].create({
            "name": "Caja CoDi de prueba",
            "payment_method_ids": [Command.set(cls.metodo.ids)],
        })
        cls.sesion = cls.env["pos.session"].create({"config_id": cls.config.id, "user_id": cls.env.uid})

    def _cobro_caja(self, monto=280.0):
        datos = self.metodo.cd_crear_cobro_pos({
            "amount": monto, "order_uuid": "orden-uuid-1", "order_name": "Mostrador/0001",
            "line_uuid": f"linea-{monto}", "session_id": self.sesion.id,
        })
        return datos, self.env["cobro_directo.cobro"].browse(datos["id"])

    def test_crear_cobro_muestra_qr_y_no_crea_transaccion(self):
        datos, cobro = self._cobro_caja()
        self.assertEqual(datos["estado"], "pendiente")
        self.assertTrue(datos["qr"].startswith("data:image/png;base64,"))
        self.assertTrue(datos["vence_ms"])
        self.assertTrue(datos["simulado"])
        self.assertEqual(cobro.origen, "pos")
        self.assertEqual(cobro.pos_config_id, self.config)
        self.assertFalse(cobro.transaction_id, "en la caja no hay transacción: la venta registra su pago")
        self.assertTrue(self.metodo.cd_simulado)
        self.assertTrue(self.metodo.image, "el botón de la caja lleva el ícono de CoDi")

    def test_pago_avisa_a_la_caja_y_no_duplica_el_dinero(self):
        _datos, cobro = self._cobro_caja()
        pagos_antes = self.env["account.payment"].search_count([])
        transacciones_antes = self.env["payment.transaction"].search_count([])
        with patch.object(type(self.env["pos.config"]), "_notify") as aviso:
            respuesta = self._enviar(self._aviso(cobro))
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        self.assertEqual(cobro.estado, "pagado")
        self.assertEqual(cobro.pago_ids.resultado, "aplicado")
        # La caja recibe el aviso por websocket con el estado "pagado"
        canal, datos = aviso.call_args.args
        self.assertEqual(canal, "COBRO_DIRECTO_ESTADO")
        self.assertEqual((datos["id"], datos["estado"]), (cobro.id, "pagado"))
        self.assertTrue(datos["pey_transaction_id"])
        # Ni pagos contables ni transacciones extra: eso lo hace la venta al cerrar la caja
        self.assertEqual(self.env["account.payment"].search_count([]), pagos_antes)
        self.assertEqual(self.env["payment.transaction"].search_count([]), transacciones_antes)
        self.assertEqual(self.metodo.cd_estado_cobro(cobro.id)["estado"], "pagado")

    def test_monto_distinto_no_valida_la_venta(self):
        _datos, cobro = self._cobro_caja(280)
        self._enviar(self._aviso(cobro, monto=200))
        self.assertEqual(cobro.estado, "monto_distinto")
        self.assertEqual(cobro.pago_ids.resultado, "monto_distinto")
        self.assertTrue(cobro.activity_ids, "debe quedar una actividad para revisar")

    def test_pago_despues_de_cancelar(self):
        _datos, cobro = self._cobro_caja()
        self.assertEqual(self.metodo.cd_cancelar_cobro(cobro.id)["estado"], "cancelado")
        self._enviar(self._aviso(cobro))
        self.assertEqual(cobro.estado, "cancelado")
        self.assertEqual(cobro.pago_ids.resultado, "tardio")
        self.assertTrue(cobro.activity_ids, "un pago fuera de tiempo se revisa (¿devolver?)")

    def test_simular_desde_la_caja(self):
        _datos, cobro = self._cobro_caja()

        def post_de_prueba(url, data=None, headers=None, timeout=None):
            return self.url_open(RUTA, data=data, headers=headers, timeout=timeout)

        with patch("odoo.addons.cobro_directo.wizard.simular_pago.requests.post", side_effect=post_de_prueba):
            resultado = self.metodo.cd_simular_pago(cobro.id)
        self.env.invalidate_all()
        self.assertEqual(resultado, {"codigo": 200, "estado": "procesado"})
        self.assertEqual(cobro.estado, "pagado")

    def test_solo_con_sesion_abierta_de_esa_caja(self):
        otra = self.env["pos.config"].create({"name": "Otra caja"})
        otra.payment_method_ids -= self.metodo  # Odoo le pone solos los métodos existentes
        sesion_otra = self.env["pos.session"].create({"config_id": otra.id, "user_id": self.env.uid})
        with self.assertRaises(UserError):
            self.metodo.cd_crear_cobro_pos({"amount": 10, "session_id": sesion_otra.id})
