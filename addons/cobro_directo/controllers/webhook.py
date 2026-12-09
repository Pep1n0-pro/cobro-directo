"""Recibe los webhooks de pey. Toda la lógica de firma y duplicados está en el motor."""
import logging

from odoo import SUPERUSER_ID, http
from odoo.http import request

from ..const import RUTA_WEBHOOK

_logger = logging.getLogger(__name__)


class CobroDirectoWebhook(http.Controller):

    @http.route(RUTA_WEBHOOK, type="http", auth="public", methods=["POST"], csrf=False, save_session=False)
    def webhook(self):
        # Lo que se escriba (mensajes, confirmaciones) queda a nombre de OdooBot, no de "Usuario público"
        request.update_env(user=SUPERUSER_ID)
        proveedor = request.env["payment.provider"]._cd_proveedor_activo()
        if not proveedor:
            return request.make_json_response(
                {"estado": "sin_proveedor", "mensaje": "El proveedor CoDi no está activo."}, status=503)
        cuerpo = request.httprequest.get_data()  # bytes crudos: la firma se verifica sobre esto
        resultado = proveedor._cd_procesador().procesar(request.httprequest.headers, cuerpo)
        _logger.info("Webhook de pey: %s %s (%s)", resultado.codigo_http, resultado.estado, resultado.mensaje)
        return request.make_json_response(
            {"estado": resultado.estado, "mensaje": resultado.mensaje}, status=resultado.codigo_http)
