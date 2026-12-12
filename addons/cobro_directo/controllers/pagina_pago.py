"""Página pública de pago (la liga que se manda por WhatsApp o en el correo de la factura).

El cliente ve el QR de CoDi; si está pagando desde el mismo celular (no puede escanearse a sí mismo),
puede pedir que el cobro le llegue a su app del banco. La página se pone verde sola al pagarse.
Acceso: solo con el access_token del documento (el mismo del portal de Odoo).
"""
from datetime import timedelta

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.exceptions import UserError
from odoo.http import request
from odoo.tools import consteq

from ..cobro_motor import ErrorValidacion, a_centavos, formato_pesos
from ..cobro_motor.qr import qr_png
from ..cobro_motor.validaciones import normalizar_telefono

MODELOS = {"factura": "account.move", "pedido": "sale.order"}
MAX_PUSH_POR_HORA = 3  # para que nadie use la liga para llenar de solicitudes un celular


class CobroDirectoPaginaPago(http.Controller):

    def _documento(self, tipo, doc_id, access_token):
        modelo = MODELOS.get(tipo)
        if not modelo or not access_token:
            raise NotFound()
        documento = request.env[modelo].sudo().browse(doc_id).exists()
        if not documento or not documento.access_token or not consteq(documento.access_token, access_token):
            raise NotFound()
        return documento

    @staticmethod
    def _cobro_con_token(cobro_id, access_token):
        cobro = request.env["cobro_directo.cobro"].sudo().browse(cobro_id).exists()
        if not cobro or not access_token or not cobro.access_token or not consteq(cobro.access_token, access_token):
            raise NotFound()
        return cobro

    def _render(self, documento, cobro=None, error=None, aviso=None):
        saldo = documento._cd_saldo_por_cobrar()
        # Ya pagada: se muestra el total (no "$0.00")
        monto = saldo if saldo > 0 else documento.amount_total
        return request.render("cobro_directo.pagina_pago", {
            "documento": documento,
            "empresa": documento.company_id,
            "saldo_texto": formato_pesos(a_centavos(monto)),
            "pagado": saldo <= 0,
            "cobro": cobro,
            "token_cobro": cobro._cd_token() if cobro else "",
            "error": error,
            "aviso": aviso,
            "csrf": request.csrf_token(),
            "url_accion": request.httprequest.path,
            "access_token": documento.access_token,
        })

    @http.route("/cobro-directo/pagar/<string:tipo>/<int:doc_id>", type="http", auth="public",
                methods=["GET"], sitemap=False)
    def pagar(self, tipo, doc_id, access_token=None, **_kw):
        documento = self._documento(tipo, doc_id, access_token)
        cobro, error = None, None
        if documento._cd_saldo_por_cobrar() > 0:
            try:
                # Si pey falla, no debe quedar un cobro a medias (sin QR) que luego se reuse
                with request.env.cr.savepoint():
                    cobro = documento._cd_cobro_qr(origen="portal")
            except UserError as excepcion:
                cobro, error = None, str(excepcion)
        return self._render(documento, cobro=cobro, error=error)

    @http.route("/cobro-directo/pagar/<string:tipo>/<int:doc_id>/celular", type="http", auth="public",
                methods=["POST"], sitemap=False)
    def pagar_al_celular(self, tipo, doc_id, access_token=None, telefono=None, **_kw):
        documento = self._documento(tipo, doc_id, access_token)
        hace_una_hora = fields.Datetime.now() - timedelta(hours=1)
        recientes = documento.cd_cobro_ids.filtered(
            lambda c: c.tipo == "push" and c.pey_transaction_id and c.create_date >= hace_una_hora)
        if len(recientes) >= MAX_PUSH_POR_HORA:
            return self._render(documento, error="Ya enviamos varias solicitudes a celulares. Intenta más tarde o "
                                                  "usa el código QR.")
        try:
            numero = normalizar_telefono(telefono)
            documento._cd_validar_cobro()
            with request.env.cr.savepoint():
                cobro = request.env["cobro_directo.cobro"].sudo()._cd_crear(
                    documento._cd_proveedor(), monto=documento._cd_saldo_por_cobrar(), origen="portal",
                    partner=documento.partner_id, tipo="push", telefono=numero,
                    move=documento if documento._name == "account.move" else None,
                    order=documento if documento._name == "sale.order" else None)
        except (UserError, ErrorValidacion) as excepcion:
            return self._render(documento, error=str(excepcion))
        return self._render(documento, cobro=cobro,
                            aviso=f"Listo: te enviamos la solicitud de cobro al celular …{numero[-4:]}. "
                                  "Ábrela en la app de tu banco y acéptala.")

    @http.route("/cobro-directo/qr/<int:cobro_id>.png", type="http", auth="public", methods=["GET"], sitemap=False)
    def imagen_qr(self, cobro_id, access_token=None, **_kw):
        cobro = self._cobro_con_token(cobro_id, access_token)
        if not cobro.qr_string:
            raise NotFound()
        return request.make_response(qr_png(cobro.qr_string, tamano_modulo=8), headers=[
            ("Content-Type", "image/png"), ("Cache-Control", "private, max-age=600"),
        ])

    @http.route("/cobro-directo/estado/<int:cobro_id>", type="http", auth="public", methods=["GET"], sitemap=False)
    def estado(self, cobro_id, access_token=None, **_kw):
        cobro = self._cobro_con_token(cobro_id, access_token)
        return request.make_json_response({
            "estado": cobro.estado,
            "vence_ms": int(cobro.vence_el.timestamp() * 1000) if cobro.vence_el else None,
        }, headers=[("Cache-Control", "no-store")])

    @http.route("/cobro-directo/privacidad", type="http", auth="public", methods=["GET"], sitemap=False)
    def privacidad(self, empresa=None, **_kw):
        """Aviso de privacidad de quien cobra (la página de pago pide el celular del cliente)."""
        Empresas = request.env["res.company"].sudo()
        compania = Empresas.browse(int(empresa)).exists() if str(empresa or "").isdigit() else Empresas
        compania = compania or Empresas.search([], limit=1)
        return request.render("cobro_directo.aviso_privacidad", {
            "empresa": compania,
            "direccion": ", ".join(p for p in (compania.street, compania.city, compania.state_id.name) if p),
            "contacto": compania.email or compania.phone,
        })
