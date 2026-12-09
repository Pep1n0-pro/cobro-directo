from unittest.mock import patch

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from odoo.addons.cobro_directo.cobro_motor import ClientePey, ClienteSimulado, generar_secreto

LLAVE_FALSA = "pey_llave_de_prueba_1234567890_abcd"


@tagged("post_install", "-at_install")
class TestProveedorCoDi(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.proveedor = cls.env.ref("cobro_directo.payment_provider_cobro_directo")
        cls.proveedor.write({"state": "test"})

    def test_proveedor_y_metodo_de_pago(self):
        self.assertEqual(self.proveedor.code, "cobro_directo")
        self.assertEqual(self.proveedor.name, "CoDi")
        self.assertIn("codi", self.proveedor.payment_method_ids.mapped("code"))
        self.assertEqual(self.proveedor._get_supported_currencies(), self.env.ref("base.MXN"))
        self.assertFalse(self.proveedor.support_tokenization)

    def test_la_llave_se_guarda_cifrada(self):
        self.proveedor.cd_llave_api = LLAVE_FALSA
        cifrada = self.proveedor.sudo().cd_llave_cifrada
        self.assertTrue(cifrada.startswith("fernet:"))
        self.assertNotIn(LLAVE_FALSA, cifrada)
        # Ni en la base de datos cruda aparece la llave
        self.env.flush_all()
        self.env.cr.execute("SELECT cd_llave_cifrada FROM payment_provider WHERE id = %s", [self.proveedor.id])
        self.assertNotIn(LLAVE_FALSA, self.env.cr.fetchone()[0])
        # Se puede leer de regreso, y en pantalla nunca se muestra
        self.assertEqual(self.proveedor._cd_llave(), LLAVE_FALSA)
        self.proveedor.invalidate_recordset()
        self.assertFalse(self.proveedor.cd_llave_api)
        self.assertIn("…abcd", self.proveedor.cd_llave_resumen)

    def test_guardar_vacio_no_borra_la_llave(self):
        self.proveedor.cd_llave_api = LLAVE_FALSA
        self.proveedor.write({"cd_llave_api": False, "cd_minutos_vigencia": 20})
        self.assertEqual(self.proveedor._cd_llave(), LLAVE_FALSA)

    def test_secreto_del_webhook(self):
        secreto = generar_secreto()
        self.proveedor.cd_secreto_webhook = secreto
        self.assertNotIn(secreto, self.proveedor.sudo().cd_secreto_cifrado)
        self.assertEqual(self.proveedor._cd_secreto(), secreto)
        with self.assertRaises(ValidationError):
            self.proveedor.cd_secreto_webhook = "no-empieza-con-whsec"

    def test_en_simulacion_se_genera_un_secreto(self):
        self.proveedor.sudo().cd_secreto_cifrado = False
        secreto = self.proveedor._cd_secreto()
        self.assertTrue(secreto.startswith("whsec_"))
        self.assertEqual(self.proveedor._cd_secreto(), secreto, "se guarda y se reusa")
        self.assertTrue(self.proveedor.sudo().cd_secreto_simulado)

    def test_el_secreto_de_simulacion_no_sirve_para_produccion(self):
        """Si se pasara a producción con el secreto simulado, pey recibiría 401 en cada pago real."""
        self.proveedor.sudo().cd_secreto_cifrado = False
        self.proveedor._cd_secreto()
        self.proveedor.cd_llave_api = LLAVE_FALSA
        with self.assertRaises(ValidationError):
            self.proveedor.state = "enabled"
        self.proveedor.cd_secreto_webhook = generar_secreto()  # el que daría pey
        self.assertFalse(self.proveedor.sudo().cd_secreto_simulado)
        self.proveedor.state = "enabled"

    def test_produccion_exige_llave_y_secreto(self):
        self.proveedor.sudo().write({"cd_llave_cifrada": False, "cd_secreto_cifrado": False})
        with self.assertRaises(ValidationError):
            self.proveedor.state = "enabled"

    def test_cliente_segun_el_modo(self):
        self.assertIsInstance(self.proveedor._cd_cliente(), ClienteSimulado)
        self.proveedor.write({"cd_llave_api": LLAVE_FALSA, "cd_secreto_webhook": generar_secreto()})
        self.proveedor.state = "enabled"
        cliente = self.proveedor._cd_cliente()
        self.assertIsInstance(cliente, ClientePey)
        self.assertNotIn(LLAVE_FALSA, repr(cliente))

    def test_tope_de_cobro_real(self):
        self.proveedor.write({"cd_llave_api": LLAVE_FALSA, "cd_secreto_webhook": generar_secreto(),
                              "cd_monto_maximo": 0.01})
        self.proveedor._cd_validar_monto(500_00)  # en simulación no hay tope
        self.proveedor.state = "enabled"
        self.proveedor._cd_validar_monto(1)
        with self.assertRaises(UserError):
            self.proveedor._cd_validar_monto(2)
        self.proveedor.cd_monto_maximo = 0  # sin tope
        self.proveedor._cd_validar_monto(500_00)

    def test_vigencia_minima(self):
        with self.assertRaises(ValidationError):
            self.proveedor.cd_minutos_vigencia = 5
        self.proveedor.cd_minutos_vigencia = 6
        self.assertEqual(self.proveedor._cd_expiracion_segundos(), 360)

    def test_url_del_webhook(self):
        self.env["ir.config_parameter"].sudo().set_param("web.base.url", "https://cobro.ejemplo.mx")
        self.proveedor.invalidate_recordset(["cd_url_webhook"])
        self.assertEqual(self.proveedor.cd_url_webhook, "https://cobro.ejemplo.mx/cobro-directo/webhook")

    def test_probar_conexion(self):
        accion = self.proveedor.action_cd_probar_conexion()
        self.assertEqual(accion["params"]["type"], "info", "en simulación no se llama a pey")
        self.proveedor.write({"cd_llave_api": LLAVE_FALSA, "cd_secreto_webhook": generar_secreto()})
        self.proveedor.state = "enabled"
        with patch.object(ClientePey, "transacciones_recientes", return_value=[]) as consulta:
            accion = self.proveedor.action_cd_probar_conexion()
        consulta.assert_called_once()
        self.assertEqual(accion["params"]["type"], "success")
