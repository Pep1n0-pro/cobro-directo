"""Cobros CoDi en el punto de venta: QR sin transacción contable, aviso a la caja y casos raros."""
import base64
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.cobro_directo.cobro_motor import TIPO_PAGO_PUSH, payload_pago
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

    def test_en_la_caja_el_qr_dura_poco(self):
        self.proveedor.cd_minutos_vigencia_pos = 8
        _datos, cobro = self._cobro_caja()
        minutos = (cobro.vence_el - cobro.create_date).total_seconds() / 60
        self.assertAlmostEqual(minutos, 8, delta=0.5)

    def test_cambiar_el_qr_por_cobro_al_celular(self):
        _datos, qr = self._cobro_caja(280)
        with self.assertRaises(UserError):
            self.metodo.cd_enviar_celular_pos(qr.id, "123")
        datos = self.metodo.cd_enviar_celular_pos(qr.id, "55 1234 5678")
        push = self.env["cobro_directo.cobro"].browse(datos["id"])
        self.assertEqual((datos["tipo"], datos["telefono_final"], datos["estado"]), ("push", "5678", "pendiente"))
        self.assertEqual(push.monto, 280)
        self.assertEqual(push.pos_config_id, self.config)
        self.assertEqual(push.pos_line_uuid, "linea-280", "la venta se liga al cobro nuevo")
        self.assertEqual(qr.estado, "cancelado")
        self.assertFalse(qr.pos_line_uuid)
        # El cliente acepta el cobro en su banco
        aviso = payload_pago(TIPO_PAGO_PUSH, 28000, push.pey_transaction_id, metadata_externa={"cobro": push.name})
        with patch.object(type(self.env["pos.config"]), "_notify") as aviso_caja:
            self._enviar(aviso)
        self.assertEqual(push.estado, "pagado")
        self.assertEqual(aviso_caja.call_args.args[1]["id"], push.id)

    def test_reenviar_el_cobro_al_celular(self):
        _datos, qr = self._cobro_caja(90)
        primero = self.env["cobro_directo.cobro"].browse(self.metodo.cd_enviar_celular_pos(qr.id, "5512345678")["id"])
        # No le llegó: se reenvía al mismo número sin volver a escribirlo
        datos = self.metodo.cd_enviar_celular_pos(primero.id, False)
        segundo = self.env["cobro_directo.cobro"].browse(datos["id"])
        self.assertNotEqual(segundo, primero)
        self.assertEqual((segundo.tipo, segundo.telefono, segundo.monto), ("push", primero.telefono, 90))
        self.assertEqual(segundo.pos_line_uuid, "linea-90", "la venta sigue al cobro nuevo")
        self.assertEqual(primero.estado, "cancelado")
        # O a otro número
        tercero = self.metodo.cd_enviar_celular_pos(segundo.id, "55 8765 4321")
        self.assertEqual(tercero["telefono_final"], "4321")

    def test_qr_grande_para_el_ticket(self):
        _datos, qr = self._cobro_caja(45)
        url = self.metodo.cd_qr_ticket(qr.id, 448)
        self.assertTrue(url.startswith("data:image/png;base64,"))
        png = base64.b64decode(url.split(",", 1)[1])
        ancho = int.from_bytes(png[16:20], "big")  # ancho en la cabecera IHDR del PNG
        self.assertLessEqual(ancho, 448)
        self.assertGreater(ancho, 300, "el QR del ticket debe ocupar casi todo el ancho")

    def test_al_recargar_la_caja_recupera_el_cobro_de_la_linea(self):
        _datos, qr = self._cobro_caja(150)
        recuperado = self.metodo.cd_cobro_de_linea("linea-150")
        self.assertEqual((recuperado["id"], recuperado["estado"]), (qr.id, "pendiente"))
        self.assertTrue(recuperado["qr"].startswith("data:image/png;base64,"), "vuelve con su QR")
        self.assertFalse(self.metodo.cd_cobro_de_linea("linea-que-no-existe"))
        self.assertFalse(self.metodo.cd_cobro_de_linea(False))
        # Si se cambió a cobro al celular, se recupera el cobro nuevo
        push = self.metodo.cd_enviar_celular_pos(qr.id, "55 1234 5678")
        self.assertEqual(self.metodo.cd_cobro_de_linea("linea-150")["id"], push["id"])

    def test_solo_con_sesion_abierta_de_esa_caja(self):
        otra = self.env["pos.config"].create({"name": "Otra caja"})
        otra.payment_method_ids -= self.metodo  # Odoo le pone solos los métodos existentes
        sesion_otra = self.env["pos.session"].create({"config_id": otra.id, "user_id": self.env.uid})
        with self.assertRaises(UserError):
            self.metodo.cd_crear_cobro_pos({"amount": 10, "session_id": sesion_otra.id})
