"""Simula que pey avisa un pago: arma el mismo JSON que documenta pey, lo firma con el secreto del
webhook (Standard Webhooks) y lo manda por HTTP a la ruta del webhook de este mismo Odoo.

Solo funciona en modo de prueba y con cobros simulados. Sirve también para demostrar los casos
difíciles: monto distinto, aviso repetido y firma inválida.
"""
import json

import requests

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import config

from ..cobro_motor import (
    TIPO_PAGO_PUSH,
    TIPO_PAGO_QR,
    a_centavos,
    firmar_webhook,
    generar_secreto,
    payload_pago,
    ulid_simulado,
)
from ..const import RUTA_WEBHOOK


class CobroDirectoSimularPago(models.TransientModel):
    _name = "cobro_directo.simular_pago"
    _description = "Simular un pago CoDi (modo de prueba)"

    cobro_id = fields.Many2one("cobro_directo.cobro", required=True, readonly=True)
    currency_id = fields.Many2one(related="cobro_id.currency_id")
    monto = fields.Monetary("Monto que paga el cliente", required=True)
    repetir = fields.Boolean("Mandar el mismo aviso dos veces",
                             help="Para comprobar que un aviso repetido no se aplica dos veces.")
    firma_invalida = fields.Boolean("Firmar con un secreto equivocado",
                                    help="Para comprobar que Odoo rechaza avisos que no vienen de pey.")

    @api.model
    def default_get(self, campos):
        valores = super().default_get(campos)
        cobro = self.env["cobro_directo.cobro"].browse(valores.get("cobro_id"))
        if cobro and "monto" in campos:
            valores["monto"] = cobro.monto
        return valores

    @staticmethod
    def _url_webhook():
        return f"http://127.0.0.1:{config['http_port']}{RUTA_WEBHOOK}"

    def _armar_aviso(self):
        cobro = self.cobro_id
        if cobro.tipo == "push" and not cobro.pago_ids:
            transaction_id = cobro.pey_transaction_id
        else:
            transaction_id = ulid_simulado()
        return payload_pago(
            TIPO_PAGO_QR if cobro.tipo == "qr" else TIPO_PAGO_PUSH,
            a_centavos(self.monto), transaction_id,
            idc=cobro.idc or "", concepto=cobro.concepto or "", num_ref=cobro.num_ref or "0",
            metadata_externa={"cobro": cobro.name}, api_key_id="SIMULADO",
        )

    def _enviar(self):
        """Regresa la lista de (código HTTP, estado) de cada envío."""
        self.ensure_one()
        cobro = self.cobro_id
        proveedor = cobro.provider_id
        if not proveedor._cd_es_simulacion() or not cobro.simulado:
            raise UserError("Simular pagos solo se puede en modo de prueba y con cobros simulados.")
        cuerpo = json.dumps(self._armar_aviso(), ensure_ascii=False).encode()
        secreto = generar_secreto() if self.firma_invalida else proveedor._cd_secreto()
        encabezados = firmar_webhook(secreto, cuerpo) | {"Content-Type": "application/json"}
        resultados = []
        for _ in range(2 if self.repetir else 1):
            try:
                respuesta = requests.post(self._url_webhook(), data=cuerpo, headers=encabezados, timeout=60)
            except requests.RequestException as error:
                raise UserError(f"No se pudo mandar el aviso simulado: {error}") from error
            try:
                estado = respuesta.json().get("estado", "")
            except ValueError:
                estado = respuesta.text[:80]
            resultados.append((respuesta.status_code, estado))
        return resultados

    def action_enviar(self):
        resultados = self._enviar()
        nombres = {"procesado": "pago aplicado", "duplicado": "aviso repetido, no se aplicó otra vez",
                   "firma_invalida": "firma inválida, rechazado", "invalido": "rechazado",
                   "error": "error al aplicar"}
        texto = " · ".join(f"Aviso {i}: HTTP {codigo} ({nombres.get(estado, estado)})"
                           for i, (codigo, estado) in enumerate(resultados, start=1))
        tipo = "success" if all(codigo == 200 for codigo, _ in resultados) else "warning"
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {"title": "Webhook simulado enviado", "message": texto, "type": tipo,
                       "sticky": False, "next": self.cobro_id._cd_accion_ver()},
        }
