"""Quien cobra no es administrador: los botones de cobro deben servir sin acceso al proveedor de pago."""
from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from .common import CobroDirectoCase


@tagged("post_install", "-at_install")
class TestPermisosAlCobrar(CobroDirectoCase):

    def test_facturacion_cobra_con_codi_sin_ver_el_proveedor(self):
        """Un usuario de facturación (como el del jurado) toca «Cobrar con CoDi» y ve el QR ya preparado."""
        usuario = new_test_user(self.env, login="factura_cd", groups="base.group_user,account.group_account_invoice")
        with self.assertRaises(AccessError):
            self.proveedor.with_user(usuario).read(["state"])

        factura = self._factura(430)
        impreso = factura.cd_cobro_ids
        # Como en la demo: el proveedor no está ya leído en memoria (en una petición nueva no lo estaría)
        self.env.invalidate_all()

        accion = factura.with_user(usuario).action_cd_cobrar_qr()
        self.assertEqual(accion["res_id"], impreso.id, "reusa el QR pendiente en vez de fallar o crear otro")
