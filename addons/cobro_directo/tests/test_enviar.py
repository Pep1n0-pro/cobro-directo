"""Cobro al celular (push de CoDi), WhatsApp (wa.me) y página pública de pago."""
import re
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.cobro_directo.cobro_motor import (
    TIPO_PAGO_PUSH,
    ClienteSimulado,
    ErrorPey,
    generar_secreto,
    payload_pago,
)

from .common import CobroDirectoCase


@tagged("post_install", "-at_install")
class TestEnviarCobro(CobroDirectoCase):

    def _asistente(self, modelo, documento, **valores):
        return self.env[modelo].with_context(active_model=documento._name, active_id=documento.id).create(valores)

    # ------------------------------------------------------------- push
    def test_cobro_al_celular_y_pago_por_push(self):
        self.cliente.phone = "55 1234 5678"
        factura = self._factura(430)
        asistente = self._asistente("cobro_directo.enviar_celular", factura)
        self.assertEqual(asistente.telefono, "55 1234 5678", "en simulación se llena con el del contacto")
        self.assertEqual(asistente.monto, 430)

        cobro = self.env["cobro_directo.cobro"].browse(asistente.action_enviar()["res_id"])
        self.assertEqual(cobro.tipo, "push")
        self.assertEqual(cobro.telefono, "5512345678")
        self.assertEqual(len(cobro.pey_transaction_id), 26)
        self.assertEqual(len(cobro.codi_folio), 20)

        # pey avisa el pago del push (codi.pn.payment_received, sin codiQrId)
        aviso = payload_pago(TIPO_PAGO_PUSH, 43000, cobro.pey_transaction_id, metadata_externa={"cobro": cobro.name})
        respuesta = self._enviar(aviso)
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        self.assertEqual(cobro.estado, "pagado")
        self.assertPagada(factura)

    def test_en_produccion_el_celular_no_se_toma_del_contacto(self):
        self.cliente.phone = "55 1234 5678"
        self.proveedor.write({"cd_llave_api": "llave-falsa", "cd_secreto_webhook": generar_secreto()})
        self.proveedor.state = "enabled"
        asistente = self._asistente("cobro_directo.enviar_celular", self._factura(), telefono="5599990000")
        self.assertFalse(asistente.simulado)
        nuevo = self.env["cobro_directo.enviar_celular"].with_context(
            active_model="account.move", active_id=asistente.move_id.id).default_get(["telefono"])
        self.assertFalse(nuevo.get("telefono"), "con dinero real el número lo teclea quien cobra")

    def test_celular_invalido(self):
        asistente = self._asistente("cobro_directo.enviar_celular", self._factura(), telefono="123")
        with self.assertRaises(UserError):
            asistente.action_enviar()

    # --------------------------------------------------------- WhatsApp
    def test_liga_de_whatsapp(self):
        self.cliente.phone = "+52 55 1234 5678"
        factura = self._factura(430)
        asistente = self._asistente("cobro_directo.enviar_whatsapp", factura)
        url = asistente._url_whatsapp()
        self.assertTrue(url.startswith("https://wa.me/525512345678?text="), url)
        texto = unquote(url.split("?text=", 1)[1])
        self.assertIn(factura.name, texto)
        self.assertIn("$430.00", texto)
        self.assertIn(f"/cobro-directo/pagar/factura/{factura.id}?access_token=", texto)
        accion = asistente.action_abrir_whatsapp()
        self.assertEqual(accion["type"], "ir.actions.act_url")

    def test_whatsapp_sin_numero_deja_elegir_contacto(self):
        asistente = self._asistente("cobro_directo.enviar_whatsapp", self._factura())
        self.assertTrue(asistente._url_whatsapp().startswith("https://wa.me/?text="))

    # ---------------------------------------------------- página de pago
    def _ruta_pago(self, documento):
        partes = urlsplit(documento._cd_url_pago())
        return f"{partes.path}?{partes.query}"

    def test_pagina_publica_de_pago(self):
        factura = self._factura(430)
        ruta = self._ruta_pago(factura)
        self.authenticate(None, None)  # cliente sin sesión

        pagina = self.url_open(ruta)
        self.assertEqual(pagina.status_code, 200)
        self.assertIn("$430.00", pagina.text)
        self.assertIn("/cobro-directo/qr/", pagina.text)
        self.env.invalidate_all()
        cobro = factura.cd_cobro_ids
        self.assertEqual(len(cobro), 1, "la liga reusa el QR que se preparó al publicar la factura")
        self.assertIn(f"/cobro-directo/qr/{cobro.id}.png", pagina.text)
        # El QR impreso dura 7 días: el contador se lee en días y horas, no en miles de minutos
        self.assertIn("function restante(s)", pagina.text)
        self.assertIn('"1 día" : d + " días"', pagina.text)

        # Aviso de privacidad: la página lo liga (pide el celular) y se abre sin sesión
        self.assertIn(f"/cobro-directo/privacidad?empresa={factura.company_id.id}", pagina.text)
        aviso = self.url_open(f"/cobro-directo/privacidad?empresa={factura.company_id.id}")
        self.assertEqual(aviso.status_code, 200)
        self.assertIn("Aviso de privacidad", aviso.text)
        self.assertIn(factura.company_id.name, aviso.text)
        self.assertEqual(self.url_open("/cobro-directo/privacidad?empresa=no-existe").status_code, 200)

        token = cobro._cd_token()
        imagen = self.url_open(f"/cobro-directo/qr/{cobro.id}.png?access_token={token}")
        self.assertEqual(imagen.headers["Content-Type"], "image/png")
        self.assertTrue(imagen.content.startswith(b"\x89PNG"))
        self.assertEqual(self.url_open(f"/cobro-directo/estado/{cobro.id}?access_token={token}").json()["estado"],
                         "pendiente")

        # Volver a abrir la liga (por ejemplo, la vista previa de WhatsApp) no crea otro cobro
        self.url_open(ruta)
        self.env.invalidate_all()
        self.assertEqual(len(factura.cd_cobro_ids), 1)

        # Sin token o con token falso: no existe
        self.assertEqual(self.url_open(f"/cobro-directo/pagar/factura/{factura.id}").status_code, 404)
        self.assertEqual(self.url_open(f"/cobro-directo/pagar/factura/{factura.id}?access_token=falso").status_code, 404)
        self.assertEqual(self.url_open(f"/cobro-directo/estado/{cobro.id}?access_token=falso").status_code, 404)

        # Pagado: la página lo muestra
        self._enviar(self._aviso(cobro))
        self.assertEqual(self.url_open(f"/cobro-directo/estado/{cobro.id}?access_token={token}").json()["estado"],
                         "pagado")
        pagada = self.url_open(ruta)
        self.assertIn('id="pagado" class="ok "', pagada.text)

    def test_si_pey_falla_la_pagina_no_deja_cobros_rotos(self):
        """Con una llave mala o una cuenta inactiva, la liga muestra el error y no guarda nada a medias."""
        self.proveedor.cd_qr_en_facturas = False
        factura = self._factura(430)
        ruta = self._ruta_pago(factura)
        self.authenticate(None, None)
        falla = ErrorPey("account not active", tipo="INVALID_STATE", request_id="req-1", estado_http=400)
        with patch.object(ClienteSimulado, "crear_qr", side_effect=falla), \
                patch.object(ClienteSimulado, "crear_push", side_effect=falla):
            pagina = self.url_open(ruta)
            self.assertIn("no está activa", pagina.text)
            csrf = re.search(r'name="csrf_token" value="([^"]+)"', pagina.text).group(1)
            token = re.search(r"access_token=([^&\"']+)", ruta).group(1)
            push = self.url_open(urlsplit(ruta).path + "/celular",
                                 data={"csrf_token": csrf, "access_token": token, "telefono": "5512345678"})
            self.assertIn("no está activa", push.text)
        self.env.invalidate_all()
        self.assertFalse(factura.cd_cobro_ids, "ni el QR ni el push fallidos quedan guardados")
        # Cuando pey vuelve a responder, la liga funciona normal
        self.assertIn("/cobro-directo/qr/", self.url_open(ruta).text)

    def test_pedir_cobro_al_celular_desde_la_pagina_con_limite(self):
        factura = self._factura(430)
        ruta = self._ruta_pago(factura)
        self.authenticate(None, None)
        pagina = self.url_open(ruta)
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', pagina.text).group(1)
        token = re.search(r"access_token=([^&\"']+)", ruta).group(1)
        accion = urlsplit(ruta).path + "/celular"

        for _ in range(3):
            respuesta = self.url_open(accion, data={"csrf_token": csrf, "access_token": token, "telefono": "5512345678"})
            self.assertIn("te enviamos la solicitud de cobro", respuesta.text)
        cuarta = self.url_open(accion, data={"csrf_token": csrf, "access_token": token, "telefono": "5512345678"})
        self.assertIn("Ya enviamos varias solicitudes", cuarta.text)
        self.env.invalidate_all()
        self.assertEqual(len(factura.cd_cobro_ids.filtered(lambda c: c.tipo == "push")), 3)
