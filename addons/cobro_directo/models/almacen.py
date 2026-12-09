"""Adaptador: guarda los avisos de pey en la base de datos de Odoo para el motor (AlmacenEventos)."""
import json

from odoo import fields

from ..cobro_motor import EstadoEvento


class AlmacenOdoo:
    def __init__(self, env):
        self.Evento = env["cobro_directo.evento"].sudo()
        self.Pago = env["cobro_directo.pago"].sudo()

    def _evento(self, webhook_id):
        return self.Evento.search([("webhook_id", "=", webhook_id)], limit=1)

    def registrar_evento(self, webhook_id, tipo, payload):
        evento = self._evento(webhook_id)
        if evento:
            return EstadoEvento.PROCESADO if evento.estado == "procesado" else EstadoEvento.PENDIENTE
        self.Evento.create({
            "webhook_id": webhook_id,
            "tipo": tipo,
            "payload": json.dumps(payload, ensure_ascii=False),
        })
        return EstadoEvento.NUEVO

    def marcar_procesado(self, webhook_id):
        self._evento(webhook_id).write({"estado": "procesado", "error": False,
                                        "procesado_el": fields.Datetime.now()})

    def marcar_error(self, webhook_id, error):
        self._evento(webhook_id).write({"estado": "error", "error": str(error)[:500]})

    def transaccion_aplicada(self, transaction_id):
        return bool(self.Pago.search_count([("pey_transaction_id", "=", transaction_id)], limit=1))

    def marcar_transaccion_aplicada(self, transaction_id, webhook_id):
        """El pago ya quedó registrado por el manejador (cobro_directo.pago)."""
