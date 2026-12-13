"""Pago en línea con CoDi: cuando Odoo pide un pago por internet (pedido desde el celular con el QR
del mostrador, «Pagar ahora» del portal), su formulario manda al cliente aquí.

El cliente ve el QR de CoDi (o pide que el cobro le llegue a la app de su banco). Al llegar el
webhook firmado de pey, la transacción de Odoo se confirma por el flujo estándar: el pedido de la
caja queda pagado y la caja recibe el aviso. Después el cliente sigue a /payment/status, que lo
regresa a su pedido. Si el negocio tiene WhatsApp, el cliente puede avisarle con una liga para
comprobar el pago (un mensaje solo se puede falsificar; la liga no).
"""
import re
from datetime import timedelta
from urllib.parse import quote

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.exceptions import UserError
from odoo.http import request
from odoo.tools import consteq

from odoo.addons.payment import utils as payment_utils

from ..cobro_motor import ErrorValidacion, a_centavos, formato_pesos
from ..cobro_motor.validaciones import normalizar_telefono
from ..const import CODIGO

MAX_PUSH_POR_HORA = 3  # por pedido
MAX_PUSH_EN_LINEA_POR_HORA = 20  # en todo el negocio


class CobroDirectoPagoEnLinea(http.Controller):

    @staticmethod
    def _transaccion(tx_id, access_token):
        tx = request.env["payment.transaction"].sudo().browse(tx_id).exists()
        if not tx or tx.provider_code != CODIGO or not payment_utils.check_access_token(access_token, tx.reference):
            raise NotFound()
        return tx

    @staticmethod
    def _cobros(tx):
        return request.env["cobro_directo.cobro"].sudo().search(
            [("transaction_id", "=", tx.id)], order="id desc")

    def _cobro_vigente(self, tx):
        """El cobro pendiente de esta transacción que sigue sirviendo (o uno nuevo)."""
        ahora = fields.Datetime.now()
        vigente = self._cobros(tx).filtered(
            lambda c: c.estado == "pendiente" and (not c.vence_el or c.vence_el > ahora + timedelta(minutes=1)))[:1]
        if vigente:
            return vigente
        Cobro = request.env["cobro_directo.cobro"].sudo()
        # Si pey falla, no debe quedar un cobro a medias (sin QR) que luego se reuse
        with request.env.cr.savepoint():
            return Cobro._cd_crear(
                tx.provider_id, monto=tx.amount, origen="en_linea", partner=tx.partner_id,
                transaccion=tx, company=tx.company_id, nombre_doc=tx.reference,
                vigencia_segundos=max(tx.provider_id.cd_minutos_vigencia_pos or 0, 8) * 60)

    def _render(self, tx, access_token, cobro=None, error=None, aviso=None):
        pagado = tx.state in ("authorized", "done")
        pagado_por = self._cobros(tx).filtered(lambda c: c.estado == "pagado")[:1]
        pedido = tx._cd_datos_pedido()
        whatsapp = self._liga_whatsapp(tx, pagado_por or cobro, pedido)
        return request.render("cobro_directo.pagina_pago_en_linea", {
            "tx": tx,
            "pedido": pedido,
            "empresa": tx.company_id,
            "monto_texto": formato_pesos(a_centavos(tx.amount)),
            "pagado": pagado,
            "cobro": cobro,
            "token_cobro": cobro._cd_token() if cobro else "",
            "error": error,
            "aviso": aviso,
            "whatsapp": whatsapp,
            "csrf": request.csrf_token(),
            "url_celular": f"/cobro-directo/en-linea/{tx.id}/celular",
            "access_token": access_token,
        })

    @staticmethod
    def _error_tope(tx):
        """Con dinero real y tope de pruebas, un aviso para el cliente (no el mensaje para el administrador)."""
        proveedor = tx.provider_id
        tope = a_centavos(proveedor.cd_monto_maximo or 0)
        if proveedor._cd_es_simulacion() or not tope or a_centavos(tx.amount) <= tope:
            return False
        return (f"Este negocio está haciendo pruebas con CoDi: por ahora solo acepta pagos de hasta "
                f"{formato_pesos(tope)}. Regresa y haz un pedido más chico.")

    @staticmethod
    def _liga_whatsapp(tx, cobro, pedido=None):
        """Liga wa.me para que el cliente le avise al negocio, con la liga para comprobar el pago."""
        numero = re.sub(r"\D", "", tx.provider_id.cd_whatsapp_pedidos or "")
        if not numero or not cobro:
            return False
        if len(numero) == 10:
            numero = "52" + numero
        pedido = pedido or {}
        cual = f"el pedido {pedido['numero']}" if pedido.get("numero") else f"el pedido {tx.reference}"
        nombre = f" a nombre de {pedido['nombre']}" if pedido.get("nombre") else ""
        comprobante = f"{cobro.get_base_url()}/cobro-directo/comprobante/{cobro.id}?access_token={cobro._cd_token()}"
        texto = (f"Hola, hice {cual}{nombre} por {formato_pesos(a_centavos(tx.amount))} "
                 f"y lo pagué con CoDi. Comprueba el pago aquí: {comprobante}")
        return f"https://wa.me/{numero}?text={quote(texto)}"

    @http.route("/cobro-directo/en-linea/<int:tx_id>", type="http", auth="public", methods=["GET"], sitemap=False)
    def pagar_en_linea(self, tx_id, access_token=None, **_kw):
        tx = self._transaccion(tx_id, access_token)
        if tx.state in ("authorized", "done", "cancel"):
            return self._render(tx, access_token)
        error_tope = self._error_tope(tx)
        if error_tope:
            return self._render(tx, access_token, error=error_tope)
        try:
            cobro = self._cobro_vigente(tx)
        except UserError as excepcion:
            return self._render(tx, access_token, error=str(excepcion))
        return self._render(tx, access_token, cobro=cobro)

    @http.route("/cobro-directo/en-linea/<int:tx_id>/celular", type="http", auth="public", methods=["POST"],
                sitemap=False)
    def pagar_en_linea_al_celular(self, tx_id, access_token=None, telefono=None, **_kw):
        tx = self._transaccion(tx_id, access_token)
        if tx.state not in ("draft", "pending"):
            return self._render(tx, access_token)
        cobros = self._cobros(tx)
        hace_una_hora = fields.Datetime.now() - timedelta(hours=1)
        # Cualquiera con el QR del mostrador puede hacer un pedido: además del límite por pedido hay uno
        # general, para que nadie use la página para mandar cobros a celulares ajenos sin parar
        en_la_hora = request.env["cobro_directo.cobro"].sudo().search_count([
            ("origen", "=", "en_linea"), ("tipo", "=", "push"), ("company_id", "=", tx.company_id.id),
            ("create_date", ">=", hace_una_hora)])
        if en_la_hora >= MAX_PUSH_EN_LINEA_POR_HORA or \
                len(cobros.filtered(lambda c: c.tipo == "push" and c.create_date >= hace_una_hora)) >= MAX_PUSH_POR_HORA:
            return self._render(tx, access_token, cobro=cobros.filtered(lambda c: c.estado == "pendiente")[:1],
                                error="Ya enviamos varias solicitudes a celulares. Usa el código QR o intenta más tarde.")
        try:
            numero = normalizar_telefono(telefono)
            with request.env.cr.savepoint():
                push = request.env["cobro_directo.cobro"].sudo()._cd_crear(
                    tx.provider_id, monto=tx.amount, origen="en_linea", partner=tx.partner_id, tipo="push",
                    telefono=numero, transaccion=tx, company=tx.company_id, nombre_doc=tx.reference)
        except (UserError, ErrorValidacion) as excepcion:
            return self._render(tx, access_token, cobro=cobros.filtered(lambda c: c.estado == "pendiente")[:1],
                                error=str(excepcion))
        # El QR anterior se da de baja: el pago sigue por el celular
        (cobros.filtered(lambda c: c.estado == "pendiente") - push).write({"estado": "cancelado"})
        return self._render(tx, access_token, cobro=push,
                            aviso=f"Listo: te enviamos el cobro al celular …{numero[-4:]}. "
                                  "Ábrelo en la app de tu banco y acéptalo.")

    @http.route("/cobro-directo/comprobante/<int:cobro_id>", type="http", auth="public", methods=["GET"],
                sitemap=False)
    def comprobante(self, cobro_id, access_token=None, **_kw):
        """Para el negocio: confirma en Odoo que el pago del aviso por WhatsApp es real."""
        cobro = request.env["cobro_directo.cobro"].sudo().browse(cobro_id).exists()
        if not cobro or not access_token or not cobro.access_token or not consteq(cobro.access_token, access_token):
            raise NotFound()
        pago = cobro.pago_ids.filtered(lambda p: p.resultado == "aplicado")[:1]
        return request.render("cobro_directo.comprobante_pago", {
            "cobro": cobro,
            "empresa": cobro.company_id,
            "pagado": cobro.estado == "pagado",
            "estado_texto": dict(cobro._fields["estado"].selection).get(cobro.estado),
            "monto_texto": formato_pesos(a_centavos(cobro.monto)),
            "referencia": cobro.transaction_id.reference or cobro.concepto,
            "clave_rastreo": pago.clave_rastreo,
            "fecha": fields.Datetime.context_timestamp(
                cobro.with_context(tz="America/Mexico_City"), pago.create_date).strftime("%d/%m/%Y %H:%M")
            if pago else "",
        })
